"""Runs 30 synthetic test cases against the REAL pipeline code and returns measured metrics."""
from __future__ import annotations
import json, time
from pathlib import Path
import config
from src.evaluation import dataset as D, metrics as M
from src.embeddings.embedding_manager import get_embedder
from src.search.base import Paper, rank, deduplicate
from src.agents.paper_analysis_agent import quote_in_pages
from src.agents.evidence_agent import verify_report
from src.reporting.citations import validate_reference
from src.orchestration.workflow import make_ctx, run_workflow
from src.llm.extractive_llm import ExtractiveLLM
from src.agents.report_agent import SECTIONS

QUERIES = {
    D.TOPIC_A: ["plant leaf disease detection with deep learning", "crop disease classification neural network",
                "detect diseases in tomato and grape leaves", "image based plant disease identification", "leaf disease recognition CNN transformer"],
    D.TOPIC_B: ["sentiment analysis for low-resource african languages", "opinion mining Amharic Swahili Yoruba",
                "tweet sentiment classification African languages", "BERT sentiment low resource language", "cross-lingual sentiment transfer Africa"],
}
K = 5


def _papers():
    return [Paper(title=r["title"], authors=r["authors"], year=r["year"], abstract=r["abstract"], doi=r["doi"]) for r in D.catalog_records()], \
           {Paper(title=r["title"], doi=r["doi"]).paper_id: r["id"] for r in D.catalog_records()}


def eval_retrieval(embedder) -> tuple[list[dict], dict]:
    cases = []
    for topic, qs in QUERIES.items():
        for q in qs:
            papers, idmap = _papers()
            ranked = [idmap[p.paper_id] for p in rank(papers, q, embedder)]
            rel = D.relevant_ids(topic)
            cases.append({"case": f"retrieval: {q}", "p@5": M.precision_at_k(ranked, rel, K), "r@5": M.recall_at_k(ranked, rel, K),
                          "rr": M.reciprocal_rank(ranked, rel), "top5": ranked[:K]})
    return cases, {f"precision@{K}": M.mean(c["p@5"] for c in cases), f"recall@{K}": M.mean(c["r@5"] for c in cases),
                   "MRR": M.mean(c["rr"] for c in cases)}


def eval_workflows(llm):
    """Run the full pipeline on both topics; returns states + timing."""
    out = []
    for topic in (D.TOPIC_A, D.TOPIC_B):
        with D.isolated_data():
            s, d = D.offline_services()
            ctx = make_ctx(cfg=config.load_config(), llm=llm, searchers=s, downloader=d)
            t0 = time.time(); st = run_workflow(topic, ctx, n_papers=6, sources=["openalex"]); st["_latency"] = time.time() - t0
            st["_pages"] = {pid: ctx.processor.pages_for(pid) for pid in st.get("selected", []) if ctx.library.papers[pid].get("pdf_path")}
            st["_lib"] = dict(ctx.library.papers)
            out.append((topic, st))
    return out


def eval_extraction(runs):
    cases = []
    gt = {p["title"]: p for p in D.CORPUS}
    for topic, st in runs:
        for row in st["comparison"]["matrix"]:
            g = gt.get(row["title"])
            if not g or row["evidence_level"] != "full-text": continue
            ok_algo = g["algo"].lower() in row["algorithms"]
            ok_ds = g["dataset"] == row["datasets"]
            ok_acc = f"accuracy {g['accuracy']}" in row["reported_results"]
            cases.append({"case": f"extraction: {g['id']}", "algorithm": ok_algo, "dataset": ok_ds, "accuracy_value": ok_acc, "all": ok_algo and ok_ds and ok_acc})
    cases = cases[:6] if len(cases) > 6 else cases
    return cases, {"extraction_accuracy (all 3 fields exact)": M.accuracy(c["all"] for c in cases),
                   "field_algorithm": M.accuracy(c["algorithm"] for c in cases), "field_dataset": M.accuracy(c["dataset"] for c in cases),
                   "field_accuracy_value": M.accuracy(c["accuracy_value"] for c in cases)}


def eval_faithfulness(runs):
    """3 real verbatim quotes (must verify) + 2 fabricated claims (must be rejected)."""
    st = runs[0][1]; pages = list(st["_pages"].values())
    real = [pg for pg in pages[:3]]
    cases = []
    for i, pgs in enumerate(real):
        sent = [s.strip() + "." for s in pgs[1]["text"].replace("\n", " ").split(". ") if "accuracy of" in s][0]
        cases.append({"case": f"faithfulness: genuine quote #{i+1}", "expected": True, "got": quote_in_pages(sent, pgs) is not None})
    p = pages[0]
    cases.append({"case": "faithfulness: fabricated number", "expected": False,
                  "got": quote_in_pages("The model achieves an accuracy of 99.9% on the PlantVillage dataset.", p) is not None})
    cases.append({"case": "faithfulness: fabricated sentence", "expected": False,
                  "got": quote_in_pages("The authors prove that the method works on every crop species in the world.", p) is not None})
    return cases, {"evidence_faithfulness": M.accuracy(c["expected"] == c["got"] for c in cases)}


