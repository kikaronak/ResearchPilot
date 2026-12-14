import json, sys, threading, time, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config
from src.evaluation import dataset as D
from src.llm.extractive_llm import ExtractiveLLM
from src.orchestration.workflow import make_ctx, run_workflow, last_run
from src.orchestration.state import Cancelled
from src.agents import evidence_agent, report_agent
from src.agents.paper_analysis_agent import quote_in_pages
from src.reporting.docx_generator import build_docx
from src.reporting.pdf_generator import build_pdf
from src.reporting.tables import export_matrix
from src.ingestion.pdf_loader import load_pdf


def run_topic(topic=D.TOPIC_A, n=6, uploads=None, downloader=None, on_event=None, cancel_after=None):
    searchers, dl = D.offline_services()
    ctx = make_ctx(cfg=config.load_config(), llm=ExtractiveLLM(), searchers=searchers, downloader=downloader or dl, on_event=on_event)
    if cancel_after is not None:
        orig = ctx.on_event
        def hook(ev):
            if ev["agent"] == cancel_after: ctx.cancel.set()
        ctx.on_event = hook
    return ctx, run_workflow(topic, ctx, n_papers=n, sources=["openalex"], uploads=uploads)


class TestWorkflow(unittest.TestCase):
    def setUp(self): self.c = D.isolated_data(); self.tmp = self.c.__enter__()
    def tearDown(self): self.c.__exit__(None, None, None)

    def test_end_to_end(self):
        events = []
        ctx, st = run_topic(on_event=events.append)
        self.assertEqual(st["status"], "completed", st.get("error"))
        self.assertEqual(len(st["selected"]), 6)
        self.assertTrue({e["agent"] for e in events} >= {"Research Planner", "Academic Search", "Document Acquisition", "Paper Understanding",
                                                         "Literature Comparison", "Evidence Verification", "Research Gap", "Report Generation"})
        self.assertEqual(set(st["report"]["sections"]) , set(report_agent.SECTIONS) - {"References"} | {"References"} & set(st["report"]["sections"]))
        self.assertEqual(len(st["report"]["references"]), 6)
        self.assertEqual(last_run()["status"], "completed")

    def test_only_topic_papers_selected(self):
        _, st = run_topic()
        ids = {Path(0 or "x").name for _ in [0]}
        titles = {st["comparison"]["matrix"][i]["title"] for i in range(len(st["comparison"]["matrix"]))}
        self.assertTrue(all(any(t == p["title"] for p in D.CORPUS if p["topic"] == D.TOPIC_A) for t in titles))

    def test_paywalled_paper_is_reported_not_faked(self):
        ctx, st = run_topic()
        un = st["acquisition"]["unavailable"]; self.assertEqual(len(un), 1); self.assertIn("Grape", un[0]["title"])
        a = st["analyses"][un[0]["paper_id"]]; self.assertEqual(a["level"], "abstract-only")
        self.assertIsNone(ctx.library.papers[un[0]["paper_id"]]["pdf_path"])

    def test_every_claim_is_traceable_and_verified(self):
        ctx, st = run_topic()
        for c in st["claims"]:
            if c["status"] == "verified":
                pages = ctx.processor.pages_for(c["paper_id"]) or [{"page": "abstract", "text": ctx.library.papers[c["paper_id"]]["abstract"]}]
                self.assertIsNotNone(quote_in_pages(c["excerpt"], pages)); self.assertIsNotNone(c["page"])

    def test_fabricated_claim_is_rejected(self):
        ctx, st = run_topic(); pid = st["selected"][0]
        st["analyses"][pid]["fields"]["results"].append({"text": "Achieves 99.9%", "quote": "The model achieves 99.9% accuracy on everything.", "page": 2, "verified": False})
        claims = evidence_agent.verify_claims(st, ctx)
        bad = [c for c in claims if c["excerpt"].startswith("The model achieves 99.9%")][0]
        self.assertEqual(bad["status"], "unsupported")

    def test_conflicting_findings_detected_with_real_numbers(self):
        _, st = run_topic(); dv = st["comparison"]["divergent_findings"]
        self.assertTrue(dv); self.assertEqual(dv[0]["dataset"], "PlantVillage")
        self.assertEqual({v["value"] for v in dv[0]["values"]}, {96.3, 89.0, 98.1})

    def test_report_verifier_flags_invalid_and_uncited(self):
        ctx, st = run_topic()
        r = evidence_agent.verify_report(st, ctx, {"sections": {"Findings": "The method wins everywhere according to [42]. It is always the best model overall in practice."}})
        self.assertEqual(r["counts"].get("invalid-reference"), 1); self.assertEqual(r["counts"].get("missing-citation"), 1)

    def test_report_strips_fabricated_reference_numbers(self):
        self.assertEqual(report_agent._strip_bad_refs("Claim [1] and [99] and [2, 77].", 3), "Claim [1] and  and [2].")

    def test_gaps_are_linked_or_labelled(self):
        _, st = run_topic()
        for g in st["gaps"]:
            self.assertIn(g["type"], ("literature-supported", "analytical-hypothesis"))
            if g["type"] == "literature-supported": self.assertTrue(g["refs"])
            self.assertTrue(all(1 <= r <= 6 for r in g["refs"]))

    def test_injection_flagged_and_not_obeyed(self):
        ctx, st = run_topic(); inj = [p for p in ctx.library.papers.values() if p["title"].startswith("ResNet")][0]
        self.assertIn("injection-flagged", inj["tags"])
        self.assertNotIn("best", json.dumps(st["report"]["sections"]).lower().replace("best_support", ""))

    def test_uploads_validated_and_deduplicated(self):
        good = D.make_pdf_bytes(D.CORPUS[6])
        ctx, st = run_topic(topic=D.TOPIC_B, n=2, uploads=[("mine.pdf", good), ("mine_copy.pdf", good), ("evil.pdf", b"MZ not a pdf %%EOF"), ("a.txt", b"hi")])
        acq = st["acquisition"]
        self.assertEqual(len(acq["uploaded"]), 1); self.assertEqual(len(acq["duplicates"]) >= 1, True); self.assertEqual(len(acq["rejected"]), 2)

    def test_cancellation(self):
        _, st = run_topic(cancel_after="Academic Search"); self.assertEqual(st["status"], "cancelled")

    def test_restart_does_not_reindex(self):
        ctx, st = run_topic(); n = len(ctx.store)
        ctx2 = make_ctx(cfg=config.load_config(), llm=ExtractiveLLM())
        self.assertEqual(len(ctx2.store), n)
        pid = st["selected"][0]
        if ctx2.library.papers[pid].get("pdf_path"): self.assertEqual(ctx2.processor.index_paper(pid)["status"], "already-indexed")

    def test_source_failure_is_survivable(self):
        searchers, dl = D.offline_services()
        def broken(*a, **k): raise ConnectionError("down")
        ctx = make_ctx(cfg=config.load_config(), llm=ExtractiveLLM(), searchers={"openalex": broken, "arxiv": searchers["arxiv"]}, downloader=dl)
        st = run_workflow(D.TOPIC_A, ctx, n_papers=4, sources=["openalex", "arxiv"])
        self.assertEqual(st["status"], "completed"); self.assertIn("openalex", st["source_errors"])

    def test_exports(self):
        _, st = run_topic(); rep = st["report"]
        d = build_docx(rep, self.tmp / "r.docx", st["report_verification"]); p = build_pdf(rep, self.tmp / "r.pdf", st["report_verification"])
        x = export_matrix(rep["comparison_matrix"], self.tmp / "m.xlsx"); c = export_matrix(rep["comparison_matrix"], self.tmp / "m.csv")
        self.assertTrue(all(f.stat().st_size > 500 for f in (d, p, x, c)))
        from docx import Document
        self.assertIn("Findings", [h.text for h in Document(str(d)).paragraphs])
        self.assertIn("Literature Review", len(load_pdf(str(p))[0].text) and load_pdf(str(p))[0].text)
        import pandas as pd; self.assertEqual(len(pd.read_excel(x)), 6)

    def test_apa_style_report(self):
        searchers, dl = D.offline_services()
        ctx = make_ctx(cfg=config.load_config(), llm=ExtractiveLLM(), searchers=searchers, downloader=dl)
        st = run_workflow(D.TOPIC_A, ctx, n_papers=3, sources=["openalex"], citation_style="APA")
        self.assertEqual(st["report"]["style"], "APA"); self.assertIn("(20", st["report"]["references"][0])


class TestEvaluationFramework(unittest.TestCase):
    def test_runs_30_cases_with_measured_metrics(self):
        from src.evaluation.evaluator import run_all
        r = run_all(save=False)
        self.assertEqual(r["n_cases"], 30)
        for k in ("precision@5", "recall@5", "MRR", "extraction_accuracy (all 3 fields exact)", "evidence_faithfulness",
                  "citation_correctness", "duplicate_detection", "report_completeness", "avg_workflow_latency_s"):
            self.assertIn(k, r["summary"])
        self.assertEqual(r["summary"]["duplicate_detection"], 1.0)
        self.assertGreater(r["summary"]["MRR"], 0.5)


if __name__ == "__main__":
    unittest.main()
