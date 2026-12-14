from __future__ import annotations
import streamlit as st
import plotly.graph_objects as go
from src.ui.common import kpi, current_state, need_run


def render():
    st.title("Research Dashboard")
    s = current_state()
    if not s: return need_run()
    k = s["stats"]; st.caption(f"Topic: **{s['topic']}** - engine: {s.get('engine','?')} - status: {s['status']}")
    c = st.columns(4)
    kpi(c[0], "Papers discovered", k["papers_discovered"]); kpi(c[1], "Full text obtained", k["papers_downloaded"], f"{k['papers_unavailable']} unavailable (abstract-only)")
    kpi(c[2], "Papers analysed", k["papers_analysed"]); kpi(c[3], "Research questions", k["research_questions"])
    c = st.columns(4)
    kpi(c[0], "Verified claims", k["claims_verified"]); kpi(c[1], "Unsupported claims", k["claims_unsupported"], f"{k['claims_conflicting']} conflicting")
    kpi(c[2], "Research gaps", k["gaps"]); kpi(c[3], "Execution time", f"{k['execution_seconds']} s")
    left, right = st.columns(2)
    t = k["agent_seconds"]
    fig = go.Figure(go.Bar(x=list(t.values()), y=list(t.keys()), orientation="h", marker_color="#4f46e5"))
    fig.update_layout(title="Time per agent (s)", height=330, margin=dict(l=10, r=10, t=40, b=10), yaxis=dict(autorange="reversed"))
    left.plotly_chart(fig, use_container_width=True)
    cl = s.get("claims", [])
    counts = {}
    for x in cl: counts[x["status"]] = counts.get(x["status"], 0) + 1
    fig2 = go.Figure(go.Pie(labels=list(counts), values=list(counts.values()), hole=.55))
    fig2.update_layout(title="Claim verification status", height=330, margin=dict(l=10, r=10, t=40, b=10))
    right.plotly_chart(fig2, use_container_width=True)
    years = [r["year"] for r in s["comparison"]["matrix"] if r["year"]]
    if years:
        fig3 = go.Figure(go.Histogram(x=years, marker_color="#0ea5e9")); fig3.update_layout(title="Papers by year", height=280, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig3, use_container_width=True)
