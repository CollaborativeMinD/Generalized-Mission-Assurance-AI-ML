"""Release all 131 system clocks together against the same two inference workers."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import platform
import runpy
import subprocess
import sys
import tempfile
import threading
import psutil

from campaign import (Fleet, PROFILES, TAGS, WORKERS, episode, filehash, observed_policies,
                      save, thesis_modules)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("upstream","runtime","out"):
        parser.add_argument("--"+key,type=Path,required=True)
    args=parser.parse_args()
    out=args.out
    manifest=json.loads((out/"manifest.json").read_bytes())
    if (out/"full-fleet-manifest.json").exists() or manifest["pilot"]:
        raise ValueError("full-fleet arm requires a completed ordinary run and a fresh arm")
    specs=json.loads(PROFILES.read_bytes())
    ids=manifest["models"]
    if len(ids)!=131 or set(ids)!=set(specs):
        raise ValueError("incomplete roster")
    for spec in specs.values():
        if not (out/spec["directory"]/"tier-coverage.json").is_file():
            raise ValueError("ordinary arms or coverage probes incomplete")
    up=args.upstream.resolve()
    sys.path[:0]=[str(up),str(up/"evidence")]
    import model_policy_engine as engine
    from model_policy_engine import store
    from aps_telemetry import native_observation
    sup,temporal=thesis_modules(args.runtime)
    inventory={r["name"]:r["digest"] for r in sup.http("/api/tags")["models"]}
    if any(inventory.get(tag)!=sha for tag,sha in TAGS.items()):
        raise ValueError("model digest mismatch")
    if not (out/"workstation.json").exists():
        try:
            gpu=subprocess.check_output(["nvidia-smi","--query-gpu=name,driver_version,memory.total",
                                         "--format=csv,noheader"],text=True).strip()
        except (OSError,subprocess.CalledProcessError):
            gpu=None
        save(out/"workstation.json",{"python":sys.version,"os":platform.platform(),"cpu":platform.processor(),
             "logical_cpus":psutil.cpu_count(),"physical_cpus":psutil.cpu_count(logical=False),
             "ram_bytes":psutil.virtual_memory().total,"psutil":psutil.__version__,
             "ollama":sup.http("/api/version"),"gpu_name_driver_total_memory":gpu})
    for tag in TAGS:
        sup.http("/api/generate",{"model":tag,"prompt":"","stream":False,"keep_alive":"30m","options":{"num_ctx":4096}},60)
    saved_loader=engine.load_model
    def load(model):
        loaded=saved_loader(model)
        reads=observed_policies.get()
        if reads is not None:
            reads.add((loaded.model_id,loaded.version))
        return loaded
    engine.load_model=load
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.pop("MODEL_POLICY_KEYRING_FILE",None)
        os.environ["MODEL_POLICY_HOME"]=str(store.initialize(Path(tmp)))
        modules={m:runpy.run_path(str(up/specs[m]["source"]["path"])) for m in ids}
        save(out/"full-fleet-manifest.json",{"started_utc":datetime.now(timezone.utc).isoformat(),
             "model_ids":ids,"parent_manifest_sha256":filehash(out/"manifest.json"),
             "harness_sha256":filehash(Path(__file__)),"workers":WORKERS,"barrier_parties":len(ids)})
        barrier=threading.Barrier(len(ids))
        fleet=Fleet("full-fleet",out,sup)
        def run(m):
            barrier.wait(timeout=60)
            episode(m,specs[m],modules[m],fleet,temporal,native_observation,None)
        try:
            with ThreadPoolExecutor(len(ids)) as pool:
                list(pool.map(run,ids))
        finally:
            fleet.close()


if __name__=="__main__":
    main()
