"""Agent 3 - Document Acquisition. Open-access PDFs and user uploads only. Never bypasses paywalls."""
from __future__ import annotations
import hashlib, re
from pathlib import Path
import requests
import config
from src.search.base import Paper, UA
from src.security.validation import validate_pdf_bytes, ValidationError, is_safe_url, sanitize_filename
from src.ingestion.pdf_loader import load_pdf, PDFError


def default_downloader(url: str, max_mb: float, timeout: int) -> bytes:
    if not is_safe_url(url): raise ValidationError("URL rejected by safety policy")
    with requests.get(url, headers={"User-Agent": UA}, timeout=timeout, stream=True, allow_redirects=True) as r:
        r.raise_for_status()
        if not is_safe_url(r.url): raise ValidationError("Redirect target rejected")
        buf = bytearray()
        for part in r.iter_content(65536):
            buf += part
            if len(buf) > max_mb * 1024 * 1024: raise ValidationError("File too large")
    return bytes(buf)


def _title_from_pages(pages, fallback):
    first = (pages[0].text if pages else "").strip().splitlines()
    return (first[0].strip()[:200] if first and len(first[0].strip()) > 8 else fallback)


def run(state, ctx):
    lib, cfg = ctx.library, ctx.cfg
    dl = ctx.downloader or default_downloader
    hashes = {d.get("sha256"): pid for pid, d in lib.papers.items() if d.get("sha256")}
    report = {"downloaded": [], "uploaded": [], "unavailable": [], "duplicates": [], "rejected": [], "indexed": []}
    # ---- user uploads
    selected = list(state.get("selected", []))
    for fname, data in state.get("uploads", []) or []:
        ctx.check()
        try:
            digest = validate_pdf_bytes(data, cfg["max_upload_mb"], fname)
            pages = load_pdf(data, cfg["max_pdf_pages"])
        except (ValidationError, PDFError) as e:
            report["rejected"].append({"file": fname, "reason": str(e)}); continue
        if digest in hashes:
            report["duplicates"].append({"file": fname, "duplicate_of": hashes[digest]}); continue
        path = config.PAPERS_DIR / f"{digest[:10]}_{sanitize_filename(fname)}"
        path.write_bytes(data)
        p = Paper(title=_title_from_pages(pages, Path(fname).stem), source="upload", status="uploaded", pdf_path=str(path),
                  abstract=" ".join(pages[0].text.split())[:800])
        pid = lib.upsert(p); lib.papers[pid]["sha256"] = digest; lib.save(); hashes[digest] = pid
        selected.append(pid); report["uploaded"].append({"paper_id": pid, "file": fname})
    # ---- open-access downloads
    for pid in list(selected):
        ctx.check()
        d = lib.papers.get(pid)
        if not d: continue
        if d.get("pdf_path") and Path(d["pdf_path"]).exists():
            continue
        if not d.get("pdf_url"):
            d["status"] = "unavailable"; d["unavailable_reason"] = "No open-access PDF listed by the source (paywalled or metadata-only)"
            report["unavailable"].append({"paper_id": pid, "title": d["title"], "reason": d["unavailable_reason"]}); continue
        ctx.emit(state, "Document Acquisition", f"Downloading: {d['title'][:70]}")
        try:
            data = dl(d["pdf_url"], cfg["max_upload_mb"], cfg["request_timeout"])
            digest = validate_pdf_bytes(data, cfg["max_upload_mb"], "x.pdf")
            load_pdf(data, cfg["max_pdf_pages"])                # prove it parses before keeping it
        except Exception as e:
            d["status"] = "unavailable"; d["unavailable_reason"] = f"Download/validation failed: {type(e).__name__}: {e}"[:200]
            report["unavailable"].append({"paper_id": pid, "title": d["title"], "reason": d["unavailable_reason"]}); continue
        if digest in hashes and hashes[digest] != pid:
            report["duplicates"].append({"paper_id": pid, "duplicate_of": hashes[digest]}); continue
        path = config.PAPERS_DIR / f"{digest[:10]}_{sanitize_filename(re.sub(r'\W+', '_', d['title'])[:60])}.pdf"
        path.write_bytes(data)
        d.update(pdf_path=str(path), status="downloaded", sha256=digest); hashes[digest] = pid
        report["downloaded"].append({"paper_id": pid, "title": d["title"]})
    lib.save()
    # ---- index everything we hold locally
    for pid in selected:
        ctx.check()
        if lib.papers.get(pid, {}).get("pdf_path"):
            res = ctx.processor.index_paper(pid)
            report["indexed"].append({"paper_id": pid, **res})
    ctx.emit(state, "Document Acquisition",
             f"{len(report['downloaded'])} downloaded, {len(report['uploaded'])} uploaded, "
             f"{len(report['unavailable'])} unavailable (abstract-only), {len(report['rejected'])} rejected", "done")
    return {"acquisition": report, "selected": selected}
