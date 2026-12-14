"""File validation, filename sanitising, URL allow-listing."""
from __future__ import annotations
import hashlib, re
from pathlib import Path
from urllib.parse import urlparse

PDF_MAGIC = b"%PDF-"
ALLOWED_DOWNLOAD_SCHEMES = {"http", "https"}
_BLOCKED_HOST_PREFIXES = ("localhost", "127.", "10.", "192.168.", "169.254.", "0.0.0.0", "[::1]")


class ValidationError(ValueError):
    pass


def sanitize_filename(name: str, max_len: int = 120) -> str:
    name = Path(name).name                      # strip any directory components
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return (name or "document")[:max_len]


def validate_pdf_bytes(data: bytes, max_mb: float = 25, filename: str = "upload.pdf") -> str:
    """Return sha256 hex digest if the bytes look like an acceptable PDF, else raise."""
    if not filename.lower().endswith(".pdf"):
        raise ValidationError("Only .pdf files are accepted.")
    if len(data) == 0:
        raise ValidationError("File is empty.")
    if len(data) > max_mb * 1024 * 1024:
        raise ValidationError(f"File exceeds the {max_mb} MB limit.")
    if not data[:1024].lstrip().startswith(PDF_MAGIC):
        raise ValidationError("File content is not a PDF (bad header).")
    if b"%%EOF" not in data[-2048:]:
        raise ValidationError("PDF appears truncated (no end-of-file marker).")
    return hashlib.sha256(data).hexdigest()


def is_safe_url(url: str) -> bool:
    """Block non-http(s) schemes and obvious local/private targets (basic SSRF guard)."""
    try:
        p = urlparse(url)
    except ValueError:
        return False
    if p.scheme not in ALLOWED_DOWNLOAD_SCHEMES or not p.hostname:
        return False
    host = p.hostname.lower()
    return not any(host.startswith(b) for b in _BLOCKED_HOST_PREFIXES)


def normalize_doi(doi: str | None) -> str | None:
    if not doi:
        return None
    doi = doi.strip().lower()
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", doi)
    return doi if re.match(r"^10\.\d{4,9}/\S+$", doi) else None
