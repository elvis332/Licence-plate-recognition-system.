"""Named local accounts; no dependency on EMS identity or database."""
import hashlib
import hmac
import secrets
import sqlite3
from . import storage

ROLES = ("ADMIN", "OPERATOR", "VIEWER")
def password_hash(password):
    salt = secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    return salt + ":" + digest.hex()

def verify(password, encoded):
    try:
        salt, digest = encoded.split(":", 1)
        actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
        return hmac.compare_digest(actual.hex(), digest)
    except (ValueError, TypeError):
        return False

def list_users():
    return [storage.normalize_record(r) for r in storage.rows(
        "SELECT id,username,role,active,created_at FROM users ORDER BY username")]

def audit(actor, action, target, status, conn=None):
    sql = "INSERT INTO audit_log(actor,action,target,status,occurred_at) VALUES(?,?,?,?,?)"
    values = (actor, action, target, status, storage.utcnow())
    if conn is not None:
        conn.execute(sql, values)
    else:
        storage.execute(sql, values)

def create_user(username, password, role, actor):
    hashed = password_hash(password)
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        # First account must be an administrator, including local setup.
        if not conn.execute("SELECT 1 FROM users LIMIT 1").fetchone() and role != "ADMIN":
            raise ValueError("Create an administrator account first")
        ident = conn.execute("INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,?,?)",
                             (username,hashed,role,storage.utcnow())).lastrowid
        audit(actor,"USER_CREATE",str(ident),201,conn)
    return next(u for u in list_users() if u["id"] == ident)

def update_user(ident, role, active, password, actor):
    hashed = password_hash(password) if password else None
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        old = conn.execute("SELECT * FROM users WHERE id=?", (ident,)).fetchone()
        if old is None:
            raise LookupError("User not found")
        if old["role"] == "ADMIN" and old["active"] and (not active or role != "ADMIN"):
            n = conn.execute("SELECT COUNT(*) FROM users WHERE role='ADMIN' AND active=1").fetchone()[0]
            if n <= 1:
                raise ValueError("Cannot disable or demote the last active administrator")
        conn.execute("UPDATE users SET role=?,active=?,password_hash=?,version=version+1 WHERE id=?",
                     (role,int(active),hashed or old["password_hash"],ident))
        audit(actor,"USER_UPDATE",str(ident),200,conn)
    return next(u for u in list_users() if u["id"] == ident)
