# SentinelOps core config
import os

OPENROUTER_KEY_PATH = os.environ.get(
    "OPENROUTER_KEY_PATH", "D:/NetMind/credentials/openrouter_key.txt"
)
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "Qwen/Qwen3.6-35B-A3B"  # reasoning model — max_tokens >= 500 for content

DB_PATH = os.environ.get("SENTINELOPS_DB", "D:/NetMind/zyrelyx/sentinelops.db")

# Guardrails
MAX_RETRIES = 3
BACKOFF_BASE_S = 2          # exponential backoff: 2s, 4s, 8s
RATE_LIMIT_RPM = 15         # per-agent requests per minute
CIRCUIT_THRESHOLD = 5       # consecutive failures before open circuit
CIRCUIT_COOLDOWN_S = 120    # seconds before half-open probe
TASK_TIMEOUT_S = 120

# Worker agent check interval
HEARTBEAT_S = 30
