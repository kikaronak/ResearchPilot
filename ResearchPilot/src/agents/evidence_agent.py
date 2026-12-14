"""Agent 6 - Evidence Verification. Verifies extracted claims AND the final report's citations."""
from __future__ import annotations
import re
from src.agents.paper_analysis_agent import quote_in_pages, norm, FIELDS

NUM_RX = re.compile(r"\d+(?:\.\d+)?")
STOP = set("the a an of and in to for on with is are was were by from as at that this it be we our using based which these those has have had can may".split())
TOK = lambda s: {w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP and len(w) > 2}
CITE_RX = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
HEDGES = re.compile(r"\b(may|might|could|suggests?|hypothes\w+|possibly|potential(ly)?)\b", re.I)


def _paper_pages(ctx, pid):
    d = ctx.library.papers.get(pid, {})
    if d.get("pdf_path"):
        try: return ctx.processor.pages_for(pid)
        except Exception: pass
    return [{"page": "abstract", "text": d.get("abstract", "")}] if d.get("abstract") else []


def verify_claims(state, ctx) -> list[dict]:
    claims, cid = [], 0
    for pid in state["selected"]:
        a = state["analyses"].get(pid)
        if not a: continue
        pages = _paper_pages(ctx, pid)
        for f in FIELDS:
            for it in a["fields"].get(f, []):
                cid += 1
                page = quote_in_pages(it["quote"], pages) if it.get("quote") else None
                text_nums = set(NUM_RX.findall(it["text"]))
                src_nums = set(NUM_RX.findall(it["quote"]))
                invented = text_nums - src_nums
                status = ("verified" if page is not None and not invented else
                          "unsupported" if page is None else "unsupported-numbers")
                claims.append({"id": cid, "paper_id": pid, "ref": state["selected"].index(pid) + 1, "field": f, "claim": it["text"],
                               "excerpt": it["quote"], "page": page, "status": status,
                               "kind": "hypothesis" if HEDGES.search(it["text"]) and f == "future_scope" else "reported-finding",
                               "note": "" if status == "verified" else
                               ("Quote not found in source text" if page is None else f"Numbers not present in quote: {sorted(invented)}")})
    # conflicts: attach divergent findings
    for dv in state.get("comparison", {}).get("divergent_findings", []):
        claims.append({"id": len(claims) + 1, "paper_id": None, "ref": [v["ref"] for v in dv["values"]], "field": "conflict",
                       "claim": f"Divergent {dv['metric']} on {dv['dataset']} (spread {dv['spread']})", "excerpt": " | ".join(v["quote"] for v in dv["values"]),
                       "page": None, "status": "conflicting", "kind": "conflict", "note": dv["note"]})
    return claims


def verify_report(state, ctx, report: dict) -> dict:
    """Check each report sentence: citation exists, cited paper supports it, numbers appear in the source."""
    sel = state["selected"]
    corpora = {}
    for pid in sel:
        pages = _paper_pages(ctx, pid)
        corpora[pid] = [s for pg in pages for s in re.split(r"(?<=[.!?])\s+", pg["text"])]
    results = []
    for sec, text in report["sections"].items():
        if sec in ("References", "Research Gaps"): continue
        for sent in [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\[])", text) if len(s.strip()) > 30]:
            cites = [int(n) for g in CITE_RX.findall(sent) for n in re.split(r"\s*,\s*", g)]
            plain = CITE_RX.sub("", sent)
            if not cites:
                status = "hypothesis" if HEDGES.search(plain) else "missing-citation"
                results.append({"section": sec, "sentence": sent, "refs": [], "status": status, "best_support": None}); continue
            bad = [c for c in cites if c < 1 or c > len(sel)]
            if bad:
                results.append({"section": sec, "sentence": sent, "refs": cites, "status": "invalid-reference", "best_support": None}); continue
            best, best_s = 0.0, None
            for c in cites:
                for s in corpora.get(sel[c - 1], []):
                    t, q = TOK(s), TOK(plain)
                    sc = len(t & q) / max(1, len(q))
                    if sc > best: best, best_s = sc, s
            nums_ok = set(NUM_RX.findall(plain)) <= set(NUM_RX.findall(" ".join(" ".join(corpora.get(sel[c - 1], [])) for c in cites)))
            status = "supported" if best >= 0.5 and nums_ok else "unsupported"
            results.append({"section": sec, "sentence": sent, "refs": cites, "status": status, "support_score": round(best, 2),
                            "best_support": best_s, "numbers_in_source": nums_ok})
    counts = {}
    for r in results: counts[r["status"]] = counts.get(r["status"], 0) + 1
    checked = len(results)
    return {"results": results, "counts": counts, "checked": checked,
            "unsupported_rate": round((counts.get("unsupported", 0) + counts.get("invalid-reference", 0)) / checked, 3) if checked else 0.0}


def run(state, ctx):
    ctx.emit(state, "Evidence Verification", "Verifying extracted claims against source text")
    claims = verify_claims(state, ctx)
    ver = sum(c["status"] == "verified" for c in claims)
    ctx.emit(state, "Evidence Verification", f"{ver}/{len(claims)} claims verified verbatim", "done")
    return {"claims": claims}
