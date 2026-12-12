"""Check the public GraphBrain incident projections using only the standard library."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def table(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def check():
    receipt = json.loads((ROOT / "receipt.json").read_bytes())
    for name, digest in receipt["projection_sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
    for name in ("protocol.json", "latency-protocol.json"):
        assert len({source[name] for source in receipt["sources"].values()}) == 1

    affected = table("affected.tsv")
    assert len(affected) == len({(r["year"], r["task"]) for r in affected}) == 370
    assert all(r["failed_end"] == "quarantine_deadline_hold" for r in affected)
    assert all((r["original_end"], r["original_stage"]) == (r["repaired_end"], r["repaired_stage"]) for r in affected)
    assert Counter(r["repaired_end"] for r in affected) == {"document": 176, "defer": 194}
    assert all(1 <= int(r["native_requests"]) == int(r["metered_replies"]) <= 3 for r in affected)
    assert sum(int(r["native_requests"]) for r in affected) == 451
    assert sum(r["direct_outcome"] == "exhausted" for r in affected) == 39
    assert sum(r["direct_outcome"] == "correct_retrieve" and float(r["leg_s"]) > 10 for r in affected) == 18

    timing = table("timing.tsv")
    for arm, counts in (("contract", [25, 0, 25]), ("raw", [8, 0, 7])):
        sample = [r for r in timing if r["arm"] == arm]
        assert len(sample) == len({(r["year"], r["task"]) for r in sample}) == 25
        assert [sum(r[k] in ("document", "defer") for r in sample)
                for k in ("original_end", "failed_end", "repaired_end")] == counts
    differences = [(r["year"], r["task"], r["arm"], r["original_end"], r["repaired_end"])
                   for r in timing if r["original_end"] != r["repaired_end"]]
    assert differences == [("2031", "307", "raw", "defer", "quarantine_deadline_hold")]

    transitions = receipt["mixed_queue"]["pairs"]
    assert sum(n for _, _, _, _, n in transitions) == 892
    for arm, failed in (("contract", 53), ("raw", 483)):
        ordinary = [(before, after, n) for a, scenario, before, after, n in transitions
                    if a == arm and scenario == "normal"]
        assert sum(n for before, _, n in ordinary if before == "deadline_hold") == failed
        assert all(after != "deadline_hold" for _, after, _ in ordinary)
    phases = receipt["driver_package"]["phase_checks"]
    assert set(phases) == {"direct", "sequential", "cohort", "mixed"}
    for phase in phases.values():
        assert phase["start_modules"] == phase["end_modules"] == 37
        assert not (phase["new"] or phase["changed"] or phase["missing"])
    structured = receipt["rrca"]["structured"]
    assert structured["verified_repair"] and len(structured["gates"]) == 17
    assert all(g["status"] == "PASS" for g in structured["gates"])
    both = receipt["rrca"]["both_arms"]
    assert not both["verified_repair"]
    assert [g["gate_id"] for g in both["gates"] if g["status"] != "PASS"] == ["raw_terminal_parity"]
    print("370 paired incident outcomes, 451 native replies, 50 timing tasks and 892 queue entries verified.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization to enable the checks.")
    check()
