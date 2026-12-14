"""Agent 7 - Research Gaps. Literature-linked gaps must cite real papers; otherwise they are labelled hypotheses."""
from __future__ import annotations

INSTR = ("From the listed limitations and future-work statements, propose research gaps. Output JSON "
         "{\"gaps\": [{\"title\", \"description\", \"why_it_matters\", \"refs\": [reference numbers from the input], "
         "\"research_question\", \"approach\"}]}. Use ONLY the given reference numbers. Do not invent papers.")


def run(state, ctx):
    sel, ana, comp = state["selected"], state["analyses"], state["comparison"]
    lims = []
    for n, pid in enumerate(sel, 1):
        for f in ("limitations", "future_scope"):
            for it in ana.get(pid, {}).get("fields", {}).get(f, []):
                if it.get("verified"): lims.append({"ref": n, "kind": f, "text": it["quote"], "page": it["page"]})
    gaps = []
    if lims:
        raw = ctx.llm.json("gaps", INSTR, {"topic": state["topic"], "limitations": lims[:25]}).get("gaps", [])
        for g in raw[:8]:
            refs = sorted({int(r) for r in (g.get("refs") or []) if str(r).isdigit() and 1 <= int(r) <= len(sel)})
            gaps.append({"title": str(g.get("title", "Untitled gap")), "description": str(g.get("description", "")),
                         "why_it_matters": str(g.get("why_it_matters", "")), "research_question": str(g.get("research_question", "")),
                         "approach": str(g.get("approach", "")), "refs": refs,
                         "type": "literature-supported" if refs else "analytical-hypothesis",
                         "evidence": [l for l in lims if l["ref"] in refs][:3]})
    # programmatic, clearly-labelled analytical hypotheses from the comparison matrix
    rows = comp["matrix"]
    ds_all = [r["datasets"] for r in rows if r["datasets"]]
    if rows and len(ds_all) >= 2 and not comp["common_datasets"]:
        gaps.append({"title": "No shared benchmark across the reviewed papers",
                     "description": "No dataset name appears in two or more of the analysed papers, so reported results are not directly comparable.",
                     "why_it_matters": "Without a common benchmark, performance claims cannot be ranked fairly.",
                     "research_question": f"How do the main methods for {state['topic']} perform on one common benchmark?",
                     "approach": "Re-run the compared methods under one protocol.", "refs": [], "type": "analytical-hypothesis", "evidence": []})
    if comp["divergent_findings"]:
        d = comp["divergent_findings"][0]
        gaps.append({"title": f"Inconsistent {d['metric']} on {d['dataset']}", "description": d["note"],
                     "why_it_matters": "Divergent numbers on the same benchmark suggest unreported differences in protocol.",
                     "research_question": "Which experimental differences explain the spread?", "approach": "Controlled replication.",
                     "refs": sorted({v["ref"] for v in d["values"]}), "type": "literature-supported",
                     "evidence": [{"ref": v["ref"], "text": v["quote"], "page": v["page"], "kind": "results"} for v in d["values"][:3]]})
    ctx.emit(state, "Research Gap", f"{len(gaps)} gap(s): {sum(g['type']=='literature-supported' for g in gaps)} literature-supported", "done")
    return {"gaps": gaps}
