# FastAPI app: REST API + dashboard
import asyncio

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel

from ..core.store import (create_mission, list_missions, recent_traces,
                          recent_incidents)
from ..agents.orchestrator import Orchestrator

app = FastAPI(title="SentinelOps", version="1.0.0")
orch = Orchestrator()


class MissionIn(BaseModel):
    name: str
    target_url: str
    check_prompt: str = ""


@app.on_event("startup")
async def _startup():
    await orch.start()


@app.on_event("shutdown")
async def _shutdown():
    await orch.stop()


@app.post("/api/missions")
async def api_create(m: MissionIn):
    mid = create_mission(m.name, m.target_url, m.check_prompt)
    await orch.queue.put(mid)
    return {"id": mid, "queued": True}


@app.get("/api/missions")
async def api_list():
    return list_missions()


@app.get("/api/missions/{mid}/traces")
async def api_traces(mid: int):
    return recent_traces(mid)


@app.get("/api/incidents")
async def api_incidents():
    return recent_incidents()


@app.get("/api/stats")
async def api_stats():
    return orch.stats


@app.post("/api/tick")
async def api_tick():
    """Manual trigger: enqueue all active missions (cron-friendly)."""
    await orch.enqueue_all()
    return {"queued": True, "stats": orch.stats}


@app.get("/", response_class=HTMLResponse)
async def dashboard():
    return FileResponse("D:/NetMind/zyrelyx/static/dashboard.html")
