"""Persistent simulation journal. Never dispatches physical I/O.

Each simulated request is committed before feedback is accepted. Startup
invalidates unfinished simulations; no request is ever replayed.
"""
import uuid
from datetime import datetime,timezone,timedelta
from .safety import Evidence,assess
from . import storage,accounts

TERMINAL={"BLOCKED","COMPLETED","FAILED","EXPIRED","RECOVERY_CANCELLED"}
def now():return datetime.now(timezone.utc)
def stamp(at):return at.isoformat(timespec="milliseconds")

def init(conn):
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS gate_simulations(
      id TEXT PRIMARY KEY,lane TEXT NOT NULL CHECK(lane IN ('FRONT','B1_CAR','B1_MOTO')),
      state TEXT NOT NULL,created_at TEXT NOT NULL,deadline TEXT NOT NULL,
      actor TEXT NOT NULL,reason TEXT NOT NULL DEFAULT '');
    CREATE TABLE IF NOT EXISTS gate_simulation_transitions(
      id INTEGER PRIMARY KEY AUTOINCREMENT,transaction_id TEXT NOT NULL REFERENCES gate_simulations(id),
      state TEXT NOT NULL,actor TEXT NOT NULL,occurred_at TEXT NOT NULL,reason TEXT NOT NULL DEFAULT '');
    CREATE UNIQUE INDEX IF NOT EXISTS one_simulation_per_lane ON gate_simulations(lane)
      WHERE state IN ('REQUEST_RECORDED','OPEN_CONFIRMED');
    """)

def _transition(conn,ident,state,actor,reason,at):
    conn.execute("UPDATE gate_simulations SET state=?,reason=? WHERE id=?",(state,reason,ident))
    conn.execute("INSERT INTO gate_simulation_transitions(transaction_id,state,actor,occurred_at,reason) VALUES(?,?,?,?,?)",
                 (ident,state,actor,stamp(at),reason))
    accounts.audit(actor,"SIM_GATE_"+state,ident,200,conn)

def expire(conn,at):
    for row in conn.execute("SELECT id FROM gate_simulations WHERE state IN ('REQUEST_RECORDED','OPEN_CONFIRMED') AND deadline<=?",(stamp(at),)).fetchall():
        _transition(conn,row["id"],"EXPIRED","SYSTEM","SIMULATED_FEEDBACK_TIMEOUT",at)

def recover():
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        at=now()
        rows=conn.execute("SELECT id FROM gate_simulations WHERE state IN ('REQUEST_RECORDED','OPEN_CONFIRMED')").fetchall()
        for row in rows:
            _transition(conn,row["id"],"RECOVERY_CANCELLED","SYSTEM","PROCESS_RESTART_NO_REPLAY",at)
        return len(rows)

def create(lane,evidence:Evidence,actor,at=None):
    if lane not in ("FRONT","B1_CAR","B1_MOTO"):raise ValueError("Invalid lane")
    at=at or now()
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        expire(conn,at)
        result=assess(evidence)
        if conn.execute("SELECT id FROM gate_simulations WHERE lane=? AND state IN ('REQUEST_RECORDED','OPEN_CONFIRMED')",(lane,)).fetchone():
            result["blocked_reasons"].append("LANE_REQUEST_PENDING")
            result["simulated_request_permitted"]=False
        ident=str(uuid.uuid4())
        state="REQUEST_RECORDED" if result["simulated_request_permitted"] else "BLOCKED"
        reason=",".join(result["blocked_reasons"])
        conn.execute("INSERT INTO gate_simulations(id,lane,state,created_at,deadline,actor,reason) VALUES(?,?,?,?,?,?,?)",
                     (ident,lane,state,stamp(at),stamp(at+timedelta(seconds=15)),actor,reason))
        _transition(conn,ident,state,actor,reason,at)
    return {**result,"id":ident,"state":state}

def feedback(ident,signal,actor,at=None):
    at=at or now()
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        expire(conn,at)
        row=conn.execute("SELECT state FROM gate_simulations WHERE id=?",(ident,)).fetchone()
        if not row:raise LookupError("Simulation not found")
        state=row["state"]
        allowed={("REQUEST_RECORDED","OPENED"):"OPEN_CONFIRMED",("REQUEST_RECORDED","FAILED"):"FAILED",
                 ("OPEN_CONFIRMED","PASSAGE"):"COMPLETED",("OPEN_CONFIRMED","FAILED"):"FAILED"}
        nxt=allowed.get((state,signal))
        if nxt:
            _transition(conn,ident,nxt,actor,"SIMULATED_"+signal,at)
        # Return current state after invalid or late feedback, never reopen.
        return {"id":ident,"state":nxt or state,"accepted":bool(nxt),"simulation_only":True,"command_sent":False}

def journal():
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        expire(conn,now())
        return [dict(x) for x in conn.execute("SELECT * FROM gate_simulations ORDER BY created_at DESC LIMIT 50")]
