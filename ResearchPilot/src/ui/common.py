from __future__ import annotations
import time
import streamlit as st
import config

CSS = """
<style>
html, body, [class*="css"] { font-family: 'Inter', 'Segoe UI', system-ui, sans-serif; }
.block-container { padding-top: 1.6rem; max-width: 1250px; }
.rp-card { border: 1px solid rgba(128,128,128,.28); border-radius: 12px; padding: 14px 16px; margin: 6px 0; background: rgba(128,128,128,.06); }
.rp-kpi { font-size: 1.9rem; font-weight: 700; line-height: 1.1; }
.rp-sub { opacity: .7; font-size: .82rem; }
.rp-pill { display:inline-block; padding: 1px 9px; border-radius: 999px; font-size:.75rem; font-weight:600; margin-right:4px; }
.rp-ok { background: rgba(34,197,94,.18); color: #16a34a; } .rp-bad { background: rgba(239,68,68,.18); color: #dc2626; }
.rp-warn { background: rgba(245,158,11,.2); color: #b45309; } .rp-info { background: rgba(79,70,229,.16); color: #4f46e5; }
.rp-step { border-left: 3px solid rgba(79,70,229,.6); padding: 2px 10px; margin: 3px 0; }
</style>"""

STATUS_PILL = {"verified": "ok", "supported": "ok", "unsupported": "bad", "unsupported-numbers": "bad", "invalid-reference": "bad",
               "missing-citation": "warn", "hypothesis": "info", "conflicting": "warn", "literature-supported": "ok",
               "analytical-hypothesis": "info"}


def pill(text: str, kind: str | None = None) -> str:
    return f'<span class="rp-pill rp-{kind or STATUS_PILL.get(text, "info")}">{text}</span>'


def kpi(col, label, value, sub=""):
    col.markdown(f'<div class="rp-card"><div class="rp-sub">{label}</div><div class="rp-kpi">{value}</div><div class="rp-sub">{sub}</div></div>',
                 unsafe_allow_html=True)


@st.cache_resource(show_spinner="Loading models and index...")
def get_ctx():
    from src.orchestration.workflow import make_ctx
    return make_ctx(config.load_config())


def current_state():
    """The run shown on result pages: this session's, else the last saved one."""
    if st.session_state.get("result"): return st.session_state["result"]
    from src.orchestration.workflow import last_run
    return last_run()


def need_run():
    st.info("No research run yet. Start one in **Research Workspace**.")
