"""Read app settings from environment variables, with defaults for offline use."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Read settings from .env when it exists.
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

# Policy PDF used by retrieval.
POLICY_PDF = Path(os.getenv("POLICY_PDF_PATH", BASE_DIR / "data" / "Employee_Leave_Policy_2026.pdf"))

# Retrieval settings.
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "700"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "120"))
TOP_K = int(os.getenv("TOP_K", "4"))

# Provider to use: auto, openai, gemini or offline.
# In auto mode, OpenAI is tried first, then Gemini, then the offline fallback.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "auto").strip().lower()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

# Embedding provider: auto, openai or local. Local embeddings work offline.
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "auto").strip().lower()
OPENAI_EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
