from __future__ import annotations
import re
from dataclasses import dataclass

SEPARATORS = ["\n\n", "\n", ". ", "; ", ", ", " "]


@dataclass
class Chunk:
    text: str
    page: int
    index: int


def recursive_split(text: str, size: int, overlap: int, seps=SEPARATORS) -> list[str]:
    """Recursive character splitter: tries the coarsest separator first, falls back to finer ones."""
    if len(text) <= size:
        return [text] if text.strip() else []
    sep = next((s for s in seps if s in text), None)
    if sep is None:
        step = max(1, size - overlap)
        return [text[i:i + size] for i in range(0, len(text), step)]
    parts = [p + sep for p in text.split(sep)]
    parts[-1] = parts[-1][:-len(sep)] if parts[-1].endswith(sep) else parts[-1]
    chunks, cur = [], ""
    for p in parts:
        if len(p) > size:                              # piece itself too big -> recurse with finer separators
            if cur.strip(): chunks.append(cur); cur = ""
            chunks.extend(recursive_split(p, size, overlap, seps[seps.index(sep) + 1:] if sep in seps else []))
            continue
        if len(cur) + len(p) > size and cur:
            chunks.append(cur)
            tail = cur[-overlap:] if overlap else ""
            tail = tail[tail.find(" ") + 1:] if " " in tail else tail   # start on a word boundary
            cur = tail + p
        else:
            cur += p
    if cur.strip(): chunks.append(cur)
    return [c.strip() for c in chunks if c.strip()]


def chunk_pages(pages, size: int = 900, overlap: int = 150) -> list[Chunk]:
    """Chunk page by page so every chunk keeps an exact page number."""
    out: list[Chunk] = []
    for pg in pages:
        for t in recursive_split(pg.text, size, min(overlap, size // 2)):
            out.append(Chunk(t, pg.page, len(out)))
    return out
