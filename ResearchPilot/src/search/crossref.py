from __future__ import annotations
import re
from src.search.base import Paper, http_get
from src.security.validation import normalize_doi

URL = "https://api.crossref.org/works"


def parse(data: dict) -> list[Paper]:
    out = []
    for it in data.get("message", {}).get("items", []):
        title = (it.get("title") or [""])[0]
        issued = (it.get("issued") or {}).get("date-parts") or [[None]]
        abstract = re.sub(r"<[^>]+>", " ", it.get("abstract", "") or "")
        out.append(Paper(
            title=re.sub(r"\s+", " ", title).strip(),
            authors=[f"{a.get('given','')} {a.get('family','')}".strip() for a in it.get("author", [])],
            year=issued[0][0], abstract=re.sub(r"\s+", " ", abstract).strip(), doi=normalize_doi(it.get("DOI")),
            url=it.get("URL"), pdf_url=None,        # Crossref does not state open-access status reliably -> no download attempt
            source="crossref", venue=((it.get("container-title") or [""])[0]),
            citations=it.get("is-referenced-by-count"), source_id=it.get("DOI", "")))
    return [p for p in out if p.title]


def search(query: str, year_from=None, year_to=None, limit=20, email="", timeout=20, delay=0.5) -> list[Paper]:
    flt = []
    if year_from: flt.append(f"from-pub-date:{year_from}")
    if year_to: flt.append(f"until-pub-date:{year_to}")
    params = {"query.bibliographic": query, "rows": min(limit, 50), "filter": ",".join(flt) or None}
    if email: params["mailto"] = email
    params = {k: v for k, v in params.items() if v}
    return parse(http_get(URL, params, timeout, delay).json())
