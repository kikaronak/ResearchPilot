"""Hybrid retrieval: dense (cosine) + BM25, merged with Reciprocal Rank Fusion, optional rerank."""
from __future__ import annotations
import math, re
from collections import Counter

_tok = lambda s: re.findall(r"[a-z0-9]+", s.lower())


class BM25:
    def __init__(self, docs: list[str], k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(_tok(d)) for d in docs]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = (sum(self.len) / len(docs)) if docs else 1.0
        df = Counter(w for t in self.tf for w in t)
        n = len(docs)
        self.idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}

    def scores(self, query: str) -> list[float]:
        q = _tok(query); out = []
        for tf, ln in zip(self.tf, self.len):
            s = 0.0
            for w in q:
                if w in tf:
                    f = tf[w]
                    s += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * ln / self.avg))
            out.append(s)
        return out


class Retriever:
    def __init__(self, store, embedder, reranker=None):
        self.store, self.embedder, self.reranker = store, embedder, reranker
        self._bm25, self._bm25_n = None, -1

    def _bm(self):
        if self._bm25_n != len(self.store):
            self._bm25 = BM25([m["text"] for m in self.store.meta]); self._bm25_n = len(self.store)
        return self._bm25

    def search(self, query: str, k=6, paper_ids=None, year_range=None, hybrid=True) -> list[dict]:
        if not len(self.store): return []
        qv = self.embedder.embed([query], query=True)[0]
        dense = self.store.search(qv, k=max(k * 4, 20), paper_ids=paper_ids, year_range=year_range)
        ranks: dict[str, float] = {}
        by_id: dict[str, dict] = {}
        for r, (s, m) in enumerate(dense):
            ranks[m["chunk_id"]] = ranks.get(m["chunk_id"], 0) + 1 / (60 + r); by_id[m["chunk_id"]] = {**m, "dense": s}
        if hybrid:
            sc = self._bm().scores(query)
            order = sorted(range(len(sc)), key=lambda i: -sc[i])
            r = 0
            for i in order:
                m = self.store.meta[i]
                if sc[i] <= 0: break
                if paper_ids is not None and m["paper_id"] not in paper_ids: continue
                if year_range and m.get("year") and not (year_range[0] <= m["year"] <= year_range[1]): continue
                ranks[m["chunk_id"]] = ranks.get(m["chunk_id"], 0) + 1 / (60 + r)
                by_id.setdefault(m["chunk_id"], {**m, "dense": 0.0}); by_id[m["chunk_id"]]["bm25"] = sc[i]
                r += 1
                if r >= max(k * 4, 20): break
        hits = [dict(by_id[c], score=s) for c, s in sorted(ranks.items(), key=lambda x: -x[1])]
        if self.reranker: hits = self.reranker.rerank(query, hits)
        return hits[:k]
