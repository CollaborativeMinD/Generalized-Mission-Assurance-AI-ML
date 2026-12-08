"""Matched live worker tests with the native clocks removed."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import threading
import time
import json
from run import TAGS, TTL, WORKERS, save, thesis_modules


def run(root, runtime, output):
    sup,_=thesis_modules(runtime)
    offers=[]
    for p in root.glob("*/full-fleet.json"):
        if p.parent.name!="fleet":
            row=json.loads(p.read_bytes())
            offers.append((row["inference"]["issued"],row["model_id"],row["packet"]))
    if len(offers)!=131 or output.exists():
        raise ValueError("expected 131 source offers and a fresh destination")
    offers.sort()
    for mode in ("burst","uncontended"):
        for tag in TAGS:
            sup.http("/api/generate",{"model":tag,"prompt":"","stream":False,"keep_alive":"30m","options":{"num_ctx":4096}},60)
        done=[]
        def request(m,packet,issued):
            start=time.perf_counter()
            r=sup.infer(packet,"live",start,threading.Event(),issued+TTL)
            return {"model_id":m,"packet_sha256":sup.digest(packet),"authority":"none",
                    "issued":issued,"worker_start":start,"deadline":issued+TTL,**r}
        with ThreadPoolExecutor(WORKERS) as pool:
            origin=time.perf_counter()
            for offset,m,packet in offers:
                if mode=="burst":
                    time.sleep(max(0.,origin+offset-offers[0][0]-time.perf_counter()))
                f=pool.submit(request,m,packet,time.perf_counter())
                done.append(f)
                if mode=="uncontended":
                    f.result()
        save(output/(mode+".json"),[f.result() for f in done])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("source","runtime","output"):
        p.add_argument("--"+arg,type=Path,required=True)
    args=p.parse_args()
    run(args.source,args.runtime,args.output)
