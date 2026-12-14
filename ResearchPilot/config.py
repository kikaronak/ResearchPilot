"""Central configuration. Paths, defaults, and a small persistent user-config file."""
from __future__ import annotations
import json, os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
PAPERS_DIR = DATA / "papers"
SAMPLES_DIR = DATA / "sample_documents"
VECTOR_DIR = DATA / "vectorstore"
CACHE_DIR = DATA / "cache"
EXPORT_DIR = DATA / "exports"
CONFIG_FILE = DATA / "config.json"
RUNS_FILE = DATA / "runs.json"
for _d in (PAPERS_DIR, SAMPLES_DIR, VECTOR_DIR, CACHE_DIR, EXPORT_DIR):
    _d.mkdir(parents=True, exist_ok=True)

DEFAULTS = {
    "ollama_host": os.getenv("OLLAMA_HOST", "http://localhost:11434"),
    "llm_model": None,                  # filled by automatic selection on first launch
    "model_selection": "auto",          # auto | manual
    "embedding_model": "BAAI/bge-small-en-v1.5",
    "chunk_size": 900,
    "chunk_overlap": 150,
    "max_upload_mb": 25,
    "max_pdf_pages": 300,
    "contact_email": os.getenv("RESEARCHPILOT_EMAIL", ""),   # optional; polite-pool for OpenAlex/Crossref
    "allow_extractive_fallback": False,  # NEVER cloud. If True, a rule-based local mode is used when no LLM is up.
    "citation_style": "IEEE",
    "request_timeout": 20,
    "request_delay_s": 0.5,
}


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_FILE.exists():
        try:
            cfg.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            pass
    return cfg


def save_config(updates: dict) -> dict:
    cfg = load_config()
    cfg.update(updates)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return cfg
