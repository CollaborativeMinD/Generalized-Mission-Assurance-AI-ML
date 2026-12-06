"""Windows replay entry point. Invoke from the restored release directory."""
from pathlib import Path
import argparse, hashlib, json, os, runpy, secrets, shutil, subprocess, sys, tempfile, time, uuid, zipfile
ROOT=Path(__file__).resolve().parent
H=ROOT/"hmt-flat"
G=ROOT/"var/graphbrain-study"
R=ROOT/"runtime"
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def launch(ver,*args,cwd=None,env=None):
    subprocess.run(["py","-"+ver,"-I","-B",str(Path(__file__).resolve()),"_child",*map(str,args)],check=True,cwd=cwd,env=env)
def deps(ver):
    tag="cp"+ver.replace(".","")
    archive=R/(tag+"-win-amd64.zip")
    dest=ROOT/".replay"/tag
    pin=sha(archive)
    stamp=dest/".installed"
    if stamp.exists() and stamp.read_text()==pin:return dest
    dest.mkdir(exist_ok=True,parents=True)
    with zipfile.ZipFile(archive) as z:z.extractall(dest)
    stamp.write_text(pin)
    return dest
def child():
    sys.dont_write_bytecode=True
    abi=f"cp{sys.version_info.major}{sys.version_info.minor}"
    # Isolated interpreter startup; the restored distributions take priority.
    sys.path[:0]=[str(ROOT/".replay"/abi),str(H/"src"),str(H/"experiments"),str(G)]
    if os.getenv("THESIS_DB_CONTAINER"):
        original=subprocess.check_output
        def docker_alias(cmd,*a,**kw):
            if isinstance(cmd,list) and cmd[:3] in (["docker","port","graphbrain-aps-study"],["docker","exec","graphbrain-aps-study"]):
                cmd=[*cmd[:2],os.environ["THESIS_DB_CONTAINER"],*cmd[3:]]
            return original(cmd,*a,**kw)
        subprocess.check_output=docker_alias
    sys.argv=sys.argv[2:]
    if sys.argv[0]=="aps-transfer" or Path(sys.argv[0]).name=="candidate_routing_probe.py":
        source=ROOT/".replay/historical-transfer"
        with zipfile.ZipFile(next((H/"var/aps-transfer-wheel").glob("*.whl"))) as z:z.extractall(source)
        sys.path.insert(0,str(source))
        if sys.argv[0]=="aps-transfer":
            from aps_transfer.__main__ import main
            raise SystemExit(main())
    if sys.argv[0]=="audit-graph":
        import verify_final_failover as reciprocal
        import verify_capability_ladder as ladder
        from postgres_adapter import lab_connection
        from verify_broader_retries import verify as broader
        from verify_workday_retrieval import score as month
        from verify_annual_retrieval import verify as annual
        pilot=json.loads((G/"study-receipt.json").read_bytes())
        retry=json.loads((G/"retry-receipt.json").read_bytes())
        assert pilot["parity_cases"]==25 and {arm:sum(r["exact"] for r in pilot["rows"] if r["arm"]==arm) for arm in ("raw","contract")}=={"raw":2,"contract":25}
        assert retry["parent_sha256"]==sha(G/"study-receipt.json") and len(retry["rows"])==7
        for name,fn in [("broader-retry",broader),("workday-level25-run",month),("annual-level35",annual)]:
            print("Scoring",name,flush=True)
            fn(G/name)
        base=G/"five-year-level5-run"
        recorded=json.loads((base/"verification.json").read_bytes())["chain"]
        # The historical reciprocal checkpoint is a verified prefix of the later database.
        old=reciprocal.freeze
        def prefix(path,value):
            if path==base/"verification.json":
                db=lab_connection()
                try:
                    row=db.execute("SELECT chain_hash FROM gb_events ORDER BY seq LIMIT 1 OFFSET ?",[recorded["events"]-1]).fetchone()
                    assert row==(recorded["head_chain_hash"],) and value["chain"]["events"]>=recorded["events"] and value["chain"]["status"]=="PASS"
                finally:db.close()
                value={**value,"chain":recorded}
            old(path,value)
        reciprocal.freeze=prefix
        reciprocal.write_results=lambda *args:None
        ladder.write_tables=lambda *args:None
        reciprocal.verify(base)
        ladder.verify(G/"five-year-capability")
        latency=G/"five-year-capability"
        stats=json.loads((latency/"latency-scores.json").read_bytes())
        assert stats["source"]==sha(latency/"latency-events.jsonl") and stats["protocol"]==sha(latency/"latency-protocol.json")
        import math
        rows=[json.loads(s) for s in (latency/"latency-events.jsonl").read_bytes().splitlines()]
        for arm,s in stats["arms"].items():
            sample=[r for r in rows if r["arm"]==arm]
            times=sorted(r["wall_s"] for r in sample)
            exact=[r for r in sample if r["end"] in ("document","defer")]
            assert len(sample)==s["tasks"] and len(exact)==s["exact"] and sum(r["wall_s"]<=10 for r in exact)==s["exact_under_10s"]
            assert times[math.ceil(len(times)*.95)-1]==s["task_wall_s"]["p95"]
        # Exercise a new admissible read at the restored location on the disposable copy.
        import broaden_retries as prior
        area=base/"2027"
        bank=json.loads((area/"workload.json").read_bytes())
        stage=next(p for c in bank["cases"] for p in c["path"] if p["expected"])
        key=stage["expected"]
        service=prior.PostgresService(area/"corpus")
        try:
            rec=prior.lookup(service,json.loads((area/"snapshot.json").read_bytes())["snapshot"],key,"release-"+uuid.uuid4().hex)
            hit=rec["result"]["results"][0]
            assert rec["status"]=="PASS" and hit["path"]==key+".md" and hit["source_sha256"]=="sha256:"+bank["files"][key+".md"]
        finally:service.close()
        print("PostgreSQL receipt, journal, score, latency and fresh admitted read checks passed.",flush=True)
    else:
        path=Path(sys.argv[0]).resolve()
        sys.path.insert(0,str(path.parent))
        runpy.run_path(str(path),run_name="__main__")
