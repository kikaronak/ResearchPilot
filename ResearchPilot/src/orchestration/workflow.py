"""Run a full research workflow, persist the run summary, and expose real dashboard numbers."""
from __future__ import annotations
import json, threading, time, uuid
import config
from src.orchestration.graph import build_graph
from src.orchestration.state import Ctx, Cancelled
from src.agents import evidence_agent


def make_ctx(cfg=None, llm=None, searchers=None, downloader=None, on_event=None, embedder=None) -> Ctx:
    from src.embeddings.embedding_manager import get_embedder
    from src.retrieval.vector_store import VectorStore
    from src.retrieval.retriever import Retriever
    from src.ingestion.document_processor import Library, DocumentProcessor
    from src.llm.ollama_manager import get_llm
    cfg = cfg or config.load_config()
    emb = embedder or get_embedder(cfg["embedding_model"])
    store = VectorStore(config.VECTOR_DIR); lib = Library()
    return Ctx(cfg, llm or get_llm(cfg), lib, store, emb, Retriever(store, emb), DocumentProcessor(lib, store, emb, cfg),
               searchers or {}, downloader, on_event)


def compute_stats(state, t_total) -> dict:
    claims = state.get("claims", []); acq = state.get("acquisition", {}); ver = state.get("report_verification", {})
    return {"papers_discovered": len(state.get("candidates", [])),
            "papers_downloaded": len(acq.get("downloaded", [])) + len(acq.get("uploaded", [])),
            "papers_unavailable": len(acq.get("unavailable", [])),
            "papers_analysed": sum(1 for a in state.get("analyses", {}).values() if a["level"] in ("full-text", "abstract-only")),
            "research_questions": len(state.get("plan", {}).get("research_questions", [])),
            "claims_verified": sum(c["status"] == "verified" for c in claims),
            "claims_unsupported": sum(c["status"].startswith("unsupported") for c in claims),
            "claims_conflicting": sum(c["status"] == "conflicting" for c in claims),
            "gaps": len(state.get("gaps", [])), "report_unsupported_rate": ver.get("unsupported_rate"),
            "execution_seconds": round(t_total, 2), "agent_seconds": state.get("timings", {})}


def run_workflow(topic, ctx: Ctx, n_papers=10, year_from=None, year_to=None, sources=None, citation_style="IEEE", uploads=None) -> dict:
    state = {"topic": topic, "n_papers": n_papers, "year_from": year_from, "year_to": year_to,
             "sources": sources or ["openalex", "arxiv", "crossref"], "citation_style": citation_style,
             "uploads": uploads or [], "events": [], "timings": {}, "stats": {}}
    graph, engine = build_graph(ctx)
    t0 = time.time()
    try:
        state = {**state, **graph.invoke(state)}
        ctx.emit(state, "Evidence Verification", "Checking the report's citations", "running")
        state["report_verification"] = evidence_agent.verify_report(state, ctx, state["report"])
        ctx.emit(state, "Evidence Verification", f"Report check: {state['report_verification']['counts']}", "done")
        state["status"] = "completed"
    except Cancelled:
        state["status"] = "cancelled"
    except Exception as e:
        state["status"] = "failed"; state["error"] = f"{type(e).__name__}: {e}"
    state["engine"] = engine
    state["stats"] = compute_stats(state, time.time() - t0)
    save_run(state)
    return state


def save_run(state):
    runs = []
    if config.RUNS_FILE.exists():
        try: runs = json.loads(config.RUNS_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError: runs = []
    slim = {k: v for k, v in state.items() if k != "uploads"}
    slim["run_id"] = uuid.uuid4().hex[:8]; slim["finished_at"] = time.time()
    runs.append(slim); config.RUNS_FILE.write_text(json.dumps(runs[-20:], default=str), encoding="utf-8")


def last_run() -> dict | None:
    if config.RUNS_FILE.exists():
        try:
            r = json.loads(config.RUNS_FILE.read_text(encoding="utf-8")); return r[-1] if r else None
        except json.JSONDecodeError: return None
    return None
