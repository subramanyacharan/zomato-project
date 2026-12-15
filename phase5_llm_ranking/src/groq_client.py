import json
import re
from typing import Any

import requests

from p5_config import GROQ_API_KEY, GROQ_API_URL, GROQ_MODEL


def _extract_json(content: str) -> dict[str, Any]:
    text = content.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()
    return json.loads(text)


def call_groq(prompt: str, timeout_seconds: int = 90) -> dict[str, Any]:
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY is not set. Please set it before running Phase 5.")

    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": GROQ_MODEL,
        "temperature": 0.2,
        "max_tokens": 4096,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a restaurant recommendation engine. "
                    "Return strict JSON only. Do not include markdown."
                ),
            },
            {"role": "user", "content": prompt},
        ],
    }

    response = requests.post(
        GROQ_API_URL, headers=headers, json=payload, timeout=timeout_seconds
    )
    if not response.ok:
        detail = response.text.strip() or response.reason
        raise RuntimeError(f"Groq API error {response.status_code}: {detail}")

    data = response.json()
    message = data["choices"][0]["message"]
    content = message.get("content") or ""
    if not str(content).strip():
        raise ValueError("Groq response did not include JSON content.")

    try:
        return _extract_json(str(content))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Groq response is not valid JSON: {content}") from exc
