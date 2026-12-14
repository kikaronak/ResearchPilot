from __future__ import annotations
import streamlit as st
from pathlib import Path
from src.ui.common import get_ctx, pill


def render():
    st.title("Paper Library")
    ctx = get_ctx(); lib = ctx.library
    papers = list(lib.papers.values())
    if not papers: st.info("The library is empty. Run a research workflow or upload PDFs."); return
    c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
    q = c1.text_input("Search title / abstract / author")
    years = sorted({p["year"] for p in papers if p.get("year")})
    yr = c2.select_slider("Years", options=years, value=(years[0], years[-1])) if len(years) > 1 else None
    srcs = c3.multiselect("Source", sorted({p["source"] for p in papers}))
    status = c4.multiselect("Status", sorted({p["status"] for p in papers}))
    out = []
    for p in papers:
        blob = (p["title"] + " " + p.get("abstract", "") + " ".join(p.get("authors", []))).lower()
        if q and q.lower() not in blob: continue
        if yr and p.get("year") and not (yr[0] <= p["year"] <= yr[1]): continue
        if srcs and not set(p["source"].split(",")) & set(srcs): continue
        if status and p["status"] not in status: continue
        out.append(p)
    st.caption(f"{len(out)} of {len(papers)} papers - {ctx.store.stats()['chunks']} indexed chunks")
    for p in sorted(out, key=lambda x: -(x.get("year") or 0)):
        with st.container(border=True):
            st.markdown(f"**{p['title']}**  \n{', '.join(p.get('authors', [])[:4])} - {p.get('year','n.d.')} - {p.get('venue','')}")
            kind = {"downloaded": "ok", "uploaded": "ok", "unavailable": "warn"}.get(p["status"], "info")
            st.markdown(pill(p["status"], kind) + "".join(pill(t, "info") for t in p.get("tags", [])) + pill(p["source"], "info"), unsafe_allow_html=True)
            st.write((p.get("abstract") or "_No abstract available._")[:420] + ("..." if len(p.get("abstract", "")) > 420 else ""))
            if p.get("unavailable_reason"): st.caption(f"Why unavailable: {p['unavailable_reason']}")
            a, b, c = st.columns([1, 1, 1])
            if p.get("doi"): a.link_button("DOI", f"https://doi.org/{p['doi']}")
            if p.get("pdf_path") and Path(p["pdf_path"]).exists():
                b.download_button("PDF", Path(p["pdf_path"]).read_bytes(), file_name=Path(p["pdf_path"]).name, key=f"dl{p['paper_id']}")
            if c.button("Delete", key=f"rm{p['paper_id']}"):
                ctx.store.delete_paper(p["paper_id"]); lib.remove(p["paper_id"]); st.rerun()
    st.divider()
    st.subheader("Semantic search across all indexed papers")
    sq = st.text_input("Ask the library", placeholder="e.g. which methods report F1 on PlantDoc?")
    if sq:
        for h in ctx.retriever.search(sq, k=6):
            st.markdown(f"**{h['title']}** ({h.get('year')}), p.{h['page']}  \n> {h['text'][:350]}...")
