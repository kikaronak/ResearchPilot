from __future__ import annotations
import io, contextlib, shutil
import streamlit as st
import requests
import config
from src.llm import model_selector as ms
from src.llm.ollama_manager import ollama_running, list_local_models
from src.ui.common import get_ctx, pill


def render():
    st.title("Model & System Settings")
    cfg = config.load_config(); hw = ms.detect_hardware(config.DATA)
    rec = ms.select_model(hw); status = cfg.get("model_status") or {}
    st.subheader("Language model (local, via Ollama)")
    running = ollama_running(cfg["ollama_host"]); local = {m["name"]: m for m in list_local_models(cfg["ollama_host"])}
    c = st.columns(4)
    c[0].metric("Active model", cfg.get("llm_model") or "not set"); c[1].metric("Ollama", "running" if running else "not running")
    c[2].metric("Installed", "yes" if hw.ollama_installed else "no"); c[3].metric("Selection", cfg.get("model_selection", "auto"))
    prof = ms.PROFILES_BY_TAG.get(cfg.get("llm_model")) if hasattr(ms, "PROFILES_BY_TAG") else None
    from src.llm.model_installer import PROFILES_BY_TAG
    prof = PROFILES_BY_TAG.get(cfg.get("llm_model"))
    if prof:
        st.write(f"**Size:** ~{prof.approx_download_gb} GB download - **Parameters:** {prof.params} - **Quantisation:** {prof.quant} - "
                 f"**Provider:** Alibaba Qwen via Ollama - **Licence:** {prof.licence} - **Context:** up to {prof.context:,} tokens")
        st.caption("'Open-weight' means the trained weights can be downloaded and used under the stated licence; it does not mean the training data or training code are open.")
    v = status.get("validation")
    if v: st.markdown("Inference test: " + pill("pass" if v["inference"] else "fail", "ok" if v["inference"] else "bad") +
                      " JSON output: " + pill("pass" if v["json"] else "fail", "ok" if v["json"] else "bad") +
                      " Tool calling: " + pill("pass" if v["tools"] else "not supported", "ok" if v["tools"] else "warn"), unsafe_allow_html=True)
    st.info(f"Recommended for this computer: **{rec.tag}** ({rec.tier} tier). {rec.note}")
    if st.button("Run automatic model setup", type="primary"):
        from src.llm.model_installer import setup_model
        box = st.empty(); lines = []
        def log(m): lines.append(m); box.code("\n".join(lines[-18:]))
        res = setup_model(log); get_ctx.clear()
        (st.success if res.get("model") else st.error)(f"Model: {res.get('model')}  {res.get('error','')}")
    with st.expander("Change model manually"):
        tags = [p.tag for p in ms.PROFILES.values()]
        pick = st.selectbox("Model", tags, index=tags.index(cfg["llm_model"]) if cfg.get("llm_model") in tags else 0)
        custom = st.text_input("...or any Ollama tag (check its licence yourself)")
        if st.button("Download, validate and use"):
            from src.llm.model_installer import setup_model
            box = st.empty(); lines = []
            def log(m): lines.append(m); box.code("\n".join(lines[-18:]))
            setup_model(log, force_tag=(custom or pick).strip()); get_ctx.clear()
    st.subheader("Hardware"); st.json(hw.to_dict())
    st.subheader("Embeddings & vector store")
    ctx = get_ctx(); stt = ctx.store.stats()
    st.write(f"Embedding backend: **{ctx.embedder.backend}**")
    if "hashing" in ctx.embedder.backend: st.warning("sentence-transformers is not installed: using the lexical fallback. Run setup to install the real embedding model.")
    st.write(f"Vector store: {stt['chunks']} chunks from {stt['papers']} papers, dim {stt['dim']}, {stt['bytes_on_disk']/1e6:.2f} MB")
    st.subheader("Storage")
    du = shutil.disk_usage(config.DATA); papers_mb = sum(f.stat().st_size for f in config.PAPERS_DIR.glob("*")) / 1e6
    st.write(f"Papers: {papers_mb:.1f} MB - free disk: {du.free/1e9:.1f} GB")
    st.subheader("API connectivity")
    if st.button("Test connectivity"):
        for name, url in {"OpenAlex": "https://api.openalex.org/works?per-page=1", "arXiv": "https://export.arxiv.org/api/query?max_results=1&search_query=all:test",
                          "Crossref": "https://api.crossref.org/works?rows=1"}.items():
            try: ok = requests.get(url, timeout=8).status_code == 200
            except requests.RequestException: ok = False
            st.markdown(f"{name}: " + pill("reachable" if ok else "unreachable", "ok" if ok else "bad"), unsafe_allow_html=True)
