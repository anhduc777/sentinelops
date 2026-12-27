# LLM client via OpenRouter (Qwen3.6-35B-A3B) with structured JSON output
import json
import urllib.request

from .config import OPENROUTER_KEY_PATH, OPENROUTER_URL, MODEL
from .resilience import with_retries, RateLimiter, CircuitBreaker


def _key() -> str:
    with open(OPENROUTER_KEY_PATH, encoding="utf-8") as f:
        return f.read().strip()


def chat(messages: list, temperature: float = 0.2, max_tokens: int = 2000):
    """Return (content, latency_ms) or (None, error_str). Resilience-wrapped."""
    body = json.dumps({
        "model": MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }).encode()

    def _call():
        req = urllib.request.Request(
            OPENROUTER_URL, data=body, method="POST",
            headers={
                "Authorization": f"Bearer {_key()}",
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=90) as r:
            data = json.loads(r.read().decode())
        content = data["choices"][0]["message"]["content"]
        if content is None:
            raise ValueError("empty content (max_tokens too small for reasoning model)")
        content = content.strip()
        if not content:
            raise ValueError("blank content (max_tokens too small for reasoning model)")
        return content

    return with_retries(_call, agent="llm",
                        rate_limiter=RateLimiter(rpm=20),
                        breaker=CircuitBreaker(threshold=4))


def ask_json(system: str, user: str, temperature: float = 0.2):
    """Ask for strict JSON. Returns parsed dict or None."""
    content, latency = chat(
        [{"role": "system", "content": system + "\nRespond with ONLY valid JSON."},
         {"role": "user", "content": user}],
        temperature=temperature,
    )
    if content is None:
        return None, latency
    try:
        # strip possible code fences
        s = content.strip()
        if s.startswith("```"):
            s = s.split("```")[1]
            if s.startswith("json"):
                s = s[4:]
        return json.loads(s), latency
    except Exception:
        # salvage first {...} block
        import re
        m = re.search(r"\{.*\}", content, re.S)
        if m:
            try:
                return json.loads(m.group(0)), latency
            except Exception:
                return None, latency
        return None, latency
