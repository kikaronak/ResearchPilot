from __future__ import annotations
import re
import xml.etree.ElementTree as ET
from src.search.base import Paper, http_get
from src.security.validation import normalize_doi

URL = "https://export.arxiv.org/api/query"
NS = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}


def parse(xml_text: str) -> list[Paper]:
    root = ET.fromstring(xml_text)          # arXiv returns trusted-format Atom; no external entities are resolved by ElementTree
    out = []
    for e in root.findall("a:entry", NS):
        g = lambda tag: (e.findtext(f"a:{tag}", default="", namespaces=NS) or "").strip()
        aid = g("id")
        m = re.search(r"arxiv\.org/abs/([^\s]+)", aid)
        pdf = f"https://arxiv.org/pdf/{m.group(1)}" if m else None
        pub = g("published")
        doi = e.findtext("x:doi", default=None, namespaces=NS)
        out.append(Paper(
            title=re.sub(r"\s+", " ", g("title")), authors=[a.findtext("a:name", "", NS) for a in e.findall("a:author", NS)],
            year=int(pub[:4]) if pub[:4].isdigit() else None, abstract=re.sub(r"\s+", " ", g("summary")),
            doi=normalize_doi(doi), url=aid, pdf_url=pdf, source="arxiv", venue="arXiv preprint", source_id=aid))
    return out


def search(query: str, year_from=None, year_to=None, limit=20, timeout=20, delay=3.0) -> list[Paper]:
    # arXiv asks clients to wait ~3 s between calls.
    params = {"search_query": f"all:{query}", "start": 0, "max_results": min(limit, 50),
              "sortBy": "relevance", "sortOrder": "descending"}
    papers = parse(http_get(URL, params, timeout, delay).text)
    return [p for p in papers if (not year_from or (p.year or 0) >= year_from) and (not year_to or (p.year or 9999) <= year_to)]
