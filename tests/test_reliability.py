from types import SimpleNamespace
import csv
import sqlite3
import cv2
import numpy as np
import pytest
from backend.app.recognition import PlateMatch, Recognizer, RecognitionError
from backend.app.tracking import ObservationTracker
from scripts.evaluate_recognition import evaluate
from scripts.backup_database import backup

def test_two_consecutive_frames_and_no_duplicate_votes():
    t = ObservationTracker()
    match = PlateMatch("ABC1234", .93)
    assert t.observe([match, match], 0) == []
    assert t.observe([], 2) == []
    assert t.observe([match], 4) == []
    assert t.observe([PlateMatch("ABC1234",.89)], 6) == [PlateMatch("ABC1234", .89)]
    t.mark_logged("ABC1234", 6)
    assert t.observe([match], 8) == []
    t.reset()
    assert t.observe([match], 10) == []
    assert t.observe([match], 12) == []

def test_low_confidence_and_long_gap_do_not_confirm():
    t = ObservationTracker()
    assert t.observe([PlateMatch("ABC1234",.79)],0) == []
    assert t.observe([PlateMatch("ABC1234",.95)],1) == []
    assert t.observe([PlateMatch("ABC1234",.95)],20) == []
    assert t.observe([PlateMatch("ABC1234",.95)],22)

def test_tracker_cooldown_expires():
    t = ObservationTracker()
    m = PlateMatch("ABC1234",.9)
    t.observe([m],0)
    assert t.observe([m],1)
    t.mark_logged(m.plate,1)
    assert t.observe([m],2) == []
    assert t.observe([m],65) == []
    assert t.observe([m],66)

def test_split_groups_require_adjacency(monkeypatch):
    def run(x):
        engine = Recognizer()
        monkeypatch.setattr(engine, "_crops", lambda frame, **kwargs:[frame])
        boxes = np.array([[[5,10],[45,10],[45,30],[5,30]],[[x,10],[x+60,10],[x+60,30],[x,30]]])
        monkeypatch.setattr(engine,"_get_engine",lambda:lambda frame:SimpleNamespace(
            txts=["ABC","1234"],scores=[.94,.91],boxes=boxes))
        return engine.recognize(np.zeros((80,250,3),dtype=np.uint8))
    assert run(53) == [PlateMatch("ABC1234",.91)]
    assert run(150) == []

def test_initialization_failure_is_visible(monkeypatch):
    r = Recognizer()
    def fail():
        raise RuntimeError("model unavailable")
    monkeypatch.setattr(r,"_get_engine",fail)
    with pytest.raises(RecognitionError,match="INITIALIZATION"):
        r.recognize(np.zeros((50,100,3),dtype=np.uint8))
    assert r.last_status == "ERROR"

def test_benchmark_counts_positive_negative_and_errors(tmp_path):
    for name,pixel in [("positive.png",10),("negative.png",20)]:
        cv2.imwrite(str(tmp_path/name),np.full((30,80,3),pixel,dtype=np.uint8))
    manifest = tmp_path/"manifest.csv"
    with manifest.open("w",newline="") as handle:
        writer=csv.writer(handle)
        writer.writerow(["image","expected_plate","condition"])
        writer.writerows([["positive.png","ABC-1234","day"],["negative.png","","night"],
                          ["missing.png","XYZ9876","night"]])
    class Fake:
        def recognize(self,frame):
            if int(frame[0,0,0])==10:
                return [PlateMatch("ABC1234",.9),PlateMatch("ZZZ9999",.9)]
            return []
    result=evaluate(manifest,Fake())
    assert result["overall"]["cases"]==3
    assert result["overall"]["p95_latency_ms"] >= 0
    assert result["conditions"]["night"]["p95_latency_ms"] >= 0
    assert result["overall"]["precision"]==.5
    assert result["overall"]["recall"]==.5
    assert result["overall"]["errors"]==1
    assert result["overall"]["exact_case_rate"]==pytest.approx(1/3)
    assert result["conditions"]["night"]["errors"]==1
    assert "ABC1234" not in str(result)

def test_sqlite_backup_contains_committed_wal_records_and_never_overwrites(tmp_path):
    source=tmp_path/"source.sqlite3"
    conn=sqlite3.connect(source)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE records(id INTEGER PRIMARY KEY, plate TEXT)")
    conn.execute("INSERT INTO records VALUES(1,'ABC1234')")
    conn.commit()
    dest=tmp_path/"backups"/"copy.sqlite3"
    try:
        assert backup(source,dest)==dest
        with sqlite3.connect(dest) as check:
            assert check.execute("SELECT plate FROM records").fetchone()[0]=="ABC1234"
        with pytest.raises(FileExistsError):
            backup(source,dest)
    finally:
        conn.close()
