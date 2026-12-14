"""Persistent exact-cosine vector store (NumPy) with metadata filtering.

Chosen over FAISS/Chroma deliberately: exact search is fast enough for tens of thousands of chunks
(a literature workspace), adds no native dependency, and persists as .npy + .json.
"""
from __future__ import annotations
import json, threading
from pathlib import Path
import numpy as np


class VectorStore:
    def __init__(self, directory: Path, dim: int | None = None):
        self.dir = Path(directory); self.dir.mkdir(parents=True, exist_ok=True)
        self.vec_file, self.meta_file = self.dir / "vectors.npy", self.dir / "meta.json"
        self._lock = threading.Lock()
        self.vectors = np.zeros((0, dim or 0), dtype=np.float32)
        self.meta: list[dict] = []
        self._load()

    def _load(self):
        if self.vec_file.exists() and self.meta_file.exists():
            try:
                self.vectors = np.load(self.vec_file)
                self.meta = json.loads(self.meta_file.read_text(encoding="utf-8"))
                if len(self.meta) != len(self.vectors): raise ValueError("size mismatch")
            except (OSError, ValueError, json.JSONDecodeError):
                self.vectors, self.meta = np.zeros((0, 0), dtype=np.float32), []

    def save(self):
        with self._lock:
            np.save(self.vec_file, self.vectors)
            self.meta_file.write_text(json.dumps(self.meta), encoding="utf-8")

    def __len__(self): return len(self.meta)

    def has_paper(self, paper_id: str) -> bool:
        return any(m["paper_id"] == paper_id for m in self.meta)

    def add(self, vectors: np.ndarray, metas: list[dict], persist=True):
        if len(vectors) == 0: return
        with self._lock:
            if self.vectors.shape[1] not in (0, vectors.shape[1]):
                raise ValueError(f"Embedding dimension changed ({self.vectors.shape[1]} -> {vectors.shape[1]}). "
                                 "Re-index papers after changing the embedding model.")
            self.vectors = np.vstack([self.vectors, vectors]) if len(self.vectors) else vectors.astype(np.float32)
            self.meta.extend(metas)
        if persist: self.save()

    def delete_paper(self, paper_id: str):
        with self._lock:
            keep = [i for i, m in enumerate(self.meta) if m["paper_id"] != paper_id]
            self.vectors = self.vectors[keep] if keep else np.zeros((0, self.vectors.shape[1]), dtype=np.float32)
            self.meta = [self.meta[i] for i in keep]
        self.save()

    def search(self, qvec: np.ndarray, k=8, paper_ids: set[str] | None = None, year_range=None) -> list[tuple[float, dict]]:
        if not len(self.meta): return []
        sims = self.vectors @ qvec.reshape(-1)
        order = np.argsort(-sims)
        out = []
        for i in order:
            m = self.meta[i]
            if paper_ids is not None and m["paper_id"] not in paper_ids: continue
            if year_range and m.get("year") and not (year_range[0] <= m["year"] <= year_range[1]): continue
            out.append((float(sims[i]), m))
            if len(out) >= k: break
        return out

    def stats(self) -> dict:
        return {"chunks": len(self.meta), "papers": len({m["paper_id"] for m in self.meta}),
                "dim": int(self.vectors.shape[1]) if self.vectors.ndim == 2 else 0,
                "bytes_on_disk": sum(f.stat().st_size for f in self.dir.glob("*") if f.is_file())}
