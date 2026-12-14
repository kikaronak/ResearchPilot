"""Deterministic, rule-based stand-in for an LLM.

NOT a language model. It exists so that (a) the test-suite and evaluation harness run offline and
reproducibly, and (b) users may opt in to a degraded local mode. Everything it outputs is copied
from the source text, so evidence quotes are always verifiable.
"""
from __future__ import annotations
import re
from src.llm.ollama_manager import BaseLLM

FIELD_PATTERNS = {
    "objective": r"\b(this (paper|study|work)|we) (aims?|propos\w+|present\w*|investigat\w+|introduc\w+)\b",
    "problem": r"\b(problem|challenge|difficult\w*|existing (methods|approaches) (fail|struggle))\b",
    "methodology": r"\b(method\w*|approach|architecture|pipeline|framework|we (train|fine-tune|design|use))\b",
    "dataset": r"\b(dataset|data set|corpus|benchmark|samples?)\b",
    "algorithms": r"\b(cnn|transformer|lstm|random forest|svm|resnet|bert|mobilenet|efficientnet|xgboost|gradient boosting|vit)\b",
    "experimental_setup": r"\b(epochs?|learning rate|batch size|split|cross-validation|gpu|optimizer)\b",
    "metrics": r"\b(accuracy|precision|recall|f1|auc|rmse|mae|bleu|rouge)\b",
    "results": r"\b(achiev\w+|obtain\w+|result\w*|outperform\w*|reach\w*)\b.*\d",
    "limitations": r"\b(limitation\w*|however|fails?|only (evaluated|tested)|restricted to|does not (generali[sz]e|handle))\b",
    "future_scope": r"\b(future (work|research|directions?)|we plan|will explore|further (work|research))\b",
    "contributions": r"\b(contribut\w+|novel|first to|we show)\b",
}
_RX = {k: re.compile(v, re.I) for k, v in FIELD_PATTERNS.items()}
STOP = set("the a an of and in to for on with is are was were by from as at that this it be we our using based".split())


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", re.sub(r"\s+", " ", text)) if len(s.strip()) > 25]


def toks(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP and len(w) > 2}


class ExtractiveLLM(BaseLLM):
    name = "extractive-rules (not an LLM)"

    def json(self, task, instructions, payload, retries=2):
        return getattr(self, f"_t_{task}")(payload)

    def text(self, task, instructions, payload):
        return self._t_section(payload)["text"]

    # ---- tasks --------------------------------------------------------------------
    def _t_plan(self, p):
        topic = p["topic"].strip()
        words = [w for w in re.findall(r"[A-Za-z0-9-]+", topic) if w.lower() not in STOP]
        core = " ".join(words[:6])
        return {
            "objective": f"Survey and compare published research on {topic}.",
            "research_questions": [
                f"What approaches have been proposed for {topic}?",
                f"Which datasets and evaluation metrics are used in work on {topic}?",
                f"What performance do the reported methods achieve, and how comparable are they?",
                f"What limitations and open problems do the authors report for {topic}?"],
            "subtopics": [f"{core} methods", f"{core} datasets", f"{core} evaluation", f"{core} limitations"],
            "search_queries": [topic, f"{core} survey", f"{core} deep learning", f"{core} benchmark dataset"],
            "information_needed": ["methodology", "datasets", "metrics", "results", "limitations"],
        }

    def _t_analyze_paper(self, p):
        fields: dict[str, list] = {k: [] for k in FIELD_PATTERNS}
        for page in p["pages"]:
            for s in sentences(page["text"]):
                for k, rx in _RX.items():
                    if rx.search(s) and len(fields[k]) < 3 and not any(s == e["quote"] for e in fields[k]):
                        fields[k].append({"text": s, "quote": s, "page": page["page"]})
        return {"fields": fields}

    def _t_section(self, p):
        facts = p.get("facts", [])
        lines = [f"{f['text'].rstrip('.')} [{f['ref']}]." if f.get("ref") else f["text"] for f in facts[:12]]
        return {"text": " ".join(lines) if lines else "Insufficient evidence in the collected papers for this section."}

    def _t_gaps(self, p):
        out = []
        for lim in p.get("limitations", [])[:8]:
            out.append({"title": "Limitation reported in the literature", "description": lim["text"],
                        "why_it_matters": "Authors flag this as a constraint on their conclusions.",
                        "refs": [lim["ref"]], "type": "literature-supported",
                        "research_question": "How can this limitation be addressed experimentally?",
                        "approach": "Design a follow-up study that directly targets the reported limitation."})
        return {"gaps": out}

    def _t_judge_claim(self, p):
        a, b = toks(p["claim"]), toks(p["evidence"])
        score = len(a & b) / max(1, len(a))
        return {"verdict": "supported" if score >= 0.6 else "unsupported", "score": round(score, 2)}
