"""Replay native trajectories, verify custody, and recompute the two-arm report offline."""
import argparse
from collections import Counter
import inspect
import json
import math
import os
from pathlib import Path
import runpy
import statistics
import sys
import tempfile

from campaign import (CONSUMER, PRODUCER, PROFILES, HERE, RUNTIME, TAGS, TICKS, UPSTREAM,
                      WORKERS, TTL, call, digest, drive, filehash, measure, save, thesis_modules, tier_metrics)


def need(condition, context):
    if not condition:
        raise ValueError(str(context))


def read(path):
    return json.loads(path.read_bytes())


def observed_metrics(attempts):
    result=tier_metrics(attempts)
    for tag,stats in result.items():
        rows=[a for a in attempts if a["model"]==tag]
        seconds=stats["eval_duration"]/1e9
        stats["decode_tokens_per_server_second"]=stats["eval_count"]/seconds if seconds else None
        stats["median_attempt_ms"]=statistics.median((a["end"]-a["start"])*1000 for a in rows) if rows else None
        stats["prompt_eval_ns"]=sum((a["reply"] or {}).get("prompt_eval_duration",0) for a in rows)
    return result


def check_attempts(result, packet, sup, permitted):
    rows=result["attempts"]
    ordering=[permitted.index(a["model"]) for a in rows]
    need(ordering==sorted(ordering) and all(n<=3 for n in Counter(ordering).values()),"tier order")
    for i,a in enumerate(rows):
        need(a["packet_sha256"]==digest(packet) and not a["injected"] and a["start"]<=a["end"],"attempt custody")
        need(a["attempt"]==ordering[:i+1].count(ordering[i]),"attempt number")
        if i:
            need(rows[i-1]["end"]<=a["start"] and rows[i-1]["proposal"] is None,"attempt ordering")
        reply=a["reply"]
        if reply is not None:
            need(reply["model"]==a["model"] and sup.parse(reply,packet)==a["proposal"],"native tool parse")
        else:
            need(a["error"] and a["proposal"] is None,"missing endpoint response")
    if result["status"]=="proposal":
        need(rows and result["choice"]==rows[-1]["proposal"] and result["choice"] in packet["admissible_decisions"],"proposal")


