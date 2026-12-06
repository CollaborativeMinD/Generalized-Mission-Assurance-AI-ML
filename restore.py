"""Restore and SHA-256 check every logical file in the flat thesis archive."""
import argparse, hashlib, json, os, shutil, sys, tempfile, zipfile
from pathlib import Path, PurePosixPath
def restore(archive, target):
    target=target.resolve()
    target.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        names=z.namelist()
        if len(set(names))!=len(names) or any("/" in n or chr(92) in n for n in names):raise ValueError("invalid flat archive")
        raw=z.read("MANIFEST.json")
        manifest=json.loads(raw)
        if manifest["format"]!=1 or manifest["algorithm"]!="sha256":raise ValueError("unknown archive format")
        files=manifest["files"]
        if set(names)!={"MANIFEST.json",*(f["member"] for f in files)}:raise ValueError("inventory differs")
        if len({f["path"].casefold() for f in files})!=len(files):raise ValueError("duplicate path")
        for i,f in enumerate(files):
            name=f["path"]
            sub=PurePosixPath(name)
            if sub.is_absolute() or ".." in sub.parts or ":" in name or chr(92) in name:raise ValueError(name)
            dest=(target / sub).resolve()
            if not dest.is_relative_to(target):raise ValueError(name)
            if dest.exists():
                with dest.open("rb") as stream: h=hashlib.file_digest(stream,"sha256").hexdigest()
                if h!=f["sha256"]:raise ValueError("Conflicting existing file "+name)
            else:
                dest.parent.mkdir(parents=True,exist_ok=True)
                h=hashlib.sha256()
                fd,temp=tempfile.mkstemp(dir=dest.parent)
                try:
                    with os.fdopen(fd,"wb") as output,z.open(f["member"]) as stream:
                        while buf:=stream.read(4*1024*1024):
                            h.update(buf)
                            output.write(buf)
                    if h.hexdigest()!=f["sha256"] or os.stat(temp).st_size!=f["bytes"]:raise ValueError("Integrity failure "+name)
                    os.replace(temp,dest)
                finally:Path(temp).unlink(missing_ok=True)
            if (i+1)%5000==0:print("Verified and restored",i+1,flush=True)
        manifest_file=target/"MANIFEST.json"
        if manifest_file.exists() and manifest_file.read_bytes()!=raw:raise ValueError("conflicting release manifest")
        manifest_file.write_bytes(raw)
        print("Verified",len(files),"logical files from",len(names),"flat ZIP members",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    root=Path(__file__).resolve().parent
    p.add_argument("archive",type=Path,nargs="?",default=root/"review/claim-receipts.zip")
    p.add_argument("destination",type=Path,nargs="?",default=root/".review")
    a=p.parse_args()
    for line in (root/"SHA256SUMS.txt").read_text().splitlines():
        expected,name=line.split("  ",1)
        if (root/name).resolve()==a.archive.resolve():
            with a.archive.open("rb") as data:
                if hashlib.file_digest(data,"sha256").hexdigest()!=expected:
                    raise ValueError("Archive checksum differs")
            break
    restore(a.archive,a.destination)

