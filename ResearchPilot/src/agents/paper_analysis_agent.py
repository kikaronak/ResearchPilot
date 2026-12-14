"""Agent 4 - Paper Understanding. Every extracted statement carries a quote + page; quotes are machine-verified."""
from __future__ import annotations
import re
from src.security.prompt_protection import sanitize_untrusted, scan_for_injection

FIELDS = ["objective", "problem", "methodology", "dataset", "algorithms", "experimental_setup", "metrics",
          "results", "limitations", "future_scope", "contributions"]
FIELD_QUERIES = {
    "objective": "this paper aims to propose investigate objective", "problem": "problem challenge existing methods fail",
    "methodology": "method approach architecture pipeline framework", "dataset": "dataset corpus benchmark samples images",
    "algorithms": "model algorithm network classifier", "experimental_setup": "experimental setup epochs learning rate batch size split",
    "metrics": "evaluation metrics accuracy precision recall F1", "results": "results achieved accuracy outperform",
    "limitations": "limitations however restricted fails does not generalize", "future_scope": "future work research directions",
    "contributions": "contributions novel we show"}

INSTR = ("You extract structured information from a research paper. Output JSON: {\"fields\": {<field>: [{\"text\": "
         "short paraphrase or the sentence, \"quote\": an EXACT contiguous quote copied from the provided pages, "
         "\"page\": page number of that quote}]}} for fields: " + ", ".join(FIELDS) + ". Use only the provided text. "
         "Never invent numbers. If a field is not stated, return an empty list for it. At most 3 items per field.")


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9%.]+", " ", (s or "").lower()).strip()


def quote_in_pages(quote: str, pages: list[dict]) -> int | str | None:
    """Return the page where `quote` occurs (normalised exact containment), else None."""
    q = norm(quote)
    if len(q) < 12: return None
    for pg in pages:
        if q in norm(pg["text"]): return pg["page"]
    return None


def _select_pages(ctx, pid: str, pages: list[dict], budget=7000) -> list[dict]:
    if sum(len(p["text"]) for p in pages) <= budget: return pages
    keep: dict[int, str] = {}
    for f in FIELDS:
        for h in ctx.retriever.search(FIELD_QUERIES[f], k=2, paper_ids={pid}):
            keep.setdefault(h["page"], "")
            if h["text"] not in keep[h["page"]]: keep[h["page"]] += h["text"] + "\n"
    out, total = [], 0
    for pg in sorted(keep):
        t = keep[pg]
        if total + len(t) > budget: break
        out.append({"page": pg, "text": t}); total += len(t)
    return out


def analyze_one(ctx, pid: str) -> dict:
    d = ctx.library.papers[pid]
    level, pages = "abstract-only", []
    if d.get("pdf_path"):
        try:
            pages = ctx.processor.pages_for(pid); level = "full-text"
        except Exception:
            pages = []
    if not pages:
        pages = [{"page": "abstract", "text": d.get("abstract", "")}] if d.get("abstract") else []
        level = "abstract-only"
    full_pages = pages
    if not pages:
        return {"paper_id": pid, "title": d["title"], "level": "no-content", "fields": {f: [] for f in FIELDS}, "flags": []}
    flags = [pg["page"] for pg in pages if scan_for_injection(pg["text"])]
    use = _select_pages(ctx, pid, pages) if level == "full-text" else pages
    payload = {"title": d["title"], "pages": [{"page": p["page"], "text": sanitize_untrusted(p["text"], 8000)} for p in use]}
    raw = ctx.llm.json("analyze_paper", INSTR, payload).get("fields", {})
    fields = {}
    for f in FIELDS:
        items = []
        for it in (raw.get(f) or [])[:3]:
            if not isinstance(it, dict): continue
            quote = str(it.get("quote", "")).strip()
            page = quote_in_pages(quote, full_pages)           # authoritative page = where the quote REALLY is
            items.append({"text": str(it.get("text") or quote).strip(), "quote": quote,
                          "page": page if page is not None else it.get("page"),
                          "verified": page is not None})
        fields[f] = items
    return {"paper_id": pid, "title": d["title"], "level": level, "fields": fields, "flags": flags}


def run(state, ctx):
    analyses = {}
    ids = state["selected"]
    for i, pid in enumerate(ids, 1):
        ctx.check()
        ctx.emit(state, "Paper Understanding", f"({i}/{len(ids)}) {ctx.library.papers[pid]['title'][:70]}")
        try:
            analyses[pid] = analyze_one(ctx, pid)
        except Exception as e:
            analyses[pid] = {"paper_id": pid, "title": ctx.library.papers[pid]["title"], "level": "failed",
                             "error": f"{type(e).__name__}: {e}", "fields": {f: [] for f in FIELDS}, "flags": []}
    ok = sum(1 for a in analyses.values() if a["level"] in ("full-text", "abstract-only"))
    ctx.emit(state, "Paper Understanding", f"{ok}/{len(ids)} papers analysed", "done")
    return {"analyses": analyses}
