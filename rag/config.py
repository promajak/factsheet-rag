"""Paths and laptop-friendly defaults. No server or accelerator is required for storage."""

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    manifest: Path = ROOT / "data" / "sources.csv"
    state: Path = field(
        default_factory=lambda: Path(os.getenv("RAG_DATA_DIR", ROOT / ".rag")).resolve()
    )
    host: str = field(
        default_factory=lambda: os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
    )
    embed_model: str = field(
        default_factory=lambda: os.getenv("RAG_EMBED_MODEL", "all-minilm:latest")
    )
    chat_model: str = field(
        default_factory=lambda: os.getenv("RAG_CHAT_MODEL", "qwen2.5:1.5b")
    )
    batch_size: int = 4
    context_size: int = 2048
    chunk_words: int = 76
    overlap_words: int = 14

    @property
    def db(self):
        return self.state / "index.sqlite3"

    def pdf(self, digest):
        return self.state / "pdf" / (digest + ".pdf")
