"""Agent 8 - Report Generation. LLM writes prose from verified facts only; references are rebuilt from metadata."""
from __future__ import annotations
import re
from src.reporting.citations import reference_list

SECTIONS = ["Executive Summary", "Introduction", "Research Background", "Literature Review", "Methodology Comparison",
            "Findings", "Research Gaps", "Limitations", "Future Research Directions", "Conclusion", "References"]
CITE_RX = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")

INSTR = ("Write one section of a literature review in formal academic prose. Use ONLY the supplied facts. "
         "Cite each fact with its reference number in square brackets, e.g. [2]. Do not add facts, numbers, or references "
         "that are not supplied. If facts are insufficient, say the evidence is insufficient. Output JSON {\"text\": \"...\"}.")


def _facts(state, ctx, fields, per=2, only_verified=True):
    out = []
    for n, pid in enumerate(state["selected"], 1):
        a = state["analyses"].get(pid)
        if not a: continue
        for f in fields:
            for it in a["fields"].get(f, [])[:per]:
                if it.get("verified") or not only_verified:
                    out.append({"ref": n, "text": it["quote"], "field": f, "page": it["page"]})
    return out


def _strip_bad_refs(text, n_refs):
    def fix(m):
        keep = [x for x in re.split(r"\s*,\s*", m.group(1)) if 1 <= int(x) <= n_refs]
        return f"[{', '.join(keep)}]" if keep else ""
    return CITE_RX.sub(fix, text)


def run(state, ctx, sections: list[str] | None = None, style: str | None = None):
    style = style or state.get("citation_style", "IEEE")
    wanted = [s for s in SECTIONS if not sections or s in sections or s == "References"]
    sel, comp, plan = state["selected"], state["comparison"], state["plan"]
    n = len(sel)
    lev = [state["analyses"][p]["level"] for p in sel if p in state["analyses"]]
    meta = f"{n} papers were analysed ({lev.count('full-text')} full text, {lev.count('abstract-only')} abstract-only)."
    catalog = {
        "Executive Summary": [{"text": meta}] + _facts(state, ctx, ["results"], 1)[:4],
        "Introduction": [{"text": plan["objective"]}] + [{"text": q} for q in plan["research_questions"]],
        "Research Background": _facts(state, ctx, ["problem", "contributions"], 1),
        "Literature Review": _facts(state, ctx, ["objective", "methodology"], 1),
        "Methodology Comparison": _facts(state, ctx, ["algorithms", "dataset", "metrics"], 1) +
            ([{"text": "Datasets appearing in several papers: " + ", ".join(f"{k} ({c} papers)" for k, c in comp["common_datasets"])}] if comp["common_datasets"] else []),
        "Findings": _facts(state, ctx, ["results"], 2) +
            [{"text": f"Divergent {d['metric']} values on {d['dataset']} (spread {d['spread']}) were reported in references {sorted({v['ref'] for v in d['values']})}; "
                      "these may stem from different experimental settings."} for d in comp["divergent_findings"]],
        "Limitations": _facts(state, ctx, ["limitations"], 1),
        "Future Research Directions": _facts(state, ctx, ["future_scope"], 1) +
            [{"text": g["research_question"]} for g in state.get("gaps", []) if g.get("research_question")][:4],
        "Conclusion": [{"text": meta}] + _facts(state, ctx, ["contributions"], 1)[:3],
    }
    out = {}
    for sec in wanted:
        ctx.check()
        if sec == "References": continue
        if sec == "Research Gaps":
            gaps = state.get("gaps", [])
            out[sec] = "\n".join(
                f"{i}. {g['title']} ({'supported by ' + ', '.join(f'[{r}]' for r in g['refs']) if g['refs'] else 'analytical hypothesis - not stated in the literature'}): "
                f"{g['description']} Why it matters: {g['why_it_matters']}" for i, g in enumerate(gaps, 1)) or "No research gaps could be identified from the available evidence."
            continue
        facts = catalog.get(sec, [])
        ctx.emit(state, "Report Generation", f"Writing: {sec}")
        if not facts:
            out[sec] = "The collected evidence is insufficient to write this section."; continue
        text = ctx.llm.json("section", INSTR + f" Section: {sec}.", {"section": sec, "facts": facts}).get("text", "")
        out[sec] = _strip_bad_refs(str(text), n)
    papers = [ctx.library.papers[p] for p in sel]
    refs = reference_list(papers, style)
    if "References" in wanted: out["References"] = "\n".join(refs)
    report = {"title": f"Literature Review: {state['topic']}", "style": style, "sections": out, "references": refs,
              "papers": papers, "comparison_matrix": comp["matrix"]}
    ctx.emit(state, "Report Generation", f"{len(out)} sections, {len(refs)} references (built from stored metadata only)", "done")
    return {"report": report}
