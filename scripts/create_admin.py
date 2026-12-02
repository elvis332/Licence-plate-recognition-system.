"""Interactive first administrator provisioning for an isolated LPR server."""
from pathlib import Path
import getpass
import re
from dotenv import load_dotenv
ROOT=Path(__file__).resolve().parents[1]
load_dotenv(ROOT/".env")
from backend.app import storage, accounts

def provision(username,password):
    username=username.strip().lower()
    if not re.fullmatch(r"[a-zA-Z0-9_.-]{3,64}",username) or username in ("bootstrap","local_pilot"):
        raise ValueError("Invalid or reserved username")
    if not 12<=len(password)<=256:
        raise ValueError("Password must contain 12–256 characters")
    storage.init_db()
    # This CLI is only for initial provisioning; run while all services are stopped.
    if storage.one("SELECT id FROM users LIMIT 1"):
        raise ValueError("Named accounts already exist; use Accounts & audit")
    return accounts.create_user(username,password,"ADMIN","IT_PROVISION")

def main():
    username=input("Administrator username: ")
    password=getpass.getpass("Unique password (12+ characters): ")
    confirm=getpass.getpass("Confirm password: ")
    if password!=confirm:
        raise SystemExit("Passwords do not match")
    try:
        result=provision(username,password)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print("Created named administrator:",result["username"])

if __name__=="__main__":
    main()
