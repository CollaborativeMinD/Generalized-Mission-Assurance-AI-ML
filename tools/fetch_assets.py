"""Download named v1.0.0 research assets to their manifest paths."""
import argparse
import hashlib
from pathlib import Path
import shutil
import tempfile
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://github.com/CollaborativeMinD/Generalized-Mission-Assurance-AI-ML/releases/download/v1.0.0/"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    entries = {}
    for line in (ROOT / "SHA256SUMS.txt").read_text().splitlines():
        digest, path = line.split("  ", 1)
        if path.startswith("assets/"):
            entries[Path(path).name] = (digest, ROOT / path)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", nargs="+", choices=sorted(entries))
    for name in parser.parse_args().assets:
        digest, path = entries[name]
        path.parent.mkdir(exist_ok=True)
        if path.is_file() and sha(path) == digest:
            print("Verified", name)
            continue
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            tmp = Path(stream.name)
        try:
            with urlopen(Request(BASE + name, headers={"User-Agent":"GMA-replay/1"}),timeout=180) as src, tmp.open("wb") as dest:
                shutil.copyfileobj(src, dest, length=1024*1024)
            if sha(tmp) != digest:
                raise ValueError(f"Release asset hash differs for {name}")
            tmp.replace(path)
            print("Verified", name)
        finally:
            tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
