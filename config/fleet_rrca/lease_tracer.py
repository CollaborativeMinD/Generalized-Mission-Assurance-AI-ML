"""Exercise the native lease's authority boundary in a fresh private policy deployment."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import re
import runpy
import sys
import tempfile
import threading
from receipts import OUT, require, write


def test(up):
    sys.path.insert(0,str(up))
    import model_policy_engine as engine
    from model_policy_engine import store
    from model_policy_engine.locking import state_transaction
    from model_policy_engine.policy_loader import PolicySecurityError
    from model_policy_engine.schema import catalog
    model="hardware_viability/thermal/thermal_margin"
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.pop("MODEL_POLICY_KEYRING_FILE",None)
        home=store.initialize(Path(tmp))
        os.environ["MODEL_POLICY_HOME"]=str(home)
        path=home/"active"/catalog()[model]
        draft=home/"drafts"/catalog()[model]
        mod=runpy.run_path(str(up/"model_families"/(model+".py")))
        load=lambda:store._loader(home,model).load(path,allow_fallback=False)
        original=load()
        v=original.version.split(".")
        new_version=".".join([*v[:2],str(int(v[2])+1)])
        draft.write_text(re.sub('^version = "[^"]+"$',f'version = "{new_version}"',draft.read_text(),flags=re.M))
        entered=threading.Event()
        def publish():
            entered.set()
            store.publish(home,draft)
        with ThreadPoolExecutor(1) as pool:
            with state_transaction(home/"state"):
                p=load()
                fut=pool.submit(publish)
                require(entered.wait(5),"publisher did not start")
                try:fut.result(timeout=.1)
                except TimeoutError:pass
                else:raise ValueError("writer crossed active lease")
                require(load().version==original.version,"epoch changed")
                saved=engine.load_model
                def pinned(k):
                    if k!=p.model_id:raise ValueError("wrong model")
                    return p
                engine.load_model=pinned
                try:
                    require(mod["compute_thermal_margin"](40,70)==30,"ordinary call result")
                    try:mod["compute_thermal_margin"]("40",70)
                    except (TypeError,ValueError):pass
                    else:raise ValueError("argument validation bypassed")
                finally:engine.load_model=saved
            fut.result(timeout=10)
        require(load().version==new_version,"next epoch publication lost")
        # Strict entry must fail even when a valid last-known-good revision exists.
        path.write_bytes(path.read_bytes()+b"\n# unsigned mutation\n")
        try:load()
        except PolicySecurityError:pass
        else:raise ValueError("unsigned epoch admitted")
        return {"model_id":model,"original_revision":original.version,"next_revision":new_version,
                "concurrent_publisher_blocked_during_lease":True,"new_revision_visible_after_release":True,
                "invalid_input_denied":True,"strict_entry_rejected_tampering_with_prior_good_state":True}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--upstream",type=Path,required=True)
    args=p.parse_args();write(OUT/"lease-tracer.json",test(args.upstream.resolve()))