def verify_episode(model,s,arm,d,module,native_adapter,sup,peer):
    epoch=d["epoch"]; packet=d["packet"]; inf=d["inference"]
    need(d["arm"]==arm and d["model_id"]==packet["model_id"]==model and d["profile_sha256"]==digest(s),"system identity")
    need(d["source"]==s["source"] and d["policy"]==s["policy"] and d["observed_revisions"]==[[model,s["policy"]["revision"]]],"policy custody")
    need(d["packet_sha256"]==digest(packet) and packet["epoch"]==epoch and packet["issued_tick"]==2,"packet")
    need([r["tick"] for r in d["trajectory"]]==list(range(TICKS)),"clock sequence")
    check_attempts(inf,packet,sup,list(TAGS))
    need(tier_metrics(inf["attempts"])==d["slm_metrics"] and math.isclose(inf["deadline"]-inf["issued"],TTL),"inference envelope")
    need(inf["issued"]<=inf["worker_start"]<=inf["end"],"worker times")
    decision_seen=False
    prev=None
    until=bad=0
    for i,r in enumerate(d["trajectory"]):
        need(r["epoch"]==epoch and r["scheduled"]<=r["started"]+1e-7 and r["started"]<=r["at"],"tick ownership")
        need(abs(r["scheduled"]-(d["origin"]+i*s["period_ms"]/1000))<1e-7,"period")
        need(abs(r["slack"]-(r["scheduled"]+s["period_ms"]/1000-r["at"]))<1e-7,"slack")
        recovering=i<until
        inputs=drive(s,i%8 in (2,3,4,5,6) and not recovering,prev)
        dep=r["dependency"]
        ready=model!=CONSUMER or bool(dep and dep["usable"])
        if model==CONSUMER and dep:
            need(0<=dep["source_tick"]<TICKS,"producer tick")
            source=peer["trajectory"][dep["source_tick"]]
            need(dep["source"]==PRODUCER and dep["source_epoch"]==peer["epoch"] and source["backlog_items"]==dep["output"],"cross-system edge")
            need(dep["usable"]==(0<=dep["age_s"]<3*s["period_ms"]/1000),"dependency freshness")
            if arm=="isolated":
                need(i==dep["source_tick"],"replayed producer tick")
            else:
                need(source["at"]+dep["age_s"]<=r["at"]+1e-7,"future edge")
            if ready:
                inputs["args"][0]=math.ceil(dep["output"])
        else:
            need(dep is None,"foreign dependency")
        need(inputs==r["inputs"] and recovering==r["recovery_active"],"applied command")
        prev=call(module,s["operation"],inputs)
        need(prev==r["value"],"actual native output")
        if model==PRODUCER:
            need(module["compute_little_law_queue_length"](*inputs["args"][:2])==r["backlog_items"],"queue unit conversion")
        obs={"label":s["label"],"observed":prev}
        if "upper_arg" in s["native_binding"]:
            obs["inputs"]=dict(inspect.signature(module[s["operation"]]).bind(*inputs["args"],**inputs["kwargs"]).arguments)
        native=native_adapter(model,obs)
        need(native==r["native"],"native semantics")
        tracking=measure(s,prev)
        from fractions import Fraction
        margin=min(tracking,float(Fraction(native["m"]))) if "m" in native else tracking
        need(margin==r["margin"] and tracking==r["tracking_margin"],"margin")
        choice="continue_profile" if margin>=0 else "restore_nominal"
        if i==2:
            need(packet["output"]==prev and packet["signed_margin"]==margin and packet["native_observation"]==native
                 and packet["dependency"]==dep and packet["IPD_pressure_s"]==r["IPD_s"] and packet["D_pressure_s"]==r["D_s"]
                 and packet["admissible_decisions"]==(["hold",choice] if ready else ["hold"]), "issue state")
        if r["decision"] is not None:
            check=inf["receiver_check"]
            need(not decision_seen and inf["end"]<=check and r["started"]<=check<=r["at"],"receipt timing")
            proposed=inf.get("choice")
            expected=("late_or_unavailable" if inf["status"]!="proposal" or check>=inf["deadline"] else
                      "current_gate_rejected" if not ready or proposed not in ("hold",choice) else
                      "deferred" if proposed=="hold" else "admitted")
            need(expected==r["decision"]==d["disposition"],"receiver revalidation")
            decision_seen=True
            if expected=="admitted" and proposed=="restore_nominal":
                until=i+3
        bad=bad+1 if margin<0 or not ready else 0
        fallback=bad>=3 and not recovering
        need(fallback==r["fallback"],"recovery trigger")
        if fallback:
            until=i+3;bad=0
        # The observation was timestamped between start and end of the native call.
        before=d["trajectory"][i-1] if i else None
        lo=max(0.,r["started"]-(before["at"] if before else d["origin"]))
        hi=r["at"]-(before["started"] if before else d["origin"])
        rate=.25-margin
        for key,g in [("IPD_s",max(0,rate)),("D_s",rate if rate>0 else -.25)]:
            v=before[key] if before else 0.
            bounds=sorted([max(0.,v+lo*g),max(0.,v+hi*g)])
            need(bounds[0]-1e-8<=r[key]<=bounds[1]+1e-8,"observer integration interval")
    need(decision_seen or d["disposition"]=="episode_closed","unresolved receipt")


