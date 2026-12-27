# SentinelOps agents: Scout (check target), Analyst (LLM diagnose), Healer (remediate), Reporter
import json
import time
import urllib.request

from ..core.llm import ask_json
from ..core.store import log_trace, open_incident, resolve_incident
from ..core.config import TASK_TIMEOUT_S


def scout_check(target_url: str, timeout: int = 20) -> dict:
    """Probe target: reachability + latency + content sample."""
    t0 = time.time()
    try:
        req = urllib.request.Request(target_url, headers={"User-Agent": "SentinelOps/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(4000).decode("utf-8", errors="replace")
            return {
                "ok": True,
                "http": r.status,
                "latency_ms": round((time.time() - t0) * 1000),
                "sample": body[:1200],
            }
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"{type(e).__name__}: {e}",
                "latency_ms": round((time.time() - t0) * 1000)}


ANALYST_SYSTEM = (
    "You are a Senior SRE analyst. Given a service check result and the mission context, "
    "diagnose the issue. Output JSON: {severity: 'info'|'warn'|'critical', "
    "diagnosis: string, remediation: 'retry'|'backoff'|'escalate'|'none', summary: string}"
)


def analyst_diagnose(mission: dict, check: dict) -> dict:
    out, latency = ask_json(
        ANALYST_SYSTEM,
        json.dumps({"mission": mission["name"], "target": mission["target_url"],
                    "check": check}, ensure_ascii=False),
    )
    log_trace(mission["id"], "analyst", "diagnose",
              json.dumps(out or {"error": latency}, ensure_ascii=False),
              ok=out is not None, latency_ms=latency or 0)
    if out is None:
        # Deterministic fallback: never block the pipeline on LLM failure
        out = {"severity": "warn" if check.get("ok") else "critical",
               "diagnosis": "llm-unavailable; rule-based fallback",
               "remediation": "retry" if check.get("ok") else "escalate",
               "summary": check.get("error") or f"http {check.get('http')}"}
    return out


def healer_remediate(mission: dict, diagnosis: dict) -> dict:
    """Apply remediation. retry = re-probe once; escalate = open incident; none = log."""
    action = diagnosis.get("remediation", "none")
    result = {"action": action}
    if action == "retry":
        recheck = scout_check(mission["target_url"])
        result["recheck_ok"] = recheck.get("ok")
        if recheck.get("ok"):
            log_trace(mission["id"], "healer", "recovered-after-retry",
                      json.dumps({"latency_ms": recheck.get("latency_ms")}))
            return result
        action = "escalate"  # fallthrough
    if action == "escalate":
        iid = open_incident(mission["id"], diagnosis.get("severity", "warn"),
                            diagnosis.get("summary", ""), diagnosis.get("diagnosis", ""))
        result["incident_id"] = iid
    log_trace(mission["id"], "healer", action, json.dumps(result, ensure_ascii=False))
    return result


def reporter_summarize(mission: dict, check: dict, diagnosis: dict, remediation: dict) -> dict:
    entry = {"mission": mission["name"], "ok": check.get("ok"),
             "severity": diagnosis.get("severity"), "action": remediation.get("action"),
             "at": time.strftime("%H:%M:%S")}
    log_trace(mission["id"], "reporter", "report", json.dumps(entry, ensure_ascii=False))
    return entry
