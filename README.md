# SentinelOps — Multi-agent Pipeline Guardian

[![Zyrelyx Global AI Hackathon](https://img.shields.io/badge/Zyrelyx-Global%20AI%20Hackathon-6c8cff)](https://zyrelyx-global-ai-hackathon.devpost.com/)

SentinelOps is a **multi-agent system that watches your production pipelines and heals them
before humans notice**. Four specialised agents — **Scout, Analyst, Healer, Reporter** — are
routed by an **Orchestrator** with production-grade guardrails: exponential-backoff retries,
per-agent sliding-window rate limits, and per-agent circuit breakers.

## Why

AI/ops teams drown in flaky dependencies: flaky APIs, rate-limited scrapers, silent data
drift. Traditional monitors only *alert*. SentinelOps closes the loop: it **diagnoses with an
LLM and remediates automatically**, escalating to humans only when the playbook fails.

## Architecture

```
                      ┌─────────────────────────────┐
 mission (name, url) ─▶        Orchestrator         │  asyncio queue
                      │  routing · stats · survive  │
                      └──────┬──────────────────────┘
              ┌──────────────┼───────────────┐
              ▼              ▼               ▼
         ┌────────┐    ┌─────────┐    ┌─────────┐
         │ Scout  │───▶│ Analyst │───▶│ Healer  │──▶ Reporter
         │ probe  │    │ LLM dx  │    │ retry / │     (trace)
         └────────┘    └─────────┘    │ escalate│
                                      └─────────┘
   Guardrails: retries+backoff · rate limiter (RPM) · circuit breaker · LLM fallback
   State: SQLite (missions, traces, incidents) · API: FastAPI · UI: live dashboard
```

- **Scout** — deterministic probe: HTTP status, latency, content sample.
- **Analyst** — LLM (Qwen3.6-35B-A3B via OpenRouter) diagnoses severity + chooses a
  remediation play from a constrained set (`retry|backoff|escalate|none`). **Falls back to a
  deterministic rule-based diagnosis if the LLM is unavailable** — the pipeline never blocks
  on model failure.
- **Healer** — executes the play: re-probe (auto-recovery), or escalate into an incident.
- **Reporter** — structured trace for every hop, stored in SQLite and streamed to the UI.

## Resilience (the judging rubric, engineered in)

| Failure mode | Guardrail |
|---|---|
| LLM/HTTP transient errors | 3 retries, exponential backoff 2s→4s→8s |
| Model provider rate limits | Sliding-window RPM limiter per agent |
| Provider outage | Circuit breaker: opens after 5 consecutive failures, half-open probe after 120s |
| Reasoning model returns empty content | Explicit detection + retry (max_tokens guard) |
| Malformed LLM JSON | code-fence strip + regex `{...}` salvage + deterministic fallback |
| Orchestrator crash | exceptions isolated per mission; loop survives |

## Run it

```bash
pip install fastapi uvicorn
cd D:/NetMind/zyrelyx
uvicorn app.api.main:app --port 8899
# open http://127.0.0.1:8899  → deploy a mission against any URL
```

Create a mission via API:

```bash
curl -X POST http://127.0.0.1:8899/api/missions \
  -H "Content-Type: application/json" \
  -d '{"name":"Zindi API","target_url":"https://zindi.world"}'
```

Then watch traces and incidents on the dashboard (auto-refresh every 5s), or pull them:
`GET /api/missions/{id}/traces`, `GET /api/incidents`, `GET /api/stats`.

## Configuration

All guardrail knobs live in `app/core/config.py` (retries, backoff base, RPM, circuit
threshold/cooldown, model id). The OpenRouter key is read from a local file referenced by
`OPENROUTER_KEY_PATH` — never hard-coded, never committed.

## Roadmap

- Planner agent that composes new remediation playbooks from incident history
- Prometheus exporter + webhook escalation (Slack/Telegram)
- Multi-tenant mission packs (YAML import)

## Video walkthrough

See `docs/walkthrough.md` (script) — demo video link will be attached to the Devpost submission.
