"""Run the thesis supervisor against clocked, independently advancing governed functions."""
import argparse
from contextvars import ContextVar
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import runpy
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import types
import zipfile

import psutil
from native import UPSTREAM, RUNTIME, call, digest, drive, measure, prepare

HERE = Path(__file__).resolve().parent
PROFILES = HERE/"profiles.json"
TICKS = 18
WORKERS = 2
COHORT = 8
TTL = 1.15
PRODUCER = "network-and-compute/compute_queueing_limits/littles_law_queue"
CONSUMER = "hardware_viability/queue/queue_margin"
TAGS = {"qwen3:0.6b":"7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435",
        "qwen3:1.7b":"8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7",
        "qwen3:4b-instruct":"0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"}
clock = time.perf_counter
observed_policies = ContextVar("observed_policies", default=None)


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(json.dumps(obj, ensure_ascii=True, separators=(",",":"), sort_keys=True, allow_nan=False).encode()+b"\n")
    tmp.replace(path)


def filehash(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def thesis_modules(archive):
    if filehash(archive) != RUNTIME:
        raise ValueError("thesis runtime digest differs")
    def load(z, name):
        module = types.ModuleType(name)
        source = z.read("work/rust-lab/"+name+".py")
        exec(compile(source, name, "exec"), module.__dict__)
        return module
    with zipfile.ZipFile(archive) as z:
        return load(z,"study/supervisor"),load(z,"harness/gated/temporal")


class Fleet:
    def __init__(self, arm, out, sup):
        self.arm, self.out, self.sup = arm, out, sup
        self.pool = ThreadPoolExecutor(WORKERS)
        self.lock = threading.Lock()
        self.active, self.queued, self.running = set(), set(), set()
        self.live = {}
        self.sampling = threading.Event()
        self.samples = []
        self.origin = clock()
        self.observer = threading.Thread(target=self.observe)
        self.observer.start()

    def observe(self):
        integral = debt = 0.
        previous = clock()
        while not self.sampling.is_set():
            now = clock()
            with self.lock:
                active, queued, running = map(sorted,(self.active,self.queued,self.running))
                states = {m:self.live[m] for m in active if m in self.live}
            vm = psutil.virtual_memory()
            pressure = (len(queued)+len(running))/WORKERS
            dt = now - previous
            excess = pressure - 0.75
            integral += max(0.,excess)*dt
            debt = max(0.,debt+dt*(excess if excess>0 else -0.25))
            self.samples.append({"at":now,"active":active,"queued":queued,"running":running,
                                 "worker_margin":1-pressure,"worker_IPD_s":integral,"worker_D_s":debt,
                                 "memory_available_bytes":vm.available, "memory_margin":vm.available/vm.total,
                                 "host_cpu_percent":psutil.cpu_percent(),"min_system_margin":min(
                                    (r["margin"] for r in states.values()),default=None),
                                 "min_tick_slack_s":min((r["slack"] for r in states.values()),default=None)})
            previous = now
            self.sampling.wait(.05)

    def request(self, model, packet, issued, deadline):
        with self.lock:
            self.queued.add(model)
        def job():
            start = clock()
            with self.lock:
                self.queued.remove(model)
                self.running.add(model)
            try:
                result = self.sup.infer(packet,"live",start,threading.Event(),deadline)
                return {**result,"worker_start":start,"issued":issued,"deadline":deadline}
            finally:
                with self.lock:
                    self.running.remove(model)
        return self.pool.submit(job)

    def close(self):
        self.pool.shutdown()
        self.sampling.set()
        self.observer.join()
        save(self.out/"fleet"/(self.arm+".json"),self.samples)


def tier_metrics(attempts):
    result = {}
    for tag, sha in TAGS.items():
        rows = [a for a in attempts if a["model"]==tag]
        replies = [a["reply"] for a in rows if a["reply"]]
        result[tag] = {"digest":sha,"attempts":len(rows),"replies":len(replies),
                       "valid_proposals":sum(a["proposal"] is not None for a in rows),
                       "client_s":sum(a["end"]-a["start"] for a in rows),
                       **{k:sum(r.get(k,0) for r in replies) for k in
                          ("prompt_eval_count","eval_count","load_duration","eval_duration","total_duration")}}
    return result


def episode(model, spec, module, fleet, temporal, native_adapter, peer_baseline):
    import inspect
    epoch = digest([model,fleet.arm,fleet.origin])
    period = spec["period_ms"]/1000
    trace = []
    previous = future = packet = result = disposition = None
    policy_reads = set()
    token = observed_policies.set(policy_reads)
    until = bad = 0
    exposure = debt = 0.
    origin = last = clock()
    with fleet.lock:
        fleet.active.add(model)
    try:
        for tick in range(TICKS):
            scheduled = origin + tick*period
            time.sleep(max(0.,scheduled-clock()))
            began = clock()
            recovering = tick < until
            disturbed = tick%8 in (2,3,4,5,6) and not recovering
            inputs = drive(spec, disturbed, previous)
            dependency = None
            if model == CONSUMER:
                if fleet.arm == "isolated":
                    sample = peer_baseline[tick] if peer_baseline else None
                else:
                    with fleet.lock:
                        sample = fleet.live.get(PRODUCER)
                if sample is not None:
                    age = 0. if fleet.arm=="isolated" else clock()-sample["at"]
                    dependency = {"source":PRODUCER,"source_tick":sample["tick"],"source_epoch":sample["epoch"],
                                  "output":sample["backlog_items"],"unit":"items","age_s":age,"usable":0<=age<3*period}
                    if dependency["usable"]:
                        inputs["args"][0]=math.ceil(sample["backlog_items"])
            value = call(module,spec["operation"],inputs)
            backlog = module["compute_little_law_queue_length"](*inputs["args"][:2]) if model==PRODUCER else None
            previous = value
            obs = {"label":spec["label"],"observed":value}
            if "upper_arg" in spec["native_binding"]:
                obs["inputs"]=dict(inspect.signature(module[spec["operation"]]).bind(*inputs["args"],**inputs["kwargs"]).arguments)
            native = native_adapter(model,obs)
            margin = measure(spec,value)
            native_m = float(__import__("fractions").Fraction(native["m"])) if "m" in native else None
            if native_m is not None:
                margin = min(margin,native_m)
            ready = model!=CONSUMER or bool(dependency and dependency["usable"])
            now = clock()
            pressure = 1-margin
            excess = pressure-0.75
            dt = now-last
            exposure += max(0.,excess)*dt
            debt = max(0.,debt+dt*(excess if excess>0 else -0.25))
            last = now
            choice = "continue_profile" if margin>=0 else "restore_nominal"
            if tick==2:
                issued = now
                packet = {"model_id":model,"epoch":epoch,"issued_tick":tick,"operation":spec["operation"],
                          "output":value,"native_semantics":spec["native_binding"],"native_observation":native,
                          "observation_period_ms":spec["period_ms"],"tracking_field":spec["tracking"],
                          "pressure_clipped":min(1.,max(0.,pressure)),"signed_margin":margin,
                          "IPD_pressure_s":exposure,"D_pressure_s":debt,"ttl_s":TTL,
                          "dependency":dependency,"admissible_decisions":["hold",choice] if ready else ["hold"]}
                future=fleet.request(model,packet,issued,issued+TTL)
            decision = None
            if future and future.done() and result is None:
                result=future.result()
                proposed=result.get("choice")
                result["receiver_check"]=clock()
                if result["status"]!="proposal" or not temporal.fits(result["receiver_check"],result["deadline"],0):
                    disposition="late_or_unavailable"
                elif not ready or proposed not in ("hold",choice):
                    disposition="current_gate_rejected"
                elif proposed=="hold":
                    disposition="deferred"
                else:
                    disposition="admitted"
                    if proposed=="restore_nominal":
                        until=tick+3
                decision=disposition
            bad = bad+1 if margin<0 or not ready else 0
            fallback = bad>=3 and not recovering
            if fallback:
                until=tick+3
                bad=0
            finish = clock()
            row={"tick":tick,"epoch":epoch,"at":finish,"scheduled":scheduled,"started":began,
                 "slack":scheduled+period-finish,"inputs":inputs,"value":value,"native":native,
                 "tracking_margin":measure(spec,value),"margin":margin,"IPD_s":exposure,"D_s":debt,
                 "recovery_active":recovering,"fallback":fallback,"decision":decision,"dependency":dependency}
            trace.append(row)
            if model==PRODUCER:
                row["backlog_items"]=backlog
            with fleet.lock:
                fleet.live[model]=row
        if result is None:
            result=future.result()
            disposition="episode_closed"
    finally:
        observed_policies.reset(token)
        with fleet.lock:
            fleet.active.discard(model)
    if policy_reads != {(model,spec["policy"]["revision"])}:
        raise ValueError((model,policy_reads))
    record={"model_id":model,"arm":fleet.arm,"epoch":epoch,"profile_sha256":digest(spec),
            "observed_revisions":sorted(policy_reads),
            "source":spec["source"],"policy":spec["policy"],"origin":origin,"trajectory":trace,
            "packet":packet,"packet_sha256":digest(packet),"inference":result,"disposition":disposition,
            "slm_metrics":tier_metrics(result["attempts"])}
    save(fleet.out/spec["directory"]/(fleet.arm+".json"),record)
    return trace


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--upstream",type=Path,required=True)
    p.add_argument("--runtime",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--prepare",action="store_true")
    p.add_argument("--pilot",action="store_true")
    args=p.parse_args()
    up=args.upstream.resolve()
    if subprocess.check_output(["git","rev-parse","HEAD"],cwd=up,text=True).strip()!=UPSTREAM:
        raise ValueError("upstream revision mismatch")
    sys.path[:0]=[str(up),str(up/"evidence")]
    from model_policy_engine import store
    import model_policy_engine
    loader=model_policy_engine.load_model
    def observed_load(requested):
        loaded=loader(requested)
        reads=observed_policies.get()
        if reads is not None:
            reads.add((loaded.model_id,loaded.version))
        return loaded
    model_policy_engine.load_model=observed_load
    from aps_telemetry import native_observation
    sup,temporal=thesis_modules(args.runtime)
    inventory={r["name"]:r["digest"] for r in sup.http("/api/tags")["models"]}
    if any(inventory.get(tag)!=sha for tag,sha in TAGS.items()) or list(TAGS)!=sup.MODELS:
        raise ValueError("endpoint or ladder identity mismatch")
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.pop("MODEL_POLICY_KEYRING_FILE",None)
        os.environ["MODEL_POLICY_HOME"]=str(store.initialize(Path(tmp)))
        index=json.loads((up/"evidence/index.json").read_bytes())
        if args.prepare:
            save(PROFILES,prepare(up,index["models"]))
            return
        warmup={}
        for tag in TAGS:
            warm = sup.http("/api/generate",{"model":tag,"prompt":"","stream":False,"keep_alive":"30m",
                                             "options":{"num_ctx":4096}},timeout=60)
            warmup[tag]={k:warm.get(k) for k in ("model","done","load_duration","total_duration")}
        specs=json.loads(PROFILES.read_bytes())
        ids=[PRODUCER,CONSUMER,*sorted(set(specs)-{PRODUCER,CONSUMER})]
        if args.pilot:
            ids=ids[:4]
        if (args.out/"manifest.json").exists():
            raise ValueError("use a fresh output directory")
        modules={}
        for model in ids:
            spec=specs[model]
            source=up/spec["source"]["path"]
            if filehash(source)!=spec["source"]["sha256"] or filehash(up/spec["policy"]["path"])!=spec["policy"]["sha256"]:
                raise ValueError(model)
            modules[model]=runpy.run_path(str(source))
        manifest={"started_utc":datetime.now(timezone.utc).isoformat(),"models":ids,"model_digests":TAGS,
                  "upstream":UPSTREAM,"runtime_sha256":RUNTIME,"profiles_sha256":filehash(PROFILES),
                  "harness_sha256":{n:filehash(HERE/n) for n in ("campaign.py","native.py")},
                  "workers":WORKERS,"cohort":COHORT,"ttl_s":TTL,"ticks":TICKS,"pilot":args.pilot,
                  "warmup":warmup, "resident_after_warmup":[r["name"] for r in sup.http("/api/ps")["models"]]}
        save(args.out/"manifest.json",manifest)
        peer=None
        for arm in ("isolated","concurrent"):
            fleet=Fleet(arm,args.out,sup)
            width=1 if arm=="isolated" else COHORT
            try:
                with ThreadPoolExecutor(width) as plants:
                    for start in range(0,len(ids),width):
                        group=ids[start:start+width]
                        jobs=[plants.submit(episode,m,specs[m],modules[m],fleet,temporal,native_observation,peer) for m in group]
                        for m,j in zip(group,jobs):
                            trace=j.result()
                            if arm=="isolated" and m==PRODUCER:
                                peer=trace
                        if start%8==0:
                            print(arm,start+len(group),"/",len(ids),flush=True)
            finally:
                fleet.close()
        for m in ids:
            folder=args.out/specs[m]["directory"]
            arms=[json.loads((folder/(a+".json")).read_bytes()) for a in ("isolated","concurrent")]
            packet=arms[0]["packet"]
            probes={}
            for tag in TAGS:
                if any(a["slm_metrics"][tag]["replies"] for a in arms):
                    continue
                # Measure a missing tier independently, outside the plant arms and without authority.
                single=types.FunctionType(sup.infer.__code__,{**sup.__dict__,"MODELS":[tag]})
                now=clock()
                probes[tag]=single(packet,"live",now,threading.Event(),now+10)
            save(folder/"tier-coverage.json",{"model_id":m,"packet_sha256":digest(packet),
                 "source_epoch":arms[0]["epoch"],"authority":"none","probes":probes,
                 "slm_metrics":tier_metrics([a for p in probes.values() for a in p["attempts"]])})


if __name__=="__main__":
    main()
