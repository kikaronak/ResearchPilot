"""Shared paper record, HTTP helper (polite, rate-limited), de-duplication and ranking."""
from __future__ import annotations
import hashlib, re, time
from dataclasses import dataclass, field, asdict
import requests
from src.security.validation import normalize_doi

UA = "ResearchPilotAI/1.0 (academic research tool; open-access metadata only)"
_last_call: dict[str, float] = {}


@dataclass
class Paper:
    title: str
    authors: list[str] = field(default_factory=list)
    year: int | None = None
    abstract: str = ""
    doi: str | None = None
    url: str | None = None
    pdf_url: str | None = None          # only set when the source says it is openly accessible
    source: str = ""
    venue: str = ""
    citations: int | None = None
    source_id: str = ""
    score: float = 0.0
    tags: list[str] = field(default_factory=list)
    pdf_path: str | None = None
    status: str = "metadata-only"       # metadata-only | downloaded | uploaded | unavailable

    @property
    def paper_id(self) -> str:
        key = normalize_doi(self.doi) or norm_title(self.title)
        return hashlib.sha1(key.encode()).hexdigest()[:12]

    def to_dict(self) -> dict:
        d = asdict(self); d["paper_id"] = self.paper_id; return d

    @classmethod
    def from_dict(cls, d: dict) -> "Paper":
        d = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(**d)


def norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def http_get(url: str, params=None, timeout=20, delay=0.5, min_interval_key: str | None = None) -> requests.Response:
    key = min_interval_key or url.split("/")[2]
    wait = delay - (time.time() - _last_call.get(key, 0))
    if wait > 0: time.sleep(wait)
    _last_call[key] = time.time()
    r = requests.get(url, params=params, headers={"User-Agent": UA}, timeout=timeout)
    r.raise_for_status()
    return r


def _title_sim(a: str, b: str) -> float:
    sa, sb = set(norm_title(a).split()), set(norm_title(b).split())
    return len(sa & sb) / max(1, len(sa | sb))


def deduplicate(papers: list[Paper], threshold: float = 0.9) -> tuple[list[Paper], list[tuple[str, str]]]:
    """Merge duplicates by DOI or near-identical title. Keeps the richest record. Returns (unique, merged_pairs)."""
    kept: list[Paper] = []; merged = []
    for p in papers:
        dup = None
        for k in kept:
            if (normalize_doi(p.doi) and normalize_doi(p.doi) == normalize_doi(k.doi)) or _title_sim(p.title, k.title) >= threshold:
                dup = k; break
        if dup is None:
            kept.append(p); continue
        merged.append((p.title, dup.title))
        for f in ("abstract", "doi", "url", "pdf_url", "venue", "year", "citations"):
            if not getattr(dup, f) and getattr(p, f): setattr(dup, f, getattr(p, f))
        if len(p.authors) > len(dup.authors): dup.authors = p.authors
        dup.source = ",".join(sorted(set(dup.source.split(",")) | set(p.source.split(","))))
    return kept, merged


def rank(papers: list[Paper], query: str, embed=None) -> list[Paper]:
    """Relevance = lexical overlap of query with title+abstract (+ embedding cosine if provided), small recency/citation prior."""
    q = set(norm_title(query).split())
    for p in papers:
        text = set(norm_title(p.title + " " + p.abstract).split())
        lex = len(q & text) / max(1, len(q))
        title_bonus = 0.5 * len(q & set(norm_title(p.title).split())) / max(1, len(q))
        sem = 0.0
        if embed is not None:
            v = embed.embed([query, p.title + ". " + p.abstract[:600]])
            sem = float(v[0] @ v[1])
        cit = min(1.0, (p.citations or 0) / 500) * 0.1
        p.score = round(lex + title_bonus + sem + cit, 4)
    return sorted(papers, key=lambda p: p.score, reverse=True)
