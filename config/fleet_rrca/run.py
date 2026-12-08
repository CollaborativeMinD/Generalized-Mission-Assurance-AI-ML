"""Controlled interventions on the original barrier-released fleet."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
from urllib.error import URLError

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"governed_fleet"))
from campaign import (Fleet, PROFILES, RUNTIME, TAGS, TICKS, TTL, WORKERS, episode,
                      filehash, observed_policies, save, thesis_modules)
from native import digest
import hashlib


def invalid_signature(reply):
    message = reply.get("message", {})
    calls = [c.get("function", {}) for c in message.get("tool_calls", [])]
    # Tool call IDs and the stream's timestamps are generated afresh.
    return digest([message.get("content", ""), [(c.get("name"), c.get("arguments")) for c in calls]])


def supervisor(sup, mode):
    def infer(packet, live, start, stop, deadline):
        if mode == "off":
            return {"status":"no_inference_control","attempts":[],"end":time.perf_counter()}
        attempts = []
        tools = sup.catalog(packet)
        for tag in sup.MODELS:
            tier_end = min(time.perf_counter()+10,deadline)
            prior = None
            for number in range(1,4):
                now=time.perf_counter()
                if now>=tier_end or stop.is_set():
                    return {"status":"deadline","attempts":attempts,"end":now}
                data={"model":tag,"stream":False,"think":False,"tools":tools,
                      "messages":[{"role":"system","content":"Use exactly one native tool. Prefer the eligible cue-matched submission. Use hold when none is eligible."},
                                  {"role":"user","content":sup.encoded(packet).decode()}],
                      "options":{"temperature":0,"seed":1731,"num_ctx":4096,"num_predict":80}}
                try:
                    reply=sup.http("/api/chat",data,max(.001,tier_end-now))
                    choice=sup.parse(reply,packet)
                    error=None
                except (OSError,ValueError) as exc:
                    reply,choice,error=None,None,str(exc)
                end=time.perf_counter()
                row={"model":tag,"attempt":number,"start":now,"end":end,"error":error,"reply":reply,
                     "proposal":choice,"packet_sha256":digest(packet),"injected":False}
                attempts.append(row)
                if end>=tier_end or stop.is_set() or error:
                    return {"status":"deadline" if end>=tier_end or stop.is_set() else "transport_error",
                            "attempts":attempts,"end":end}
                if choice is not None:
                    return {"status":"proposal","choice":choice,"attempts":attempts,"end":end}
                signature=invalid_signature(reply)
                if number==2 and signature==prior:
                    row["escalation_reason"]="two identical invalid replies on the same packet"
                    break
                prior=signature
        return {"status":"exhausted","attempts":attempts,"end":time.perf_counter()}
    return sup if mode=="stock" else SimpleNamespace(infer=infer)


def run(args):
    import psutil
    up=args.upstream.resolve()
    sys.path[:0]=[str(up),str(up/"evidence")]
    from model_policy_engine import store
    from model_policy_engine.locking import state_transaction
    import model_policy_engine as engine
    from aps_telemetry import native_observation
    from model_policy_engine.schema import catalog
    baseline=HERE.parents[1]/"evidence/governed-fleet"
    specs=json.loads(PROFILES.read_bytes())
    ids=json.loads((baseline/"manifest.json").read_bytes())["models"]
    sup,temporal=thesis_modules(args.runtime)
    if args.out.exists():
        raise ValueError("fresh arm directory required")
    inventory={r["name"]:r["digest"] for r in sup.http("/api/tags")["models"]}
    if not all(inventory.get(k)==v for k,v in TAGS.items()):
        raise ValueError("inference model revision mismatch")
    for tag in TAGS:
        sup.http("/api/generate",{"model":tag,"prompt":"","stream":False,"keep_alive":"30m","options":{"num_ctx":4096}},60)
    wall=time.perf_counter
    local=threading.local()
    registered={}
    timings={m:[] for m in ids}
    normal=engine.load_model
    def read(model):
        a=wall()
        reads=observed_policies.get()
        if reads is None:
            return normal(model)
        if local.owner!=model:
            raise ValueError("foreign policy requested by native clock")
        policy=registered[model] if args.native=="leased" else normal(model)
        reads.add((policy.model_id,policy.version))
        timings[model].append(wall()-a)
        return policy
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.pop("MODEL_POLICY_KEYRING_FILE",None)
        home=store.initialize(Path(tmp))
        os.environ["MODEL_POLICY_HOME"]=str(home)
        modules={}
        for m in ids:
            s=specs[m]
            if filehash(up/s["source"]["path"])!=s["source"]["sha256"] or filehash(home/"active"/catalog()[m])!=s["policy"]["sha256"]:
                raise ValueError(m)
            modules[m]=runpy.run_path(str(up/s["source"]["path"]))
        def signature():
            h=hashlib.sha256()
            for m in ids:
                p=home/"active"/catalog()[m]
                for f in [p,p.with_suffix(".toml.manifest.json")]:
                    h.update(f.read_bytes())
            h.update((home/"keyring.json").read_bytes())
            return h.hexdigest()
        lock=state_transaction(home/"state") if args.native=="leased" else nullcontext()
        with lock:
            a=wall()
            signature_before=signature()
            if args.native=="leased":
                # This private publisher transaction spans the complete run. Snapshot construction
                # uses the engine's strict load, including signature, admission and rollback checks.
                for m in ids:
                    p=home/"active"/catalog()[m]
                    policy=store._loader(home,m).load(p,allow_fallback=False)
                    if (policy.model_id,policy.version)!=(m,specs[m]["policy"]["revision"]):
                        raise ValueError("incorrect epoch binding")
                    registered[m]=policy
            setup=wall()-a
            engine.load_model=read
            barrier=threading.Barrier(len(ids))
            fleet=Fleet("full-fleet",args.out,supervisor(sup,args.inference))
            def execute(m):
                local.owner=m
                barrier.wait(timeout=60)
                episode(m,specs[m],modules[m],fleet,temporal,native_observation,None)
            try:
                with ThreadPoolExecutor(len(ids)) as pool:
                    list(pool.map(execute,ids))
            finally:
                fleet.close()
                engine.load_model=normal
                registered.clear()
            if signature()!=signature_before:
                raise ValueError("governed artifacts changed during the epoch")
        save(args.out/"arm.json",{"arm":args.out.name,"native":args.native,"inference":args.inference,
             "ended_utc":datetime.now(timezone.utc).isoformat(),"ticks":TICKS,"ttl_s":TTL,"workers":WORKERS,
             "profiles_sha256":filehash(PROFILES),"runtime_sha256":RUNTIME,"adapter_sha256":filehash(Path(__file__)),
             "roster":ids,"host_logical_cpus":psutil.cpu_count(),"verified_policy_setup_s":setup,
             "resident":[r["name"] for r in sup.http("/api/ps")["models"]],
             "policy_read_wall_s_by_model":timings,"epoch_inputs_unchanged":True})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("upstream","runtime","out"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--native",choices=("ordinary","leased"),required=True)
    p.add_argument("--inference",choices=("stock","off","escalate"),required=True)
    run(p.parse_args())
