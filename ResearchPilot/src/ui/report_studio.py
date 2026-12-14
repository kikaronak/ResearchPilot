from __future__ import annotations
import streamlit as st
import config
from src.ui.common import current_state, need_run, get_ctx
from src.agents.report_agent import SECTIONS
from src.reporting.docx_generator import build_docx
from src.reporting.pdf_generator import build_pdf
from src.reporting.tables import export_matrix


def render():
    st.title("Report Studio")
    s = current_state()
    if not s or s["status"] != "completed": return need_run()
    c1, c2 = st.columns([1, 3])
    style = c1.selectbox("Citation style", ["IEEE", "APA"], index=0 if s["report"]["style"] == "IEEE" else 1)
    secs = c2.multiselect("Sections", SECTIONS, default=SECTIONS)
    if st.button("(Re)generate report", type="primary"):
        from src.agents import report_agent, evidence_agent
        ctx = get_ctx(); ctx.on_event = None
        with st.spinner("Writing and verifying..."):
            s["report"] = report_agent.run(s, ctx, sections=secs, style=style)["report"]
            s["report_verification"] = evidence_agent.verify_report(s, ctx, s["report"])
        st.session_state["result"] = s
    rep, ver = s["report"], s.get("report_verification")
    st.caption(f"Citation sentences checked: {ver['checked']} - unsupported rate {ver['unsupported_rate']:.1%}" if ver else "")
    st.markdown(f"## {rep['title']}")
    for sec, text in rep["sections"].items():
        st.markdown(f"### {sec}")
        for line in text.split("\n"):
            if line.strip(): st.write(line)
    st.divider()
    stem = config.EXPORT_DIR
    a, b, c, d = st.columns(4)
    a.download_button("Download DOCX", build_docx(rep, stem / "report.docx", ver).read_bytes(), "ResearchPilot_report.docx")
    b.download_button("Download PDF", build_pdf(rep, stem / "report.pdf", ver).read_bytes(), "ResearchPilot_report.pdf")
    c.download_button("Comparison XLSX", export_matrix(rep["comparison_matrix"], stem / "matrix.xlsx").read_bytes(), "paper_comparison.xlsx")
    d.download_button("Comparison CSV", export_matrix(rep["comparison_matrix"], stem / "matrix.csv").read_bytes(), "paper_comparison.csv")
