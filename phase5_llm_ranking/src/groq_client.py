import json
import re
from typing import Any

import requests

from p5_config import (
    DEFAULT_GROQ_MODEL,
    GROQ_API_URL,
    RETIRED_GROQ_MODELS,
    configured_groq_model,
    groq_api_key,
)

MODELS_URL = "https://api.groq.com/openai/v1/models"
PREFERRED_MODELS = (
    DEFAULT_GROQ_MODEL,
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
    "allam-2-7b",
)
_cached_model: str | None = None


def _extract_json(content: str) -> dict[str, Any]:
    text = content.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()
    return json.loads(text)


def _is_chat_model(model_id: str) -> bool:
    lowered = model_id.lower()
    blocked = ("whisper", "orpheus", "prompt-guard", "llama-guard")
    return not any(part in lowered for part in blocked)


def _available_chat_models(headers: dict[str, str]) -> list[str]:
    try:
        response = requests.get(MODELS_URL, headers=headers, timeout=30)
    except requests.RequestException:
        return []
    if not response.ok:
        return []
    models = []
    for item in response.json().get("data", []):
        model_id = str(item.get("id") or "").strip()
        if model_id and _is_chat_model(model_id):
            models.append(model_id)
    return models


def _pick_model(headers: dict[str, str], preferred: str, exclude: set[str] | None = None) -> str:
    skipped = set(exclude or set()) | set(RETIRED_GROQ_MODELS)
    available = _available_chat_models(headers)
    candidates = [preferred, *PREFERRED_MODELS]
    if available:
        for candidate in candidates:
            if candidate in available and candidate not in skipped:
                return candidate
        for model_id in available:
            if model_id not in skipped:
                return model_id
    for candidate in candidates:
        if candidate not in skipped:
            return candidate
    return DEFAULT_GROQ_MODEL


def _post(headers: dict[str, str], model: str, prompt: str, timeout_seconds: int, json_mode: bool) -> requests.Response:
    payload: dict[str, Any] = {
        "model": model,
        "temperature": 0.2,
        "max_tokens": 4096,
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
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    return requests.post(GROQ_API_URL, headers=headers, json=payload, timeout=timeout_seconds)


def call_groq(prompt: str, timeout_seconds: int = 90) -> dict[str, Any]:
    api_key = groq_api_key()
    if not api_key:
        raise ValueError("GROQ_API_KEY is not set. Please set it before running Phase 5.")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    global _cached_model
    model = _cached_model or _pick_model(headers, configured_groq_model())
    response = _post(headers, model, prompt, timeout_seconds, json_mode=True)

    if response.status_code == 400 and "response_format" in response.text:
        response = _post(headers, model, prompt, timeout_seconds, json_mode=False)

    if response.status_code == 404:
        _cached_model = None
        model = _pick_model(headers, configured_groq_model(), exclude={model})
        response = _post(headers, model, prompt, timeout_seconds, json_mode=True)
        if response.status_code == 400 and "response_format" in response.text:
            response = _post(headers, model, prompt, timeout_seconds, json_mode=False)

    if not response.ok:
        detail = response.text.strip() or response.reason
        raise RuntimeError(f"Groq API error {response.status_code} for model {model}: {detail}")

    _cached_model = model
    data = response.json()
    message = data["choices"][0]["message"]
    content = message.get("content") or ""
    if not str(content).strip():
        raise ValueError(f"Groq response from {model} did not include JSON content.")

    try:
        return _extract_json(str(content))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Groq response is not valid JSON: {content}") from exc
