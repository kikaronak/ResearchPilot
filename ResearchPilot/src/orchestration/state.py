from __future__ import annotations
import threading, time
from dataclasses import dataclass, field
from typing import Any, Callable, TypedDict


class ResearchState(TypedDict, total=False):
    topic: str
    year_from: int | None
    year_to: int | None
    n_papers: int
    sources: list[str]
    citation_style: str
    uploads: list[tuple[str, bytes]]       # (filename, bytes) from the user
    plan: dict
    candidates: list[dict]
    selected: list[str]                     # paper_ids in citation order
    acquisition: dict
    analyses: dict
    comparison: dict
    claims: list[dict]
    gaps: list[dict]
    report: dict
    report_verification: dict
    source_errors: dict
    events: list[dict]
    timings: dict
    stats: dict


class Cancelled(Exception):
    pass


@dataclass
class Ctx:
    """Everything agents need. Injectable so tests can swap network/LLM pieces."""
    cfg: dict
    llm: Any
    library: Any
    store: Any
    embedder: Any
    retriever: Any
    processor: Any
    searchers: dict[str, Callable] = field(default_factory=dict)
    downloader: Callable | None = None
    on_event: Callable[[dict], None] | None = None
    cancel: threading.Event = field(default_factory=threading.Event)

    def check(self):
        if self.cancel.is_set(): raise Cancelled("Workflow cancelled by user")

    def emit(self, state: ResearchState, agent: str, message: str, status="running"):
        ev = {"t": time.time(), "agent": agent, "message": message, "status": status}
        state.setdefault("events", []).append(ev)
        if self.on_event: self.on_event(ev)
