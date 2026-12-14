"""ResearchPilot AI - Streamlit entry point.  Launch with:  streamlit run app.py"""
import streamlit as st

st.set_page_config(page_title="ResearchPilot AI", page_icon="🧭", layout="wide")
from src.ui import common, workspace, dashboard, paper_library, literature, evidence_explorer, gaps, report_studio, evaluation_page, settings

st.markdown(common.CSS, unsafe_allow_html=True)
PAGES = {"Research Workspace": workspace, "Research Dashboard": dashboard, "Paper Library": paper_library,
         "Literature Review": literature, "Evidence Explorer": evidence_explorer, "Research Gaps": gaps,
         "Report Studio": report_studio, "Evaluation": evaluation_page, "Model & System Settings": settings}
with st.sidebar:
    st.markdown("## 🧭 ResearchPilot AI")
    st.caption("Local multi-agent research & evidence platform")
    page = st.radio("Navigate", list(PAGES), label_visibility="collapsed")
    st.divider(); st.caption("All inference runs locally via Ollama.\nUse the ⋮ menu → Settings to switch light/dark theme.")
PAGES[page].render()