def audit(out,up,archive):
    specs=read(PROFILES)
    man=read(out/"manifest.json"); ids=man["models"]
    index=read(up/"evidence/index.json")
    need(set(ids)=={r["model_id"] for r in index["models"] if r["model_id"]!="base"}==set(specs) and len(ids)==131,"inventory")
    need(man["upstream"]==UPSTREAM and man["runtime_sha256"]==RUNTIME and man["model_digests"]==TAGS
         and man["profiles_sha256"]==filehash(PROFILES),"manifest")
    for n,h in man["harness_sha256"].items():
        need(filehash(HERE/n)==h,n)
    sup,_=thesis_modules(archive)
    sys.path[:0]=[str(up),str(up/"evidence")]
    from model_policy_engine import store
    from aps_telemetry import native_observation
    full=read(out/"full-fleet-manifest.json")
    need(full["parent_manifest_sha256"]==filehash(out/"manifest.json") and full["model_ids"]==ids and
         full["workers"]==WORKERS and full["barrier_parties"]==len(ids) and
         full["harness_sha256"]==filehash(HERE/"full_fleet.py"),"full fleet freeze")
    peers={}; records={a:[] for a in ("isolated","concurrent","full-fleet")}; hashes={}; probes=[]; model_index=[]
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.pop("MODEL_POLICY_KEYRING_FILE",None)
        os.environ["MODEL_POLICY_HOME"]=str(store.initialize(Path(tmp)))
        for model in ids:
            spec=specs[model]
            need(filehash(up/spec["source"]["path"])==spec["source"]["sha256"] and
                 filehash(up/spec["policy"]["path"])==spec["policy"]["sha256"] and
                 spec["parent_telemetry_sha256"]==filehash(up/"evidence"/spec["directory"]/"telemetry.json"),model)
            mod=runpy.run_path(str(up/spec["source"]["path"]))
            pair=[]
            for arm in records:
                path=out/spec["directory"]/(arm+".json")
                d=read(path);hashes[path.relative_to(out).as_posix()]=filehash(path)
                verify_episode(model,spec,arm,d,mod,native_observation,sup,peers.get(arm))
                if model==PRODUCER:
                    peers[arm]=d
                pair.append(d);records[arm].append(d)
            path=out/spec["directory"]/"tier-coverage.json"; shadow=read(path)
            hashes[path.relative_to(out).as_posix()]=filehash(path)
            need(shadow["model_id"]==model and shadow["authority"]=="none" and shadow["source_epoch"]==pair[0]["epoch"]
                 and shadow["packet_sha256"]==digest(pair[0]["packet"]),"tier coverage custody")
            missing={tag for tag in TAGS if not any(d["slm_metrics"][tag]["replies"] for d in pair[:2])}
            need(set(shadow["probes"])==missing,"tier coverage routing")
            for tag,r in shadow["probes"].items():
                check_attempts(r,pair[0]["packet"],sup,[tag])
            attempts=[a for r in shadow["probes"].values() for a in r["attempts"]]
            need(tier_metrics(attempts)==shadow["slm_metrics"],"probe metrics");probes.extend(attempts)
            model_index.append({"model_id":model,"directory":spec["directory"],
                                "outcomes":{d["arm"]:d["disposition"] for d in pair},
                                "native_output_changed":{d["arm"]:len({digest(r["value"]) for r in d["trajectory"]})>1 for d in pair},
                                "slm_replies_across_arms_and_probes":{tag:sum(d["slm_metrics"][tag]["replies"] for d in pair)
                                +shadow["slm_metrics"][tag]["replies"] for tag in TAGS}})
    report={}
    epochs=[d["epoch"] for ds in records.values() for d in ds]
    need(len(set(epochs))==len(epochs),"episode epoch reused across systems or arms")
    for arm,ds in records.items():
        path=out/"fleet"/(arm+".json"); rows=read(path);hashes[path.relative_to(out).as_posix()]=filehash(path)
        old=rows[0]["at"];ipd=debt=0.
        for r in rows:
            pressure=(len(r["queued"])+len(r["running"]))/WORKERS
            dt=r["at"]-old;g=pressure-.75
            ipd+=max(0,g)*dt;debt=max(0.,debt+dt*(g if g>0 else -.25))
            need(set(r["active"]+r["queued"]+r["running"])<=set(ids) and not set(r["running"]) & set(r["queued"])
                 and len(r["running"])<=WORKERS
                 and math.isclose(1-pressure,r["worker_margin"]) and math.isclose(ipd,r["worker_IPD_s"],abs_tol=1e-5)
                 and math.isclose(debt,r["worker_D_s"],abs_tol=1e-5),"fleet pressure")
            old=r["at"]
        waits=[d["inference"]["worker_start"]-d["inference"]["issued"] for d in ds]
        steps=[r for d in ds for r in d["trajectory"]]
        progress=[sum(d["inference"]["issued"]<r["started"]<d["inference"]["end"] for r in d["trajectory"]) for d in ds]
        report[arm]={"systems":len(ds),"native_ticks":len(steps),"late_ticks":sum(r["slack"]<0 for r in steps),
                     "dispositions":dict(Counter(d["disposition"] for d in ds)),
                     "inference_status":dict(Counter(d["inference"]["status"] for d in ds)),
                     "ended_at_or_after_offer_deadline":sum(d["inference"]["end"]>=d["inference"]["deadline"] for d in ds),
                     "median_worker_queue_ms":1000*statistics.median(waits),"max_worker_queue_ms":1000*max(waits),
                     "systems_advancing_with_request_outstanding":sum(n>0 for n in progress),
                     "ticks_while_request_outstanding":sum(progress),
                     "recovery_triggers":sum(r["fallback"] for r in steps),
                     "native_ticks_in_recovery":sum(r["recovery_active"] for r in steps),
                     "peak_active_systems_sampled":max(len(r["active"]) for r in rows),
                     "peak_queued_sampled":max(len(r["queued"]) for r in rows),
                     "minimum_available_ram_bytes_sampled":min(r["memory_available_bytes"] for r in rows),
                     "worker_IPD_s":rows[-1]["worker_IPD_s"],
                     "slm_metrics":observed_metrics([a for d in ds for a in d["inference"]["attempts"]])}
    report["non_actuating_coverage_probes"]=observed_metrics(probes)
    for n in ("manifest.json","full-fleet-manifest.json","workstation.json"):
        hashes[n]=filehash(out/n)
    return report,hashes,model_index


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True,type=Path);p.add_argument("--upstream",required=True,type=Path)
    p.add_argument("--runtime",required=True,type=Path);p.add_argument("--write",action="store_true")
    args=p.parse_args();report,hashes,model_index=audit(args.out,args.upstream.resolve(),args.runtime)
    for name,data in (("summary.json",report),("ledger-sha256.json",hashes),("model-index.json",model_index)):
        if args.write:save(args.out/name,data)
        else:need(read(args.out/name)==data,name)
    print(json.dumps(report,indent=2))