def graph(action="audit-graph",fresh=None):
    deps("3.13")
    name="aps-thesis-"+uuid.uuid4().hex[:10]
    tag="postgres:17.12-alpine3.24"
    subprocess.run(["docker","load","-i",str(R/"postgres-image.tar")],check=True)
    pwd=secrets.token_urlsafe(32)
    env={**os.environ,"POSTGRES_PASSWORD":pwd,"THESIS_DB_CONTAINER":name,"OLLAMA_MODELS":str(ROOT/"models/ollama")}
    subprocess.run(["docker","run","--rm","--name",name,"-d","-p","127.0.0.1::5432","-e","POSTGRES_PASSWORD","-e","POSTGRES_DB=graphbrain",tag],env=env,check=True)
    try:
        for _ in range(120):
            if subprocess.run(["docker","exec",name,"pg_isready","-U","postgres","-h","127.0.0.1","-d","graphbrain"],capture_output=True).returncode==0:break
            time.sleep(1)
        else:raise RuntimeError("Database readiness timeout")
        import hmac
        key=hmac.new(pwd.encode(),b"graphbrain-study-app",hashlib.sha256).hexdigest()
        subprocess.run(["docker","exec","-i",name,"psql","-v","ON_ERROR_STOP=1","-U","postgres","-d","graphbrain"],input=f"CREATE ROLE graphbrain_app LOGIN PASSWORD '{key}'; GRANT CREATE ON DATABASE graphbrain TO graphbrain_app;".encode(),check=True,stdout=subprocess.DEVNULL)
        with (R/"graphbrain.pgdump").open("rb") as data:
            subprocess.run(["docker","exec","-i",name,"pg_restore","--exit-on-error","--no-owner","--no-privileges","--role=graphbrain_app","-U","postgres","-d","graphbrain"],stdin=data,check=True)
        if fresh:
            out=fresh.resolve()
            if out.exists():raise ValueError("Choose a new output directory")
            launch("3.13",G/"capability_ladder.py",out,cwd=G,env=env)
            launch("3.13",G/"verify_capability_ladder.py",out,cwd=G,env=env)
            launch("3.13",G/"capability_latency.py",out,cwd=G,env=env)
            with (out/"graphbrain-after.pgdump").open("xb") as dump:
                subprocess.run(["docker","exec",name,"pg_dump","-U","postgres","-d","graphbrain","-n","graphbrain","--no-owner","--no-privileges","-Fc"],stdout=dump,check=True)
        else:launch("3.13",action,cwd=G,env=env)
    finally:subprocess.run(["docker","stop",name],check=True)
def diagnostics():
    deps("3.14")
    with tempfile.TemporaryDirectory(prefix="aps-diagnostics-") as temp:
        out=Path(temp)
        launch("3.14",H/"var/candidate_routing_probe.py",out/"routing",cwd=H)
        for p in (H/"var/aps-candidate-routing-probe").iterdir():
            assert sha(p)==sha(out/"routing"/p.name),p.name
        ref=next((H/"var/aps-mujoco-reference").rglob("v15_closed_loop_runtime.py"))
        launch("3.14",H/"experiments/aps_mujoco_sensitivity.py","--runtime",ref,"--output",out/"sobol.json",cwd=H)
        assert json.loads((out/"sobol.json").read_bytes())==json.loads((H/"var/aps-mujoco-reference/v15-aps-geometry-sobol-v1.json").read_bytes())
        print("Candidate routing refit and Sobol response replay matched.",flush=True)
