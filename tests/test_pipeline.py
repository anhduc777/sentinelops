"""SentinelOps smoke test — no external LLM needed for pipeline mechanics."""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Use a test DB so we don't pollute the real one
os.environ["SENTINELOPS_DB"] = os.path.join(os.path.dirname(__file__), "test.db")

from app.core.store import create_mission, recent_traces, recent_incidents  # noqa: E402
from app.agents.workers import scout_check, analyst_diagnose, healer_remediate  # noqa: E402
from app.core.config import DB_PATH  # noqa: E402


def test_scout_ok():
    check = scout_check("https://example.com")
    assert check["ok"], check
    assert check["http"] == 200
    print("scout OK:", check["http"], check["latency_ms"], "ms")


def test_scout_fail():
    check = scout_check("https://no-such-host-xyz-12345.invalid")
    assert not check["ok"], check
    assert "error" in check
    print("scout fail-path OK:", check["error"][:50])


def test_analyst_fallback():
    # Force LLM failure with an invalid key path → deterministic fallback must kick in
    import app.core.llm as llm
    llm.OPENROUTER_KEY_PATH = "D:/definitely/missing/key.txt"
    mid = create_mission("t-fallback", "https://no-such-host-xyz-12345.invalid")
    mission = {"id": mid, "name": "t-fallback", "target_url": "https://x.invalid"}
    check = scout_check(mission["target_url"])
    dx = analyst_diagnose(mission, check)
    assert dx["severity"] in ("info", "warn", "critical"), dx
    assert dx["remediation"] in ("retry", "backoff", "escalate", "none"), dx
    print("analyst fallback OK:", dx["severity"], dx["remediation"])
    rem = healer_remediate(mission, dx)
    assert rem["action"] in ("escalate", "retry"), rem
    incs = recent_incidents(mid)
    assert len(incs) >= 1, "incident should be open"
    print("healer escalate OK: incident", incs[0]["id"], incs[0]["severity"])
    tr = recent_traces(mid)
    agents = {t["agent"] for t in tr}
    assert "analyst" in agents and "healer" in agents, agents
    print("traces OK:", sorted(agents))


if __name__ == "__main__":
    test_scout_ok()
    test_scout_fail()
    test_analyst_fallback()
    print("ALL TESTS PASSED")
