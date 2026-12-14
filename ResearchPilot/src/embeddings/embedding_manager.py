"""Embeddings. Primary: sentence-transformers (BAAI/bge-small-en-v1.5). Fallback: feature hashing.

The hashing embedder is a lexical (bag of word/bigram) vector, NOT a semantic model. It is used only
when sentence-transformers is not installed (e.g. in the offline test sandbox). `backend` tells the UI which is active.
"""
from __future__ import annotations
import hashlib, re
import numpy as np

DIM_HASH = 512
_STOP = set("the a an of and in to for on with is are was were by from as at that this it be we our".split())


class HashingEmbedder:
    backend = "hashing-fallback (lexical)"
    dim = DIM_HASH

    def embed(self, texts: list[str], query: bool = False) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, t in enumerate(texts):
            w = [x for x in re.findall(r"[a-z0-9]+", t.lower()) if x not in _STOP]
            feats = w + [f"{a}_{b}" for a, b in zip(w, w[1:])]
            for f in feats:
                h = int(hashlib.md5(f.encode()).hexdigest()[:8], 16)
                out[i, h % self.dim] += 1.0
        n = np.linalg.norm(out, axis=1, keepdims=True)
        return out / np.clip(n, 1e-9, None)


class STEmbedder:
    def __init__(self, name: str):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(name)
        self.backend = f"sentence-transformers:{name}"
        self.dim = self.model.get_sentence_embedding_dimension()
        self._bge = "bge" in name.lower()

    def embed(self, texts: list[str], query: bool = False) -> np.ndarray:
        if query and self._bge:
            texts = ["Represent this sentence for searching relevant passages: " + t for t in texts]
        return np.asarray(self.model.encode(texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False),
                          dtype=np.float32)


_cache: dict[str, object] = {}


def get_embedder(name: str = "BAAI/bge-small-en-v1.5", allow_fallback: bool = True):
    if name in _cache:
        return _cache[name]
    try:
        _cache[name] = STEmbedder(name)
    except Exception as e:
        if not allow_fallback:
            raise
        emb = HashingEmbedder()
        emb.backend += f" [sentence-transformers unavailable: {type(e).__name__}]"
        _cache[name] = emb
    return _cache[name]
