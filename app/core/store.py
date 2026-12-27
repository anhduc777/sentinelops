# SQLite persistence: missions, traces, incidents, memory notes
import sqlite3
import time
from contextlib import contextmanager

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS missions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  target_url TEXT NOT NULL,
  check_prompt TEXT,
  status TEXT DEFAULT 'active',   -- active | paused | done
  created_at REAL,
  last_run_at REAL
);
CREATE TABLE IF NOT EXISTS traces (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  mission_id INTEGER NOT NULL,
  agent TEXT NOT NULL,            -- scout | analyst | healer | reporter | orchestrator
  action TEXT NOT NULL,
  payload TEXT,                   -- json
  ok INTEGER DEFAULT 1,
  latency_ms INTEGER,
  created_at REAL
);
CREATE TABLE IF NOT EXISTS incidents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  mission_id INTEGER NOT NULL,
  severity TEXT,                  -- info | warn | critical
  summary TEXT,
  remediation TEXT,
  resolved INTEGER DEFAULT 0,
  created_at REAL
);
CREATE INDEX IF NOT EXISTS idx_traces_mission ON traces(mission_id, created_at);
"""


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()


def log_trace(mission_id: int, agent: str, action: str, payload: str = "",
              ok: bool = True, latency_ms: int = 0):
    with get_db() as db:
        db.execute(
            "INSERT INTO traces (mission_id, agent, action, payload, ok, latency_ms, created_at)"
            " VALUES (?,?,?,?,?,?,?)",
            (mission_id, agent, action, payload[:4000], int(ok), latency_ms, time.time()),
        )


def open_incident(mission_id: int, severity: str, summary: str, remediation: str = ""):
    with get_db() as db:
        db.execute(
            "INSERT INTO incidents (mission_id, severity, summary, remediation, created_at)"
            " VALUES (?,?,?,?,?)",
            (mission_id, severity, summary, remediation, time.time()),
        )


def resolve_incident(incident_id: int):
    with get_db() as db:
        db.execute("UPDATE incidents SET resolved=1 WHERE id=?", (incident_id,))


def create_mission(name: str, target_url: str, check_prompt: str = "") -> int:
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO missions (name, target_url, check_prompt, created_at) VALUES (?,?,?,?)",
            (name, target_url, check_prompt, time.time()),
        )
        return cur.lastrowid


def list_missions():
    with get_db() as db:
        return [dict(r) for r in db.execute(
            "SELECT * FROM missions ORDER BY id DESC").fetchall()]


def recent_traces(mission_id: int, limit: int = 50):
    with get_db() as db:
        return [dict(r) for r in db.execute(
            "SELECT * FROM traces WHERE mission_id=? ORDER BY id DESC LIMIT ?",
            (mission_id, limit)).fetchall()]


def recent_incidents(mission_id: int = None, limit: int = 50):
    with get_db() as db:
        if mission_id:
            rows = db.execute(
                "SELECT * FROM incidents WHERE mission_id=? ORDER BY id DESC LIMIT ?",
                (mission_id, limit)).fetchall()
        else:
            rows = db.execute(
                "SELECT * FROM incidents ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
