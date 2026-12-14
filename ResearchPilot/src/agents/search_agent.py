"""Agent 2 - Academic Search (OpenAlex, arXiv, Crossref)."""
from __future__ import annotations
from src.search import openalex, arxiv, crossref
from src.search.base import deduplicate, rank

DEFAULT = {"openalex": openalex.search, "arxiv": arxiv.search, "crossref": crossref.search}


def run(state, ctx):
    plan, errors, found = state["plan"], {}, []
    per = max(10, state["n_papers"] * 2)
    searchers = {**DEFAULT, **ctx.searchers}
    queries = plan["search_queries"][:3]
    for src in state.get("sources", ["openalex", "arxiv", "crossref"]):
        fn = searchers.get(src)
        if not fn: continue
        for q in queries:
            ctx.check()
            ctx.emit(state, "Academic Search", f"{src}: '{q}'")
            try:
                kw = dict(year_from=state.get("year_from"), year_to=state.get("year_to"), limit=per // len(queries) + 5,
                          timeout=ctx.cfg["request_timeout"])
                if src in ("openalex", "crossref"): kw["email"] = ctx.cfg.get("contact_email", "")
                found += fn(q, **kw)
            except Exception as e:           # network/rate-limit/parse errors must not kill the run
                errors[src] = f"{type(e).__name__}: {e}"
                break
    uniq, merged = deduplicate(found)
    ranked = rank(uniq, state["topic"], ctx.embedder)[: state["n_papers"]]
    for p in ranked:
        ctx.library.upsert(p)
    ctx.emit(state, "Academic Search", f"{len(found)} records -> {len(uniq)} unique ({len(merged)} duplicates merged) "
             f"-> top {len(ranked)}" + (f"; source errors: {list(errors)}" if errors else ""), "done")
    return {"candidates": [p.to_dict() for p in ranked], "selected": [p.paper_id for p in ranked],
            "source_errors": errors, "stats": {**state.get("stats", {}), "records_found": len(found),
                                               "duplicates_merged": len(merged)}}
