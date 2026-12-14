from __future__ import annotations
import threading, time
import streamlit as st
import config
from src.ui.common import get_ctx, pill

AGENTS = ["Research Planner", "Academic Search", "Document Acquisition", "Paper Understanding", "Literature Comparison",
          "Evidence Verification", "Research Gap", "Report Generation"]


def _start(topic, n, y0, y1, sources, style, uploads):
    from src.orchestration.workflow import make_ctx, run_workflow
    from src.llm.ollama_manager import LLMError
    try:
        ctx = make_ctx(config.load_config())
    except LLMError as e:
        st.error(str(e)); return
    job = {"events": [], "result": None, "ctx": ctx, "t0": time.time(), "done": False}
    ctx.on_event = lambda ev: job["events"].append(ev)

    def work():
        job["result"] = run_workflow(topic, ctx, n_papers=n, year_from=y0, year_to=y1, sources=sources, citation_style=style, uploads=uploads)
        job["done"] = True
    threading.Thread(target=work, daemon=True).start()
    st.session_state["job"] = job; st.session_state.pop("result", None)


def render():
    st.title("Research Workspace")
    cfg = config.load_config()
    job = st.session_state.get("job")
    running = bool(job and not job["done"])
    if not cfg.get("llm_model") and not cfg.get("allow_extractive_fallback"):
        st.warning("No local model is configured yet. Open **Model & System Settings** and press *Run automatic model setup* "
                   "(or run setup.bat). No cloud model is ever used.")
    with st.form("research"):
        topic = st.text_area("Research topic", placeholder="e.g. lightweight deep learning models for plant disease detection", height=80)
        c1, c2, c3 = st.columns(3)
        n = c1.slider("Papers to retrieve", 3, 40, 10)
        y0, y1 = c2.slider("Publication years", 1990, 2026, (2018, 2026))
        style = c3.selectbox("Citation style", ["IEEE", "APA"], index=0 if cfg["citation_style"] == "IEEE" else 1)
        sources = st.multiselect("Academic sources", ["openalex", "arxiv", "crossref"], default=["openalex", "arxiv", "crossref"])
        files = st.file_uploader("Add your own PDFs (optional, stay on this computer)", type=["pdf"], accept_multiple_files=True)
        go = st.form_submit_button("Start autonomous research", type="primary", disabled=running)
    if go:
        if not topic.strip(): st.error("Please enter a topic.")
        elif not sources: st.error("Select at least one source.")
        else: _start(topic.strip(), n, y0, y1, sources, style, [(f.name, f.getvalue()) for f in files or []]); st.rerun()
    job = st.session_state.get("job")
    if not job: return
    # ---- progress view
    seen = {e["agent"] for e in job["events"]}; done = {e["agent"] for e in job["events"] if e["status"] == "done"}
    cols = st.columns(len(AGENTS))
    for c, a in zip(cols, AGENTS):
        icon = "✅" if a in done else ("⏳" if a in seen and not job["done"] else "⚪")
        c.markdown(f"<div class='rp-card' style='text-align:center;font-size:.78rem'>{icon}<br>{a}</div>", unsafe_allow_html=True)
    if job["events"] and not job["done"]:
        last = job["events"][-1]; st.markdown(f"**Current agent:** {last['agent']} - {last['message']}")
        if st.button("Cancel workflow"): job["ctx"].cancel.set()
    with st.expander("Agent execution timeline", expanded=not job["done"]):
        for e in job["events"][-60:]:
            st.markdown(f"<div class='rp-step'><b>{e['agent']}</b> {pill(e['status'], 'ok' if e['status']=='done' else 'info')} {e['message']}</div>", unsafe_allow_html=True)
    if job["done"]:
        res = job["result"]; st.session_state["result"] = res
        if res["status"] == "completed": st.success(f"Finished in {res['stats']['execution_seconds']} s. Explore the other pages from the sidebar.")
        elif res["status"] == "cancelled": st.warning("Workflow cancelled.")
        else: st.error(res.get("error", "Workflow failed"))
        if res.get("source_errors"): st.warning(f"Some sources were unreachable: {res['source_errors']}")
    else:
        time.sleep(1.2); st.rerun()
