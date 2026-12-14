from __future__ import annotations
import streamlit as st
from src.ui.common import current_state, need_run, pill


def render():
    st.title("Evidence Explorer")
    s = current_state()
    if not s or s["status"] != "completed": return need_run()
    claims = s["claims"]
    c1, c2, c3 = st.columns(3)
    status = c1.multiselect("Status", sorted({c["status"] for c in claims}), default=[])
    field = c2.multiselect("Claim type", sorted({c["field"] for c in claims}))
    q = c3.text_input("Search claims")
    shown = [c for c in claims if (not status or c["status"] in status) and (not field or c["field"] in field) and (not q or q.lower() in c["claim"].lower())]
    st.caption(f"{len(shown)} of {len(claims)} claims")
    for c in shown[:200]:
        with st.container(border=True):
            src = s["comparison"]["matrix"][c["ref"] - 1]["title"] if isinstance(c["ref"], int) else "multiple papers"
            st.markdown(f"{pill(c['status'])} {pill(c['field'], 'info')} **{c['claim']}**", unsafe_allow_html=True)
            st.caption(f"Source: [{c['ref']}] {src} - page {c['page']}")
            st.markdown(f"> {c['excerpt']}")
            if c["note"]: st.caption(c["note"])
    st.subheader("Report sentence verification")
    rv = s.get("report_verification", {})
    st.write(rv.get("counts", {}))
    for r in rv.get("results", []):
        if r["status"] not in ("supported",):
            st.markdown(f"{pill(r['status'])} _{r['sentence']}_", unsafe_allow_html=True)
