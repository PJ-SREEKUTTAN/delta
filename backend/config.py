"""Central configuration for DELTA.

The .env file is always read from the project root (the folder that contains
`backend/` and `frontend/`), no matter where the server is started from.
"""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / "frontend"

load_dotenv(ROOT_DIR / ".env")


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


@dataclass
class Settings:
    app_name: str = "DELTA"
    tagline: str = "Intelligence Beyond Boundaries."
    credit: str = "Created by OG Studios"
    institution: str = "Sree Rama Government Polytechnic College"

    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    embedding_model: str = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001").strip()
    rag_top_k: int = _int("RAG_TOP_K", 4)
    rag_min_score: float = _float("RAG_MIN_SCORE", 0.45)

    max_message_chars: int = _int("MAX_MESSAGE_CHARS", 4000)
    max_history_turns: int = _int("MAX_HISTORY_TURNS", 20)
    rate_limit_per_minute: int = _int("RATE_LIMIT_PER_MINUTE", 20)

    allowed_origins: tuple = tuple(
        o.strip()
        for o in os.getenv("ALLOWED_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000").split(",")
        if o.strip()
    )


settings = Settings()