def eval_citations(runs):
    st = runs[0][1]; lib = st["_lib"]; sel = st["selected"]
    cases = []
    good = lib[sel[0]]; bad_meta = {"title": "", "authors": [], "year": None, "doi": None}
    cases.append({"case": "citation: complete reference valid", "expected": True, "got": not validate_reference(good)})
    cases.append({"case": "citation: empty reference rejected", "expected": False, "got": not validate_reference(bad_meta)})
    fake_report = {"sections": {"Findings": "The method reaches a state of the art accuracy on every benchmark [99].",
                                "Introduction": "This synthetic sentence cites a real reference about accuracy results on PlantVillage [1]."}}
    res = verify_report(st, type("C", (), {"library": type("L", (), {"papers": lib})(),
                         "processor": type("P", (), {"pages_for": staticmethod(lambda pid: st["_pages"].get(pid, []))})()})(), fake_report)
    status = {r["sentence"][:20]: r["status"] for r in res["results"]}
    cases.append({"case": "citation: out-of-range [99] flagged invalid", "expected": True,
                  "got": any(r["status"] == "invalid-reference" for r in res["results"])})
    cases.append({"case": "citation: uncited factual sentence flagged", "expected": True,
                  "got": any(r["status"] == "missing-citation" for r in verify_report(st, type("C", (), {"library": type("L", (), {"papers": lib})(), "processor": type("P", (), {"pages_for": staticmethod(lambda pid: st["_pages"].get(pid, []))})()})(),
                             {"sections": {"Findings": "Deep learning always outperforms every classical method on all datasets."}})["results"])})
    return cases, {"citation_correctness": M.accuracy(c["expected"] == c["got"] for c in cases)}


def eval_duplicates():
    a = Paper(title="Deep Learning for Plant Disease Detection", doi="10.1234/abc.1", year=2020)
    pairs = [("same DOI, different title text", a, Paper(title="A Totally Different Title", doi="https://doi.org/10.1234/ABC.1"), True),
             ("near-identical title, no DOI", Paper(title="Deep Learning for Plant Disease Detection!"), Paper(title="deep learning for plant disease detection"), True),
             ("different papers", a, Paper(title="Protein Folding with Attention Networks", doi="10.2345/zzz"), False)]
    cases = []
    for name, x, y, expected in pairs:
        _, merged = deduplicate([Paper.from_dict(x.to_dict()), Paper.from_dict(y.to_dict())])
        cases.append({"case": f"duplicate: {name}", "expected": expected, "got": bool(merged)})
    return cases, {"duplicate_detection": M.accuracy(c["expected"] == c["got"] for c in cases)}


def eval_reports(runs):
    cases = []
    for topic, st in runs:
        secs = st["report"]["sections"]
        complete = all(secs.get(s, "").strip() for s in SECTIONS)
        refs_ok = len(st["report"]["references"]) == len(st["selected"])
        cases.append({"case": f"report: {topic[:30]}", "complete": complete, "refs_match_papers": refs_ok,
                      "unsupported_rate": st["report_verification"]["unsupported_rate"], "latency_s": st["_latency"]})
    return cases, {"report_completeness": M.accuracy(c["complete"] and c["refs_match_papers"] for c in cases),
                   "unsupported_claim_rate (report sentences)": M.mean(c["unsupported_rate"] for c in cases),
                   "unsupported_claim_rate (extracted claims)": M.mean(
                       sum(c["status"].startswith("unsupported") for c in st["claims"]) / max(1, len(st["claims"])) for _, st in runs),
                   "avg_workflow_latency_s": M.mean(c["latency_s"] for c in cases)}


def run_all(llm=None, save=True) -> dict:
    llm = llm or ExtractiveLLM()
    emb = get_embedder(config.load_config()["embedding_model"])
    all_cases, summary = [], {}
    c, s = eval_retrieval(emb); all_cases += c; summary.update(s)
    runs = eval_workflows(llm)
    for fn, arg in ((eval_extraction, runs), (eval_faithfulness, runs), (eval_citations, runs), (eval_duplicates, None), (eval_reports, runs)):
        c, s = fn(arg) if arg is not None else fn(); all_cases += c; summary.update(s)
    result = {"n_cases": len(all_cases), "summary": {k: round(v, 4) for k, v in summary.items()}, "cases": all_cases,
              "llm": llm.name, "embedder": emb.backend, "data": "synthetic (fictional papers); see EVALUATION.md",
              "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")}
    if save: (config.DATA / "eval_results.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
    return result
