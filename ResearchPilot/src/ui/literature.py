from __future__ import annotations
import streamlit as st
import plotly.graph_objects as go
from src.ui.common import current_state, need_run
from src.reporting.tables import matrix_df


def render():
    st.title("Literature Review")
    s = current_state()
    if not s or s["status"] != "completed": return need_run()
    comp = s["comparison"]
    st.subheader("Comparison matrix")
    st.dataframe(matrix_df(comp["matrix"]), use_container_width=True, hide_index=True)
    a, b, c = st.columns(3)
    for col, title, key in ((a, "Common datasets", "common_datasets"), (b, "Algorithms", "common_algorithms"), (c, "Metrics", "common_metrics")):
        col.markdown(f"**{title}**")
        items = comp[key]
        col.write(", ".join(f"{k} ({v})" for k, v in items) if items else "_none shared across papers_")
    if comp["common_algorithms"]:
        fig = go.Figure(go.Bar(x=[k for k, _ in comp["common_algorithms"]], y=[v for _, v in comp["common_algorithms"]], marker_color="#4f46e5"))
        fig.update_layout(title="Algorithm usage across papers", height=300); st.plotly_chart(fig, use_container_width=True)
    nums = [(r["ref"], x["metric"], x["value"]) for r in comp["matrix"] for x in r["numbers"]]
    if nums:
        fig = go.Figure()
        for m in sorted({n[1] for n in nums}):
            fig.add_trace(go.Bar(name=m, x=[f"[{n[0]}]" for n in nums if n[1] == m], y=[n[2] for n in nums if n[1] == m]))
        fig.update_layout(title="Reported results (values exactly as stated in the papers; units may differ)", height=340, barmode="group")
        st.plotly_chart(fig, use_container_width=True)
    st.subheader("Divergent / contradictory findings")
    if not comp["divergent_findings"]: st.write("None detected.")
    for d in comp["divergent_findings"]:
        with st.container(border=True):
            st.markdown(f"**{d['metric']} on {d['dataset']}** - spread {d['spread']}"); st.caption(d["note"])
            for v in d["values"]: st.markdown(f"- [{v['ref']}] {v['value']} (p.{v['page']}): _{v['quote']}_")
    st.subheader("Per-paper summaries")
    for pid in s["selected"]:
        a_ = s["analyses"].get(pid)
        if not a_: continue
        with st.expander(f"{a_['title']}  -  {a_['level']}"):
            if a_["flags"]: st.warning(f"Possible prompt-injection text on pages {a_['flags']} (treated as data, never followed).")
            for f, items in a_["fields"].items():
                for it in items:
                    st.markdown(f"**{f.replace('_',' ').title()}** (p.{it['page']}) {'✅' if it['verified'] else '⚠️ not verified'}: {it['text']}")
    st.subheader("Trends over time")
    st.json(comp["trends_by_year"] or {"info": "not enough dated data"})
