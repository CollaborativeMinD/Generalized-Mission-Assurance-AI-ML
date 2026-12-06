"""Re-score the portable, hash-pinned projection of the thesis records."""
import csv
import json
import statistics
from collections import Counter
from pathlib import Path


def replay(root):
    timings = []
    previous = {}
    with (root / "releases.csv").open(newline="", encoding="utf8") as f:
        for row in csv.DictReader(f):
            fixture, tick = row["fixture"], int(row["tick"])
            release, finish = float(row["release_s"]), float(row["finish_s"])
            old = previous.get(fixture)
            if (old is None and tick != 0) or (old and (
                    tick != old[0]+1 or abs(release-old[1]-.025) > 1e-6)):
                raise ValueError(f"Skipped or duplicate release: {fixture} {tick}")
            previous[fixture] = tick, release
            timings.append(1000*(finish-release))
    if (len(previous),len(timings)) != (7,1071) or not all(0 <= t < 25 for t in timings):
        raise ValueError("25 ms release evidence differs")
    median = statistics.median(timings)
    if round(median,2) != 10.30:
        raise ValueError("Response median differs")
    tasks = set()
    counts = Counter()
    with (root / "task-outcomes.csv").open(newline="", encoding="utf8") as f:
        for row in csv.DictReader(f):
            key = int(row["year"]), int(row["task"])
            mask = row["required_mask"]
            if key in tasks or not mask or len(mask)>5 or set(mask)-{"0","1"}:
                raise ValueError(f"Invalid workload row {key}")
            tasks.add(key)
            stop = mask.find("0")
            expected = ("defer", stop) if stop >= 0 else ("document",4)
            if (stop < 0 and len(mask) != 5) or (row["observed_terminal"],int(row["observed_stage"])) != expected:
                raise ValueError(f"Wrong terminal disposition or stage for {key}")
            counts[expected[0]] += 1
    if counts != {"document":4195,"defer":2325}:
        raise ValueError("GraphBrain terminal populations differ")
    cost = json.loads((root / "active-time.json").read_bytes())
    reduction = 100*(1-cost["ladder"]["active_s"]/cost["standalone_8b"]["active_s"])
    if round(reduction,1) != 36.6:
        raise ValueError("Active-time comparison differs")
    print(f"{len(timings)} releases under 25 ms; median {median:.2f} ms")
    print(f"{len(tasks)} exact outcomes: {counts['document']} documents and {counts['defer']} deferrals")
    print(f"{reduction:.1f}% lower summed client active time")
