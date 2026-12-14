from __future__ import annotations
import json
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import config


def render():
    st.title("Evaluation Dashboard")
    st.caption("Metrics are measured by running 30 synthetic test cases through the real pipeline. They are NOT scores on real literature.")
    f = config.DATA / "eval_results.json"
    if st.button("Run evaluation now"):
        from src.evaluation.evaluator import run_all
        with st.spinner("Running 30 cases..."): run_all()
    if not f.exists(): st.info("No results yet. Press the button or run scripts/evaluate.py."); return
    r = json.loads(f.read_text(encoding="utf-8"))
    st.write(f"Run at {r['timestamp']} - LLM: **{r['llm']}** - embedder: **{r['embedder']}** - data: {r['data']}")
    summ = r["summary"]; cols = st.columns(4)
    for i, (k, v) in enumerate(summ.items()): cols[i % 4].metric(k, f"{v:.3f}")
    ratio = {k: v for k, v in summ.items() if "latency" not in k and "unsupported" not in k}
    fig = go.Figure(go.Bar(x=list(ratio), y=list(ratio.values()), marker_color="#4f46e5")); fig.update_layout(height=340, yaxis_range=[0, 1])
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(pd.DataFrame(r["cases"]).astype(str), use_container_width=True, hide_index=True)
