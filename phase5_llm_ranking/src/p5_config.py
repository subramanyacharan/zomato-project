import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
PHASE3_ROOT = PROJECT_ROOT.parent / "phase3_preference_collection"
PHASE4_ROOT = PROJECT_ROOT.parent / "phase4_candidate_filtering"

PHASE3_PROFILE_FILE = PHASE3_ROOT / "output" / "profiles" / "latest_profile.json"
PHASE4_METADATA_FILE = PHASE4_ROOT / "output" / "metadata" / "latest_filtering.json"

OUTPUT_DIR = PROJECT_ROOT / "output"
RECOMMENDATIONS_DIR = OUTPUT_DIR / "recommendations"
METADATA_DIR = OUTPUT_DIR / "metadata"

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
# Shut down for developer accounts on 2026-08-16. Requests to these IDs 404.
RETIRED_GROQ_MODELS = {"llama-3.3-70b-versatile", "llama-3.1-8b-instant"}
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"


def _secret(name: str) -> str | None:
    try:
        import streamlit as st

        value = st.secrets.get(name)
        if value:
            return str(value)
    except Exception:
        return None
    return None


def configured_groq_model() -> str:
    raw = os.getenv("GROQ_MODEL") or _secret("GROQ_MODEL") or DEFAULT_GROQ_MODEL
    configured = str(raw).strip().strip('"').strip("'")
    if configured in RETIRED_GROQ_MODELS:
        return DEFAULT_GROQ_MODEL
    return configured


def groq_api_key() -> str | None:
    return os.getenv("GROQ_API_KEY") or _secret("GROQ_API_KEY")


GROQ_MODEL = configured_groq_model()
GROQ_API_KEY = groq_api_key()

DEFAULT_TOP_N = 10
