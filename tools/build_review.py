"""Project the portable review inputs from a restored workstation edition."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import zipfile


def csv_bytes(rows):
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerows(rows)
    return stream.getvalue().encode()


def build(root, destination):
    manifest = json.loads((root / "MANIFEST.json").read_bytes())
    originals = {item["path"]: item["sha256"] for item in manifest["files"]}
    parents = {}

    def source(name):
        path = root / name
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        if digest != originals[name]:
            raise ValueError(f"Source differs from frozen manifest: {name}")
        parents[name] = digest
        return path

    graph = "var/graphbrain-study"
    journal = source(f"{graph}/five-year-capability/events.sqlite")
    tasks = [["year", "task", "required_mask", "observed_terminal", "observed_stage"]]
    with sqlite3.connect(journal.resolve().as_uri()+"?mode=ro&immutable=1", uri=True) as db:
        for year in range(2027, 2032):
            cases = json.loads(source(f"{graph}/five-year-level5-run/{year}/workload.json").read_bytes())["cases"]
            outcomes = {task:(end, stage) for task,end,stage in db.execute(
                "SELECT task,status,stage FROM outcomes WHERE year=? AND arm='contract' "
                "AND scenario='normal' AND route='ladder'", (year,))}
            if len(cases) != len(outcomes):
                raise ValueError(f"Different task populations for {year}")
            for case in cases:
                mask = "".join("1" if step["expected"] else "0" for step in case["path"])
                tasks.append([year, case["id"], mask, *outcomes.pop(case["id"])])

    promotion = source("workstation/Three-Tier-Workstation/promotion-evidence.zip")
    ticks = [["fixture", "tick", "release_s", "finish_s"]]
    with zipfile.ZipFile(promotion) as z:
        schedule = json.loads(z.read("default1/freeze.json"))["schedule"]
        for r, fixture, arm in schedule:
            rows = json.loads(z.read(f"default1/r{r}-{fixture}-{arm}.json"))["native"]
            ticks.extend([fixture, row[0], row[1], row[-1]] for row in rows)

    scores = json.loads(source(f"{graph}/five-year-capability/scores.json").read_bytes())
    costs = {arm:{"active_s":v["active_s"], "attempts":v["attempts"]} for arm,v in (
        ("ladder", scores["ladder"]["contract"]["normal"]),
        ("standalone_8b", scores["independent"]["contract"]["qwen3:8b"]))}
    payloads = {"task-outcomes.csv":csv_bytes(tasks), "releases.csv":csv_bytes(ticks),
                "active-time.json":json.dumps(costs,sort_keys=True).encode(),
                "sources.json":json.dumps(parents,sort_keys=True,indent=2).encode()}
    records = []
    with zipfile.ZipFile(destination, "w") as archive:
        def write(name, data):
            info = zipfile.ZipInfo(name, date_time=(2026,12,5,0,0,0))
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        for name,data in sorted(payloads.items()):
            digest = hashlib.sha256(data).hexdigest()
            member = digest+"--"+name
            records.append(dict(path=name,member=member,sha256=digest,bytes=len(data)))
            write(member, data)
        write("MANIFEST.json", json.dumps(dict(format=1,algorithm="sha256",files=records)).encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("restored_edition", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.restored_edition, args.output)
