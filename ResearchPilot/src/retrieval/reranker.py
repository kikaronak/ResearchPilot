"""Optional cross-encoder reranker (used only if sentence-transformers is installed and enabled)."""
from __future__ import annotations


class CrossEncoderReranker:
    def __init__(self, name="cross-encoder/ms-marco-MiniLM-L-6-v2"):
        from sentence_transformers import CrossEncoder
        self.model = CrossEncoder(name)

    def rerank(self, query: str, hits: list[dict]) -> list[dict]:
        if not hits: return hits
        scores = self.model.predict([(query, h["text"]) for h in hits])
        for h, s in zip(hits, scores): h["rerank"] = float(s)
        return sorted(hits, key=lambda h: -h["rerank"])


def maybe_reranker():
    try:
        return CrossEncoderReranker()
    except Exception:
        return None
