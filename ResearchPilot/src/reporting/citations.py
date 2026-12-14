"""IEEE and APA reference formatting, built only from stored metadata (never invented)."""
from __future__ import annotations


def _split(name: str):
    parts = name.replace(",", " ").split()
    return (parts[-1], parts[:-1]) if parts else ("", [])


def _ieee_author(n):
    last, firsts = _split(n)
    return " ".join(f"{f[0]}." for f in firsts if f) + (" " if firsts else "") + last


def _apa_author(n):
    last, firsts = _split(n)
    return f"{last}, " + " ".join(f"{f[0]}." for f in firsts if f) if firsts else last


def format_reference(p: dict, n: int, style: str = "IEEE") -> str:
    authors, title, year = p.get("authors") or [], (p.get("title") or "").rstrip("."), p.get("year") or "n.d."
    venue, doi, url = p.get("venue") or "", p.get("doi"), p.get("url")
    link = f"https://doi.org/{doi}" if doi else (url or "")
    if style.upper() == "APA":
        if not authors: a = title; head = f"{a}. ({year})."; body = ""
        else:
            fa = [_apa_author(x) for x in authors[:20]]
            a = fa[0] if len(fa) == 1 else ", ".join(fa[:-1]) + ", & " + fa[-1]
            head, body = f"{a} ({year}).", f" {title}."
        return f"{head}{body}" + (f" {venue}." if venue else "") + (f" {link}" if link else "")
    a = "Anon." if not authors else (_ieee_author(authors[0]) if len(authors) == 1 else
        (", ".join(_ieee_author(x) for x in authors[:-1]) + ", and " + _ieee_author(authors[-1])) if len(authors) <= 6
        else _ieee_author(authors[0]) + " et al.")
    return f"[{n}] {a}, \"{title},\"" + (f" {venue}," if venue else "") + f" {year}." + (f" {link}" if link else "")


def reference_list(papers: list[dict], style: str = "IEEE") -> list[str]:
    if style.upper() == "APA":
        items = sorted(((format_reference(p, i, "APA"), i) for i, p in enumerate(papers, 1)), key=lambda x: x[0].lower())
        return [f"[{i}] {t}" for t, i in items]
    return [format_reference(p, i, "IEEE") for i, p in enumerate(papers, 1)]


def validate_reference(p: dict) -> list[str]:
    """Integrity check used by evaluation: a reference must have a title and a year or DOI."""
    issues = []
    if not (p.get("title") or "").strip(): issues.append("missing title")
    if not (p.get("year") or p.get("doi")): issues.append("missing year and DOI")
    if not (p.get("authors")): issues.append("missing authors")
    return issues