def physics(broad=False):
    deps("3.14")
    def run(name,*args):launch("3.14",H/"experiments"/(name+".py"),*args,cwd=H)
    def pin(name):return (H/"configs"/(name+".sha256")).read_text().strip()
    if broad:
        launch("3.14",H/"tests/test_end_to_end.py","--verify","var/aps-transfer-hmt-reference",cwd=H)
        initial=H/"var/aps-transfer-qualification"
        launch("3.14","aps-transfer","verify","--output",initial,"--freeze-sha256",sha(initial/"freeze.json"),"--receipt-sha256",sha(initial/"held-out/receipt.json"),cwd=H)
        run("aps_triple","verify","--policy-sha256",pin("aps-triple"),"--output","var/aps-triple-verified")
        ref=next((H/"var/aps-mujoco-reference").rglob("v15_closed_loop_runtime.py"))
        run("aps_mujoco_transfer","verify","--policy-sha256",pin("aps-mujoco-transfer"),"--runtime",ref,"--output","var/aps-mujoco-transfer-verified")
    run("aps_triple_structured","verify","--output","var/aps-triple-structured")
    launch("3.14",H/"var/three-view-e2e-extracted/replay.py",cwd=H)
    if broad:
        for script,flag,output in [("aps_three_view","--sha256","aps-three-view"),("aps_mind_qualification","--policy-sha256","aps-mind-qualification"),("aps_mind_repair","--sha256","aps-mind-repair"),("aps_coordinator","--sha256","aps-coordinator-experiment"),("aps_coordinator_guarded","--sha256","aps-coordinator-guarded"),("aps_tool_proposals","--sha256","aps-tool-proposals"),("aps_tool_ordering","--sha256","aps-tool-ordering"),("aps_tool_candidate_evidence","--sha256","aps-tool-candidate-evidence"),("aps_tool_dependency_chain","--sha256","aps-tool-dependency-chain")]:
            run(script,"verify",flag,pin(script.replace("_","-")),"--output","var/"+output)
        run("aps_tool_proposal_order","verify","--main","var/aps-tool-proposals","--output","var/aps-tool-proposals-order")
        run("aps_tool_ordering_crossings","verify","--order","var/aps-tool-ordering","--output","var/aps-tool-ordering-crossings")
    run("aps_coordinator_attention","verify","--sha256",pin("aps-coordinator-attention"),"--output","var/aps-coordinator-attention")
    run("aps_tool_trajectory","verify","--output","var/aps-tool-trajectory-qualified")
    run("aps_tool_terminal_replay","var/aps-tool-trajectory-qualified")
    for cmd in ["verify","verify-drive"]:run("aps_tool_trajectory_compatibility",cmd,"var/aps-tool-trajectory-qualified")
if __name__=="__main__":
    if sys.argv[1:2]==["frozen"] or not sys.argv[1:]:
        from tools.frozen import replay
        parser=argparse.ArgumentParser(description="Verify the restored portable claim evidence")
        parser.add_argument("--review-dir",type=Path,default=ROOT/".review")
        replay(parser.parse_args(sys.argv[2:]).review_dir)
    elif len(sys.argv)>1 and sys.argv[1]=="_child":child()
    else:
        p=argparse.ArgumentParser(description=__doc__)
        p.add_argument("stage",choices=["physics","physics-all","graph","all","diagnostics","live-ladder","prepare","progressing-plant","live-progressing-plant"])
        p.add_argument("--output",type=Path)
        args=p.parse_args()
        if args.stage in ("progressing-plant","live-progressing-plant"):
            from plant_release import launch as launch_plant
            if args.stage=="live-progressing-plant" and not args.output:
                p.error("live-progressing-plant requires --output")
            launch_plant(args.stage=="live-progressing-plant",args.output)
        if args.stage=="prepare":
            for v in ["3.14","3.13"]:print(deps(v))
        if args.stage in ("physics","physics-all","all"):physics(args.stage=="physics-all")
        if args.stage in ("all","graph"):graph()
        if args.stage=="diagnostics":diagnostics()
        if args.stage=="live-ladder":
            if not args.output:p.error("live-ladder requires --output")
            graph(fresh=args.output)

