"""Full native replay of the saved RRCA controls and promoted repair."""
import argparse
import gzip
import json
import os
import runpy
import sys
import tempfile
from pathlib import Path
from receipts import ARMS, BASE, CFG, OUT, read, require, sha, write

sys.path.insert(0,str(CFG))
from audit import verify_episode
from campaign import PRODUCER, CONSUMER, thesis_modules


def replay(up,runtime):
    sys.path[:0]=[str(up),str(up/"evidence")]
    from model_policy_engine import store
    from aps_telemetry import native_observation
    specs=read(CFG/"profiles.json"); ids=[PRODUCER,CONSUMER,*sorted(set(specs)-{PRODUCER,CONSUMER})]
    sup,_=thesis_modules(runtime); results={}
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.pop("MODEL_POLICY_KEYRING_FILE",None)
        os.environ["MODEL_POLICY_HOME"]=str(store.initialize(Path(tmp)))
        modules={}
        for m in ids:
            s=specs[m];source=up/s["source"]["path"]
            require(sha(source)==s["source"]["sha256"] and sha(up/s["policy"]["path"])==s["policy"]["sha256"],m)
            modules[m]=runpy.run_path(str(source))
        for arm in ("published-before",*ARMS):
            if arm in ("published-before","final"):
                root,file=(BASE,"full-fleet.json") if arm=="published-before" else (OUT,"after.json")
                records={m:read(root/specs[m]["directory"]/file) for m in ids}
            else:
                b=json.loads(gzip.decompress((OUT/"interventions"/(arm+".json.gz")).read_bytes()))
                records={r["model_id"]:r for r in b["systems"]}
            for m in ids:
                verify_episode(m,specs[m],"full-fleet",records[m],modules[m],native_observation,sup,records[PRODUCER])
            results[arm]={"systems":len(records),"verified_ticks":sum(len(r["trajectory"]) for r in records.values())}
            print(arm,results[arm],flush=True)
    return results


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--upstream",type=Path,required=True);p.add_argument("--runtime",type=Path,required=True)
    p.add_argument("--write",action="store_true");args=p.parse_args()
    result=replay(args.upstream.resolve(),args.runtime)
    path=OUT/"native-replay.json"
    if args.write:write(path,result)
    else:require(read(path)==result,"native replay")
