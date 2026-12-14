from __future__ import annotations
import io, re
from dataclasses import dataclass
from pypdf import PdfReader
from pypdf.errors import PyPdfError


class PDFError(RuntimeError):
    pass


@dataclass
class PageText:
    page: int       # 1-based
    text: str


def clean_text(t: str) -> str:
    t = t.replace("\u00ad", "").replace("\x00", "")
    t = re.sub(r"(\w)-\n(\w)", r"\1\2", t)        # de-hyphenate line breaks
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def load_pdf(path_or_bytes, max_pages: int = 300) -> list[PageText]:
    """Extract per-page text. Raises PDFError on encrypted/corrupt/image-only files."""
    src = io.BytesIO(path_or_bytes) if isinstance(path_or_bytes, (bytes, bytearray)) else str(path_or_bytes)
    try:
        reader = PdfReader(src)
        if reader.is_encrypted:
            raise PDFError("PDF is password-protected.")
        if len(reader.pages) > max_pages:
            raise PDFError(f"PDF has {len(reader.pages)} pages (limit {max_pages}).")
        pages = []
        for i, pg in enumerate(reader.pages, 1):
            try:
                txt = clean_text(pg.extract_text() or "")
            except Exception:                      # one bad page must not kill the document
                txt = ""
            pages.append(PageText(i, txt))
    except PDFError:
        raise
    except (PyPdfError, ValueError, OSError, KeyError, TypeError) as e:
        raise PDFError(f"Could not parse PDF: {e}") from e
    if sum(len(p.text) for p in pages) < 200:
        raise PDFError("No extractable text (scanned/image-only PDF; OCR is not included).")
    return pages
