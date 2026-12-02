"""Copy exact Sander logo from the approved EMS source ZIP; no extraction of other files."""
from pathlib import Path
import argparse
import zipfile

ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser()
    p.add_argument("ems_zip",type=Path)
    args=p.parse_args()
    with zipfile.ZipFile(args.ems_zip) as archive:
        names=[n for n in archive.namelist() if n.replace("\\","/").endswith("/frontend/public/sander-logo.png")]
        if len(names)!=1:
            raise SystemExit("Expected exactly one EMS frontend/public/sander-logo.png")
        info=archive.getinfo(names[0])
        if info.file_size>2_000_000:
            raise SystemExit("Logo exceeds size limit")
        data=archive.read(info)
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise SystemExit("Invalid PNG")
    dest=ROOT/"frontend/public/sander-logo.png"
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(data)
    print("Copied approved logo. Rebuild frontend before deployment.")

if __name__=="__main__":
    main()
