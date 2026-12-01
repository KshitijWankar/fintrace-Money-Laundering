"""Durable demo records. Each mutation and its audit entry share a transaction."""
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connection():
    path = Path(os.environ.get("FINTRACE_DB", str(ROOT / "runtime" / "fintrace.sqlite3")))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    with connection() as db:
        db.executescript("""
          CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, payload TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS reports(case_id TEXT PRIMARY KEY, payload TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY, case_id TEXT NOT NULL,
            actor TEXT NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL, timestamp TEXT NOT NULL);
          CREATE INDEX IF NOT EXISTS activity_case ON activity(case_id,id);
          CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, role TEXT NOT NULL,
            name TEXT NOT NULL, expires REAL NOT NULL);
        """)
        if not db.execute("SELECT 1 FROM cases LIMIT 1").fetchone():
            seeds = json.loads((ROOT / "assets" / "demo-alerts.json").read_text(encoding="utf-8"))
            anchor = datetime.now(timezone.utc)
            for case in seeds:
                case["created_at"] = (anchor - timedelta(hours=case.pop("age_hours"))).isoformat()
                case["due_at"] = (anchor + timedelta(minutes=case.pop("due_minutes"))).isoformat()
                case["notes"] = []
                db.execute("INSERT INTO cases VALUES (?,?)", (case["id"], json.dumps(case)))
                audit(db, case["id"], "System", "Demo case created", "Synthetic fixture; not a real customer")


def audit(db, case_id, actor, action, detail):
    db.execute("INSERT INTO activity(case_id,actor,action,detail,timestamp) VALUES (?,?,?,?,?)",
               (case_id, actor, action, detail, now()))


def get_case(db, case_id):
    row = db.execute("SELECT payload FROM cases WHERE id=?", (case_id,)).fetchone()
    return json.loads(row[0]) if row else None


def save_case(db, case):
    db.execute("UPDATE cases SET payload=? WHERE id=?", (json.dumps(case), case["id"]))


def get_report(db, case_id):
    row = db.execute("SELECT payload FROM reports WHERE case_id=?", (case_id,)).fetchone()
    return json.loads(row[0]) if row else None


def save_report(db, report):
    db.execute("INSERT INTO reports VALUES (?,?) ON CONFLICT(case_id) DO UPDATE SET payload=excluded.payload",
               (report["case_id"], json.dumps(report)))
