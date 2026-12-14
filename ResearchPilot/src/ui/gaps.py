from __future__ import annotations
import streamlit as st
from src.ui.common import current_state, need_run, pill


def render():
    st.title("Research Gap Analysis")
    s = current_state()
    if not s or s["status"] != "completed": return need_run()
    if not s["gaps"]: st.info("No gaps could be derived from the available evidence."); return
    for g in s["gaps"]:
        with st.container(border=True):
            st.markdown(f"### {g['title']}"); st.markdown(pill(g["type"]), unsafe_allow_html=True)
            st.write(g["description"])
            st.markdown(f"**Why it matters:** {g['why_it_matters']}")
            st.markdown(f"**Possible research question:** {g['research_question']}  \n**Possible approach:** {g['approach']}")
            if g["refs"]:
                titles = {r["ref"]: r["title"] for r in s["comparison"]["matrix"]}
                st.markdown("**Supporting literature:** " + "; ".join(f"[{r}] {titles.get(r,'')}" for r in g["refs"]))
                for e in g["evidence"]: st.caption(f"[{e['ref']}] p.{e['page']}: {e['text']}")
            else:
                st.caption("Analytical hypothesis: derived from patterns in the comparison, not stated by the papers.")
