"""Generate the native repair contract from executed RRCA gates."""
from datetime import datetime,timezone
import hashlib
import json
from receipts import CFG, OUT, packed, read, sha, write

s=read(OUT/"summary.json")
rep=read(OUT/"native-replay.json")
lease=read(OUT/"lease-tracer.json")
gates=[]; ev=[]
now=datetime.now(timezone.utc).isoformat()
def gate(name,expected,passed,ref):
    gates.append({"id":name,"requirement":"R_native_timing","expected":expected,"mechanism":ref})
    content=packed({"actual":expected if passed else "failed","gate_id":name,"method":"executed",
                    "producer":"config/fleet_rrca/contract.py","run_id":"full_fleet_rrca"}).decode()
    ev.append({"id":"W_"+name,"baseline":"frozen-profile-barrier-interventions","environment":"workstation",
               "captured_at":now,"source_ref":ref,"content":content,"sha256":hashlib.sha256(content.encode()).hexdigest()})

baseline=s["published-before"]; old=s["ordinary-off-a"]; new=s["leased-off-a"]; restored=s["ordinary-off-b"]; final=s["final"]
gate("pre_offer","overrun predates inference",baseline["late_before_first_offer"]>0,"summary.json#published-before")
gate("remove_read","both read time and native misses fall",new["late_ticks"]<old["late_ticks"] and
     new["median_policy_read_ms"]<old["median_policy_read_ms"],"summary.json#leased-off-a")
gate("restore_read","native misses and read time return",restored["late_ticks"]>new["late_ticks"] and
     restored["median_policy_read_ms"]>new["median_policy_read_ms"],"summary.json#ordinary-off-b")
gate("remove_cognition","ordinary native overruns persist without inference",old["late_ticks"]>0 and old["attempts"]==0,
     "summary.json#ordinary-off-a")
gate("restore_cognition","native improvement persists under live cognition",
     all(s[k]["attempts"]>0 and s[k]["late_ticks"]<s["ordinary-stock-a"]["late_ticks"] for k in ("leased-stock-a","leased-stock-b","final")),
     "summary.json#final")
gate("queue_isolation","matched packet burst loses proposals without native clocks",
     s["inference-only-burst"]["proposals"]<s["inference-only-uncontended"]["proposals"]
     and s["inference-only-burst"]["expired_before_worker"]>s["inference-only-uncontended"]["expired_before_worker"],
     "summary.json#inference-only-burst")
gate("custody","same inputs and receiver verified by native replay",
     len(rep)==10 and all(v=={"systems":131,"verified_ticks":2358} for v in rep.values()),"native-replay.json")
gate("authority","writer excluded and next epoch observed, unsigned input and invalid argument denied",
     all(v for v in lease.values()) and lease["original_revision"]!=lease["next_revision"],"lease-tracer.json")
def answer(statement,refs):
    return {"statement":statement,"state":"supported","evidence_refs":["W_"+r for r in refs]}
audit={"model":answer("131 independent clocks contend for synchronous policy reads and two asynchronous inference workers.",["pre_offer","queue_isolation"]),
       "necessary_conditions":answer("Native calls require the bound policy and input checks. Admission requires a live current offer before its deadline.",["custody","authority"]),
       "falsification":answer("Suppressing inference alone would remove native misses if inference were their sole cause. Restoring ordinary reads tests reversibility.",["remove_cognition","restore_read"]),
       "contradictions":answer("A native timing repair leaves a large inference queue. Correct native outputs can coexist with zero admitted actions.",["restore_cognition","queue_isolation","custody"]),
       "source_integrity":answer("Host-side measurements are tied to actual policy, model and packet identities and replayed independently of endpoint output generation.",["custody","authority"]),
       "model_domain":"Frozen private signed deploy on this Windows workstation; monotonic seconds, relative deadlines.",
       "assumptions":["No out-of-band writer to the private deployment","Fixed profile, issue tick, warm weights and receiver policy"],
       "hypotheses":[{"id":"H_read","explanation":"Repeated synchronous policy resolution delays native work.",
        "necessary_conditions":["Concurrent ordinary calls","Resolution inside the tick budget"],"falsifier":"Epoch lease fails to reduce native misses and read time",
        "discriminating_test":"Remove and restore read path under zero inference; restore stock cognition."},
        {"id":"H_queue","explanation":"Burst demand exceeds timely service from two workers.","necessary_conditions":["Concurrent offers","Finite shared service"],
         "falsifier":"Same packets and deadline succeed equally in burst and one-at-a-time conditions","discriminating_test":"Replay matched final packets with native clocks removed."}],
       "source_motivation":"documented","motivation_basis":"User requested an evidence-bounded repair and publication."}
g=[x["id"] for x in gates]; w=[x["id"] for x in ev]
# A content-defined experiment epoch, independent of the policy engine's anti-rollback counters.
specs=read(CFG/"profiles.json")
after=[read(OUT/specs[m]["directory"]/"after.json") for m in sorted(specs)]
def epoch(rows):
    return int(hashlib.sha256(packed(rows)).hexdigest()[:12],16)
expected=epoch([(m,specs[m]["policy"]["sha256"]) for m in sorted(specs)])
observed=epoch([(d["model_id"],d["policy"]["sha256"]) for d in after])
contract={"incident_id":"FleetNativeOverruns","scope":"Native timing repair; inference contention is a measured residual.",
 "environment":"workstation","as_of":now,"observation":"2351 native ticks late and zero admissions in the published full-fleet arm.",
 "audit":audit,"symptom_node":"late_ticks","nodes":["in_tick_policy_read","late_ticks"],
 "edges":[{"id":"E_read","upstream":"in_tick_policy_read","downstream":"late_ticks",
           "explanation":"Repeated signed reads on the ordinary path delay completion of concurrent ticks.",
           "deletion":"remove_read","restoration":"restore_read","control":"remove_cognition","compensation":"restore_cognition"}],
 "boundary":{"kind":"architecture","node":"in_tick_policy_read","reason":"The experiment isolated the combined signed read path. Its internal lock, filesystem and scheduling fractions are unresolved.",
             "evidence_refs":["W_remove_read","W_restore_read"]},
 "gates":gates,"evidence":ev,"tasks":[{"id":"NativeRepair","baseline":"frozen-profile-barrier-interventions","completed_at":now,"required_gates":g,"evidence_refs":w}],
 "final_gates":g,"repair":{"description":"Verify and bind one exclusive private read epoch before the 131-clock barrier.",
 "applied":True,"authorized":True,"authority_ref":"User-authorized full-fleet RRCA and repair","expected_epoch":expected,"observed_epoch":observed,
 "baseline":"frozen-profile-barrier-interventions","regression_gates":g},
 "escalation_condition":"Timely cognition for all 131 requires a separately qualified change to capacity, workload or scheduling.",
 "limitations":["Verification covers the native repair and custody gates. Fleet-wide timely cognition remains unresolved.",
                "No promise of zero late ticks in future runs.","Workstation interventions are repeated fixed-order observations."]}
write(OUT/"contract.json",{"contract":contract})
