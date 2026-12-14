"""Workflow graph. Uses LangGraph when installed; otherwise an equivalent sequential runner (same nodes, same order)."""
from __future__ import annotations
import time
from src.agents import (research_planner, search_agent, acquisition_agent, paper_analysis_agent, comparison_agent,
                        evidence_agent, research_gap_agent, report_agent)
from src.orchestration.state import ResearchState

NODES = [("planner", research_planner.run), ("search", search_agent.run), ("acquisition", acquisition_agent.run),
         ("analysis", paper_analysis_agent.run), ("comparison", comparison_agent.run), ("evidence", evidence_agent.run),
         ("gaps", research_gap_agent.run), ("report", report_agent.run)]


def _timed(name, fn, ctx):
    def node(state: ResearchState):
        ctx.check(); t0 = time.time()
        update = fn(state, ctx)
        timings = dict(state.get("timings", {})); timings[name] = round(time.time() - t0, 3)
        return {**update, "timings": timings}
    return node


class SequentialGraph:
    def __init__(self, nodes): self.nodes = nodes
    def invoke(self, state):
        for _, fn in self.nodes:
            state = {**state, **fn(state)}
        return state


def build_graph(ctx):
    nodes = [(n, _timed(n, fn, ctx)) for n, fn in NODES]
    try:
        from langgraph.graph import StateGraph, END
    except ImportError:
        return SequentialGraph(nodes), "sequential-fallback"
    g = StateGraph(ResearchState)
    for n, fn in nodes: g.add_node(n, fn)
    g.set_entry_point(nodes[0][0])
    for (a, _), (b, _) in zip(nodes, nodes[1:]): g.add_edge(a, b)
    g.add_edge(nodes[-1][0], END)
    return g.compile(), "langgraph"
