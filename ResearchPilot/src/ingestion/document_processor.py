"""PDF -> pages -> chunks -> embeddings -> vector store, with a persistent paper registry."""
from __future__ import annotations
import json, threading
from pathlib import Path
import config
from src.ingestion.pdf_loader import load_pdf, PDFError
from src.ingestion.chunking import chunk_pages
from src.search.base import Paper
from src.security.prompt_protection import scan_for_injection


class Library:
    """Persistent registry of papers (metadata, status, tags) stored in data/library.json."""
    def __init__(self, path: Path | None = None):
        self.path = Path(path or config.DATA / "library.json"); self._lock = threading.Lock()
        self.papers: dict[str, dict] = {}
        if self.path.exists():
            try: self.papers = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError): self.papers = {}

    def save(self):
        with self._lock: self.path.write_text(json.dumps(self.papers, indent=1), encoding="utf-8")

    def upsert(self, p: Paper) -> str:
        d = p.to_dict(); old = self.papers.get(d["paper_id"], {})
        for k in ("pdf_path", "status", "tags"):         # never lose local-file state on re-discovery
            if old.get(k) and not d.get(k) or (k == "status" and old.get(k) in ("downloaded", "uploaded")):
                d[k] = old[k]
        self.papers[d["paper_id"]] = d; self.save(); return d["paper_id"]

    def get(self, pid) -> Paper | None:
        d = self.papers.get(pid); return Paper.from_dict(d) if d else None

    def remove(self, pid, delete_file=True):
        d = self.papers.pop(pid, None)
        if d and delete_file and d.get("pdf_path"):
            Path(d["pdf_path"]).unlink(missing_ok=True)
        self.save()

    def find_duplicate(self, p: Paper) -> str | None:
        from src.search.base import deduplicate
        for pid, d in self.papers.items():
            if pid == p.paper_id: return pid
            u, m = deduplicate([Paper.from_dict(d), Paper.from_dict(p.to_dict())])
            if m: return pid
        return None


class DocumentProcessor:
    def __init__(self, library: Library, store, embedder, cfg: dict | None = None):
        self.lib, self.store, self.embedder = library, store, embedder
        self.cfg = cfg or config.load_config()
        self.pages_cache = config.CACHE_DIR / "pages"; self.pages_cache.mkdir(parents=True, exist_ok=True)

    def pages_for(self, paper_id: str) -> list[dict]:
        f = self.pages_cache / f"{paper_id}.json"
        if f.exists(): return json.loads(f.read_text(encoding="utf-8"))
        p = self.lib.papers.get(paper_id)
        if not p or not p.get("pdf_path"): return []
        pages = [{"page": x.page, "text": x.text} for x in load_pdf(p["pdf_path"], self.cfg["max_pdf_pages"])]
        f.write_text(json.dumps(pages), encoding="utf-8"); return pages

    def index_paper(self, paper_id: str) -> dict:
        """Idempotent: already indexed papers are skipped (restart-safe, no reprocessing)."""
        if self.store.has_paper(paper_id): return {"status": "already-indexed"}
        p = self.lib.papers[paper_id]
        try:
            pages = self.pages_for(paper_id)
        except PDFError as e:
            return {"status": "failed", "error": str(e)}
        if not pages: return {"status": "no-text"}
        flagged = [pg["page"] for pg in pages if scan_for_injection(pg["text"])]
        from src.ingestion.pdf_loader import PageText
        chunks = chunk_pages([PageText(x["page"], x["text"]) for x in pages], self.cfg["chunk_size"], self.cfg["chunk_overlap"])
        if not chunks: return {"status": "no-text"}
        vecs = self.embedder.embed([c.text for c in chunks])
        metas = [{"chunk_id": f"{paper_id}-{c.index}", "paper_id": paper_id, "title": p["title"], "authors": p["authors"],
                  "year": p["year"], "doi": p["doi"], "url": p["url"], "pdf": Path(p["pdf_path"]).name if p.get("pdf_path") else None,
                  "page": c.page, "text": c.text} for c in chunks]
        self.store.add(vecs, metas)
        if flagged:
            p.setdefault("tags", []); 
            if "injection-flagged" not in p["tags"]: p["tags"].append("injection-flagged")
            self.lib.save()
        return {"status": "indexed", "chunks": len(chunks), "injection_flagged_pages": flagged}
