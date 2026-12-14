"""Agent 1 - Research Planner."""
from __future__ import annotations
from src.security.prompt_protection import sanitize_untrusted

INSTR = ("You are a research planning agent. Given a research topic, produce JSON with keys: "
         "objective (string), research_questions (3-6 strings), subtopics (3-6 strings), "
         "search_queries (3-5 short keyword queries for academic search engines), "
         "information_needed (list of strings). Do not invent facts about the literature.")


def _strs(x, cap):
    return [str(i).strip() for i in (x or []) if str(i).strip()][:cap] if isinstance(x, list) else []


def run(state, ctx):
    topic = sanitize_untrusted(state["topic"], 500).strip()
    ctx.emit(state, "Research Planner", f"Planning research on: {topic}")
    raw = ctx.llm.json("plan", INSTR, {"topic": topic})
    plan = {"objective": str(raw.get("objective") or f"Review the literature on {topic}"),
            "research_questions": _strs(raw.get("research_questions"), 6),
            "subtopics": _strs(raw.get("subtopics"), 6),
            "search_queries": _strs(raw.get("search_queries"), 5),
            "information_needed": _strs(raw.get("information_needed"), 8)}
    if topic not in plan["search_queries"]:
        plan["search_queries"].insert(0, topic)
    if not plan["research_questions"]:
        plan["research_questions"] = [f"What is known about {topic}?"]
    ctx.emit(state, "Research Planner", f"{len(plan['research_questions'])} research questions, "
             f"{len(plan['search_queries'])} search queries", "done")
    return {"plan": plan}
