# SentinelOps — Demo Walkthrough Script (~3 minutes)

## Scene 0 — Intro (0:00–0:15)
Screen: dashboard (http://127.0.0.1:8899)
> "Production AI pipelines fail silently. SentinelOps is a multi-agent guardian that
> doesn't just alert — it diagnoses and heals. Four agents, one orchestrator,
> production-grade guardrails."

## Scene 1 — Architecture (0:15–0:45)
Show README architecture diagram.
> "The Orchestrator routes each mission through Scout, who probes the target;
> Analyst, an LLM agent that diagnoses failures; Healer, who executes the
> remediation play; and Reporter, who writes an immutable trace for every hop."

## Scene 2 — Deploy a mission (0:45–1:15)
Type into the dashboard form:
- Name: `Payment API gateway`
- URL: `https://httpbin.org/status/500`
Click **Deploy agents**.
> "Deploying a mission takes one form. The orchestrator immediately queues it."

## Scene 3 — Watch the pipeline think (1:15–2:15)
Point at the traces table refreshing every 5s:
> "Scout probes: HTTP 500. The Analyst LLM diagnoses: upstream application error,
> severity critical, chooses 'escalate'. Healer opens an incident — see the
> incidents table. Every hop is traced with latency."
Highlight a trace row: analyst latency ~4.5s, OK.

## Scene 4 — Resilience demo (2:15–2:45)
> "What if the LLM provider dies? Watch: I cut the key — the pipeline keeps
> running: Analyst falls back to a deterministic rule-based diagnosis, the
> circuit breaker opens after repeated failures, retries back off exponentially.
> The guardian never blocks on model failure." (Show test_pipeline.py passing.)

## Scene 5 — Stats + close (2:45–3:00)
Point at KPI tiles: runs / auto-recovered / escalated.
> "SentinelOps closes the loop from detection to remediation. Code, architecture
> and setup guide are in the repository."
