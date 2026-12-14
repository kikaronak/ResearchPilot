from __future__ import annotations


def precision_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    top = ranked[:k]
    return sum(1 for r in top if r in relevant) / k if k else 0.0


def recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    return sum(1 for r in ranked[:k] if r in relevant) / len(relevant) if relevant else 0.0


def reciprocal_rank(ranked: list[str], relevant: set[str]) -> float:
    for i, r in enumerate(ranked, 1):
        if r in relevant: return 1.0 / i
    return 0.0


def mean(xs): xs = list(xs); return sum(xs) / len(xs) if xs else 0.0


def accuracy(pairs: list[tuple[bool]]) -> float:
    pairs = list(pairs); return sum(1 for p in pairs if p) / len(pairs) if pairs else 0.0
