"""Private, bounded OCR-text evidence files. Never mount the directory publicly."""
from pathlib import Path
import os
import re
import uuid

NAME = re.compile(r"[a-f0-9]{32}\.jpg")
MAX_BYTES = 512 * 1024

def enabled():
    return os.getenv("LPR_STORE_CROPS","false").lower() in ("1","true","yes")

def retention_days():
    days=int(os.getenv("LPR_CROP_RETENTION_DAYS","180"))
    if not 1<=days<=36500:
        raise ValueError("Invalid crop retention days")
    return days

def root(db_path):
    return Path(os.getenv("LPR_CROP_DIR", str(Path(db_path).parent/"plate-crops"))).absolute()

def path_for(db_path,name):
    if not isinstance(name,str) or not NAME.fullmatch(name):
        raise ValueError("Invalid evidence reference")
    folder=root(db_path)
    if folder.is_symlink():
        raise ValueError("Evidence directory must not be a symlink")
    path=folder/name
    if path.is_symlink():
        raise ValueError("Evidence file must not be a symlink")
    return path

def save(db_path,jpg):
    if not isinstance(jpg,bytes) or not 4<=len(jpg)<=MAX_BYTES or not jpg.startswith(b"\xff\xd8") or not jpg.endswith(b"\xff\xd9"):
        raise ValueError("Invalid evidence JPEG")
    folder=root(db_path)
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    name=uuid.uuid4().hex+".jpg"
    path=path_for(db_path,name)
    try:
        with path.open("xb") as file:
            file.write(jpg)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return name

def remove(db_path,name):
    path_for(db_path,name).unlink(missing_ok=True)
