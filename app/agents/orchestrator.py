# Orchestrator: routes missions through the agent pipeline, in-memory asyncio queue + scheduler
import asyncio
import time

from .workers import scout_check, analyst_diagnose, healer_remediate, reporter_summarize
from ..core.store import get_db, list_missions, log_trace


class Orchestrator:
    def __init__(self):
        self.queue: asyncio.Queue = asyncio.Queue()
        self.running = False
        self._task = None
        self.stats = {"runs": 0, "recovered": 0, "escalated": 0}

    async def enqueue_all(self):
        for m in list_missions():
            if m.get("status") == "active":
                await self.queue.put(m["id"])

    async def run_one(self, mission_id: int):
        with get_db() as db:
            row = db.execute("SELECT * FROM missions WHERE id=?", (mission_id,)).fetchone()
        if row is None:
            return
        mission = dict(row)
        t0 = time.time()
        check = await asyncio.to_thread(scout_check, mission["target_url"])
        log_trace(mission_id, "scout", "check", json.dumps(
            {k: check.get(k) for k in ("ok", "http", "latency_ms", "error")}, ensure_ascii=False),
            ok=check.get("ok", False), latency_ms=check.get("latency_ms", 0))
        diagnosis = await asyncio.to_thread(analyst_diagnose, mission, check)
        remediation = await asyncio.to_thread(healer_remediate, mission, diagnosis)
        await asyncio.to_thread(reporter_summarize, mission, check, diagnosis, remediation)
        if remediation.get("recheck_ok"):
            self.stats["recovered"] += 1
        if remediation.get("incident_id"):
            self.stats["escalated"] += 1
        self.stats["runs"] += 1
        with get_db() as db:
            db.execute("UPDATE missions SET last_run_at=? WHERE id=?", (time.time(), mission_id))

    async def _loop(self):
        while self.running:
            try:
                mission_id = await asyncio.wait_for(self.queue.get(), timeout=5)
                await self.run_one(mission_id)
            except asyncio.TimeoutError:
                continue
            except Exception:  # noqa: BLE001 - orchestrator must survive
                await asyncio.sleep(2)

    async def start(self):
        if self.running:
            return
        self.running = True
        self._task = asyncio.create_task(self._loop())

    async def stop(self):
        self.running = False
        if self._task:
            self._task.cancel()


import json  # noqa: E402  (used in run_one)
