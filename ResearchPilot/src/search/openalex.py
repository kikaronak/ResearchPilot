from __future__ import annotations
from src.search.base import Paper, http_get
from src.security.validation import normalize_doi

URL = "https://api.openalex.org/works"


def _abstract(inv: dict | None) -> str:
    if not inv: return ""
    pos = {}
    for word, idxs in inv.items():
        for i in idxs: pos[i] = word
    return " ".join(pos[i] for i in sorted(pos))


def parse(data: dict) -> list[Paper]:
    out = []
    for w in data.get("results", []):
        oa = w.get("open_access") or {}
        loc = w.get("best_oa_location") or {}
        pdf = loc.get("pdf_url") if oa.get("is_oa") else None
        out.append(Paper(
            title=(w.get("display_name") or w.get("title") or "").strip(),
            authors=[a["author"]["display_name"] for a in w.get("authorships", []) if a.get("author")],
            year=w.get("publication_year"), abstract=_abstract(w.get("abstract_inverted_index")),
            doi=normalize_doi(w.get("doi")), url=w.get("doi") or w.get("id"), pdf_url=pdf, source="openalex",
            venue=((w.get("primary_location") or {}).get("source") or {}).get("display_name") or "",
            citations=w.get("cited_by_count"), source_id=w.get("id", "")))
    return [p for p in out if p.title]


def search(query: str, year_from=None, year_to=None, limit=20, email="", timeout=20, delay=0.5) -> list[Paper]:
    flt = ["has_abstract:true"]
    if year_from: flt.append(f"from_publication_date:{year_from}-01-01")
    if year_to: flt.append(f"to_publication_date:{year_to}-12-31")
    params = {"search": query, "filter": ",".join(flt), "per-page": min(limit, 50)}
    if email: params["mailto"] = email
    return parse(http_get(URL, params, timeout, delay).json())
