"""Build a reviewed-source LPR ZIP, never bundle runtime data by default."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
import zipfile
from pathlib import Path, PurePosixPath

ROOT=Path(__file__).resolve().parents[1]
TOP={"AGENTS.md","README.md","LICENSE","requirements.txt","requirements-ocr.txt","requirements-sqlserver.txt","pytest.ini",".env.example",".gitignore","VERSION"}
PREFIXES=("backend/","frontend/src/","scripts/","docs/","tests/",".github/workflows/","sql/")
FRONTEND={"frontend/index.html","frontend/package.json","frontend/package-lock.json","frontend/vite.config.js","frontend/public/.gitkeep"}
OFFLINE={"_offline/install.ps1","_offline/README.txt"}
SUFFIXES={".py",".jsx",".js",".mjs",".css",".json",".md",".txt",".ps1",".yml",".yaml",".toml",".ini",".sql"}

def allowed_source(name):
    p=PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or any(x in (".env","__pycache__","node_modules","data","logs","services") for x in p.parts):
        return False
    if name in TOP or name in FRONTEND or name in OFFLINE:
        return True
    return name.startswith(PREFIXES) and p.suffix.lower() in SUFFIXES

def digest(data):
    return hashlib.sha256(data).hexdigest()

def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args])

def build(root:Path, output:Path, offline=False):
    root=root.resolve()
    # Source comes from the exact committed Git tree, not mutable working files.
    commit=git(root,"rev-parse","HEAD").decode().strip()
    if git(root,"status","--porcelain","--untracked-files=no").strip():
        raise ValueError("Commit or revert tracked changes before packaging")
    version=(root/"VERSION").read_text().strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+",version):
        raise ValueError("Invalid release version")
    entries={}
    names=git(root,"ls-tree","-r","--name-only","-z",commit).decode().split("\0")
    for name in sorted(n for n in names if allowed_source(n)):
        entries[name]=git(root,"show",commit+":"+name)
    dist=root/"frontend/dist"
    if not (dist/"index.html").is_file():
        raise ValueError("Build frontend before packaging")
    # Limit generated frontend contents to Vite output and the approved logo.
    for p in sorted(dist.rglob("*")):
        if not p.is_file() or p.is_symlink():
            continue
        name=p.relative_to(root).as_posix()
        if name in ("frontend/dist/index.html","frontend/dist/sander-logo.png") or (
                name.startswith("frontend/dist/assets/") and p.suffix in (".js",".css",".png",".svg",".woff2")):
            entries[name]=p.read_bytes()
    if offline:
        if "frontend/dist/sander-logo.png" not in entries:
            raise ValueError("Import the approved Sander logo and rebuild first")
        lock=root/"_offline/requirements-verified.txt"
        wheels=list((root/"_offline/wheels").glob("*.whl"))
        if not lock.is_file() or not wheels:
            raise ValueError("Prepare Windows offline wheels and resolved requirements first")
        entries["_offline/requirements-verified.txt"]=lock.read_bytes()
        for p in sorted(wheels):
            if p.is_symlink():
                raise ValueError("Symlink wheel is not allowed")
            entries[p.relative_to(root).as_posix()]=p.read_bytes()
    manifest={"version":version,"commit":commit,"kind":"windows-offline-candidate" if offline else "source-ui-review",
              "gate_control":False,"files":{name:digest(data) for name,data in sorted(entries.items())}}
    entries["MANIFEST.json"]=(json.dumps(manifest,indent=2)+"\n").encode()
    output.mkdir(parents=True,exist_ok=True)
    dest=output/f"sander-lpr-{version}-{commit[:8]}-{manifest['kind']}.zip"
    with zipfile.ZipFile(dest,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name,data in sorted(entries.items()):
            info=zipfile.ZipInfo(name,date_time=(2020,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(info,data)
    with dest.with_suffix(".zip.sha256").open("x",encoding="ascii") as check:
        check.write(digest(dest.read_bytes())+"  "+dest.name+"\n")
    return dest

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT/"release")
    parser.add_argument("--offline",action="store_true")
    args=parser.parse_args()
    print(build(ROOT,args.output,args.offline))

if __name__=="__main__":
    main()
