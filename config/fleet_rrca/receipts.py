"""Standard-library receipt replay used by local Forgejo CI."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
import math
from pathlib import Path
import statistics

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/"evidence/governed-fleet"
OUT=ROOT/"evidence/full-fleet-rrca"
CFG=ROOT/"config/governed_fleet"
ARMS=("ordinary-stock-a","ordinary-off-a","leased-off-a","ordinary-off-b",
      "leased-stock-a","leased-escalate-a","leased-escalate-b","leased-stock-b","final")


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def packed(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()


def write(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(packed(obj)+b"\n")


def require(ok,why):
    if not ok:
        raise ValueError(why)


def metrics(ds):
    steps=[r for d in ds for r in d["trajectory"]]
    inf=[d["inference"] for d in ds]
    attempts=[a for s in inf for a in s["attempts"]]
    first_issue=min(i["issued"] for i in inf)
    return {"systems":len(ds),"ticks":len(steps),"late_ticks":sum(r["slack"]<0 for r in steps),
            "late_before_first_offer":sum(r["slack"]<0 and r["at"]<first_issue for r in steps),
            "median_tick_work_ms":1000*statistics.median(r["at"]-r["started"] for r in steps),
            "median_start_lag_ms":1000*statistics.median(r["started"]-r["scheduled"] for r in steps),
            "expired_before_worker":sum(s["worker_start"]>=s["deadline"] for s in inf),
            "median_worker_wait_ms":1000*statistics.median(s["worker_start"]-s["issued"] for s in inf),
            "proposals":sum(s["status"]=="proposal" for s in inf),
            "dispositions":dict(Counter(d["disposition"] for d in ds)),
            "fallback_triggers":sum(r["fallback"] for r in steps),"attempts":len(attempts),
            "skipped_duplicate_retry":sum("escalation_reason" in a for a in attempts),
            "slm":{tag:{k:sum(d["slm_metrics"][tag][k] for d in ds) for k in
                 ("attempts","replies","valid_proposals","prompt_eval_count","eval_count","client_s")}
                   for tag in ds[0]["slm_metrics"]}}


def check(ds,specs):
    require({d["model_id"] for d in ds}==set(specs) and len(ds)==131,"catalog")
    for d in ds:
        model=d["model_id"];s=specs[model]; p=d["packet"];inf=d["inference"]
        require(d["profile_sha256"]==hashlib.sha256(packed(s)).hexdigest() and
                d["source"]==s["source"] and d["policy"]==s["policy"] and
                d["observed_revisions"]==[[model,s["policy"]["revision"]]],"policy linkage")
        require(model==p["model_id"] and d["epoch"]==p["epoch"] and
                d["packet_sha256"]==hashlib.sha256(packed(p)).hexdigest(),"packet custody")
        require([r["tick"] for r in d["trajectory"]]==list(range(18)) and p["ttl_s"]==1.15 and
                math.isclose(inf["deadline"]-inf["issued"],1.15),"timing budget")
        until=bad=0
        disposition="episode_closed"
        for r in d["trajectory"]:
            require(r["epoch"]==d["epoch"] and abs(r["scheduled"]-(d["origin"]+r["tick"]*s["period_ms"]/1000))<1e-7
                    and abs(r["slack"]-(r["scheduled"]+s["period_ms"]/1000-r["at"]))<1e-7,"native clock")
            tick=r["tick"]
            recovering=tick<until
            require(recovering==r["recovery_active"],"applied recovery")
            ready=model!="hardware_viability/queue/queue_margin" or bool(r["dependency"] and r["dependency"]["usable"])
            choice="continue_profile" if r["margin"]>=0 else "restore_nominal"
            if r["decision"] is not None:
                t=inf["receiver_check"];proposal=inf.get("choice")
                require(disposition=="episode_closed" and r["started"]<=t<=r["at"] and t>=inf["end"],"receipt boundary")
                disposition=("late_or_unavailable" if inf["status"]!="proposal" or t>=inf["deadline"] else
                             "current_gate_rejected" if not ready or proposal not in ("hold",choice) else
                             "deferred" if proposal=="hold" else "admitted")
                require(disposition==r["decision"],"receiver decision")
                if disposition=="admitted" and proposal=="restore_nominal":
                    until=tick+3
            bad=bad+1 if r["margin"]<0 or not ready else 0
            fallback=bad>=3 and not recovering
            require(fallback==r["fallback"],"recovery trigger")
            if fallback:
                until=tick+3
                bad=0
        require(disposition==d["disposition"],"terminal receiver outcome")
        for a in inf["attempts"]:
            require(a["packet_sha256"]==d["packet_sha256"] and not a["injected"],"attempt linkage")
        if d["disposition"]=="admitted":
            require(inf["receiver_check"]<inf["deadline"] and inf["choice"] in p["admissible_decisions"][1:],"authority")


def bundle(raw, specs):
    ids=sorted(specs)
    get=lambda m: read(raw/specs[m]["directory"]/"full-fleet.json")
    return {"arm":read(raw/"arm.json"),"fleet":read(raw/"fleet/full-fleet.json"),"systems":[get(m) for m in ids]}


def publish_or_check(raw=None):
    specs=read(CFG/"profiles.json"); ids=sorted(specs)
    files={}; summary={}
    before=[read(BASE/specs[m]["directory"]/"full-fleet.json") for m in ids]
    check(before,specs)
    summary["published-before"]=metrics(before)
    for name in ARMS:
        z=OUT/"interventions"/(name+".json.gz")
        if raw:
            b=bundle(raw/name,specs)
            if name=="final":
                write(OUT/"epoch.json",b["arm"]);write(OUT/"fleet.json",b["fleet"])
                for d in b["systems"]:
                    m=d["model_id"];folder=specs[m]["directory"]
                    old=BASE/folder/"full-fleet.json"
                    write(OUT/folder/"before.json",{"model_id":m,"commit":"8699b5eb87ebd548969e2b3b9fa1ac9f6b5d79e5",
                        "path":old.relative_to(ROOT).as_posix(),"sha256":sha(old)})
                    write(OUT/folder/"after.json",d)
            else:
                z.parent.mkdir(parents=True,exist_ok=True)
                z.write_bytes(gzip.compress(packed(b),mtime=0))
        if name=="final":
            b={"arm":read(OUT/"epoch.json"),"fleet":read(OUT/"fleet.json"),"systems":[]}
            for m in ids:
                old=OUT/specs[m]["directory"]/"before.json";new=old.with_name("after.json");link=read(old)
                require(link["model_id"]==m and sha(BASE/specs[m]["directory"]/"full-fleet.json")==link["sha256"],"historical receipt")
                b["systems"].append(read(new))
                for p in (old,new):files[p.relative_to(OUT).as_posix()]=sha(p)
            for n in ("epoch.json","fleet.json"):files[n]=sha(OUT/n)
        else:
            b=json.loads(gzip.decompress(z.read_bytes()));files[z.relative_to(OUT).as_posix()]=sha(z)
        check(b["systems"],specs)
        a=b["arm"];require(a["arm"]==name and a["workers"]==2 and a["ticks"]==18 and a["ttl_s"]==1.15
                            and a["epoch_inputs_unchanged"] and a["adapter_sha256"]==sha(Path(__file__).with_name("run.py")),"arm manifest")
        summary[name]=metrics(b["systems"])
        summary[name]["median_policy_read_ms"]=1000*statistics.median(v for vs in a["policy_read_wall_s_by_model"].values() for v in vs)
        summary[name]["peak_active"]=max(len(r["active"]) for r in b["fleet"])
        summary[name]["peak_queued"]=max(len(r["queued"]) for r in b["fleet"])
        summary[name]["setup_s"]=a["verified_policy_setup_s"]
    for mode in ("burst","uncontended"):
        z=OUT/"interventions"/("inference-only-"+mode+".json.gz")
        if raw:z.write_bytes(gzip.compress(packed(read(raw/"inference-only"/(mode+".json"))),mtime=0))
        rows=json.loads(gzip.decompress(z.read_bytes()));files[z.relative_to(OUT).as_posix()]=sha(z)
        require(sorted(r["model_id"] for r in rows)==ids,"inference replay population")
        for r in rows:
            d=read(OUT/specs[r["model_id"]]["directory"]/"after.json")
            require(r["packet_sha256"]==d["packet_sha256"] and math.isclose(r["deadline"]-r["issued"],1.15)
                    and r["authority"]=="none" and all(a["packet_sha256"]==r["packet_sha256"] for a in r["attempts"]),"inference-only custody")
        summary["inference-only-"+mode]={"proposals":sum(r["status"]=="proposal" for r in rows),
            "expired_before_worker":sum(r["worker_start"]>=r["deadline"] for r in rows),
            "median_worker_wait_ms":1000*statistics.median(r["worker_start"]-r["issued"] for r in rows),
            "systems":len(rows)}
    for n,v in (("summary.json",summary),("sha256.json",files)):
        if raw:write(OUT/n,v)
        else:require(read(OUT/n)==v,n)
    print(f"Verified the historical arm, {len(ARMS)} full-fleet runs and two 131-packet inference controls.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--collect",type=Path)
    publish_or_check(p.parse_args().collect)
