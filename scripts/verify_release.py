"""Validate manifest hashes and reject duplicate or unsafe archive paths."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path,PurePosixPath

def verify(path):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(names)!=len(set(names)):
            raise ValueError("Duplicate archive paths")
        if any(PurePosixPath(n).is_absolute() or ".." in PurePosixPath(n).parts or "\\" in n or ":" in n for n in names):
            raise ValueError("Unsafe archive path")
        m=json.loads(z.read("MANIFEST.json"))
        if set(names)!=(set(m["files"])|{"MANIFEST.json"}) or m.get("gate_control") is not False:
            raise ValueError("Manifest mismatch")
        for n,sha in m["files"].items():
            if hashlib.sha256(z.read(n)).hexdigest()!=sha:
                raise ValueError("Checksum mismatch: "+n)
    return m

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    args=p.parse_args()
    result=verify(args.archive)
    print("Manifest verified:",result["version"],result["commit"],result["kind"])

if __name__=="__main__":
    main()
