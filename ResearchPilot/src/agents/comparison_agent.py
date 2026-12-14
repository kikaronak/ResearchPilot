"""Agent 5 - Literature Comparison. Numbers come only from verified quotes via regex; nothing is generated."""
from __future__ import annotations
import re
from collections import Counter, defaultdict

METRIC_RX = re.compile(r"(accuracy|precision|recall|f1(?:-score)?|auc|rmse|mae|bleu|rouge(?:-l)?|map)[^\d;.,]{0,20}?(\d{1,3}(?:\.\d+)?)\s*(%?)", re.I)
VALUE_FIRST = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*(%?)\s*(accuracy|precision|recall|f1(?:-score)?|auc)\b", re.I)
NAME_RX = re.compile(r"\b[A-Z][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)*\b")
NOT_NAMES = set("The This We Our A An In On For With Using Dataset Datasets Data Results Result Table Figure However Experiments Experiment".split())
KNOWN_ALGOS = ["cnn", "transformer", "lstm", "random forest", "svm", "resnet", "bert", "mobilenet", "efficientnet", "xgboost", "vit", "gradient boosting"]


def extract_numbers(text: str) -> list[dict]:
    out = []
    for m in METRIC_RX.finditer(text):
        out.append({"metric": m.group(1).lower().replace("-score", ""), "value": float(m.group(2)), "unit": m.group(3) or ""})
    for m in VALUE_FIRST.finditer(text):
        out.append({"metric": m.group(3).lower().replace("-score", ""), "value": float(m.group(1)), "unit": m.group(2)})
    seen, uniq = set(), []
    for o in out:
        k = (o["metric"], o["value"])
        if k not in seen: seen.add(k); uniq.append(o)
    return uniq


def dataset_names(text: str) -> list[str]:
    return [w for w in NAME_RX.findall(text) if w not in NOT_NAMES and len(w) > 2 and not w.isupper() or (w.isupper() and len(w) > 3)]


def _first(a, f):
    items = a["fields"].get(f) or []
    return items[0]["text"] if items else ""


def run(state, ctx):
    ana, lib = state["analyses"], ctx.library.papers
    rows, ds_count, algo_count, metric_count = [], defaultdict(set), defaultdict(set), defaultdict(set)
    results = defaultdict(list)                           # (dataset, metric) -> [(paper_id, value, quote, page)]
    for n, pid in enumerate(state["selected"], 1):
        a = ana.get(pid)
        if not a: continue
        meta = lib[pid]
        verified = lambda f: [i for i in a["fields"].get(f, []) if i.get("verified")]
        ds_txt = " ".join(i["quote"] for i in verified("dataset"))
        algos = sorted({k for k in KNOWN_ALGOS for i in a["fields"].get("algorithms", []) + a["fields"].get("methodology", [])
                        if re.search(rf"\b{re.escape(k)}\b", i["quote"], re.I)})
        nums = [dict(x, quote=i["quote"], page=i["page"]) for i in verified("results") for x in extract_numbers(i["quote"])]
        names = sorted(set(dataset_names(ds_txt)))
        for nm in names: ds_count[nm].add(pid)
        for al in algos: algo_count[al].add(pid)
        for x in nums:
            metric_count[x["metric"]].add(pid)
            for nm in (names or ["(unspecified)"]): results[(nm, x["metric"])].append((pid, x["value"], x["quote"], x["page"]))
        rows.append({"ref": n, "paper_id": pid, "title": meta["title"], "year": meta.get("year"), "evidence_level": a["level"],
                     "objective": _first(a, "objective"), "methodology": _first(a, "methodology"), "datasets": ", ".join(names),
                     "algorithms": ", ".join(algos), "metrics": ", ".join(sorted({x["metric"] for x in nums})),
                     "reported_results": "; ".join(f"{x['metric']} {x['value']}{x['unit']}" for x in nums),
                     "limitations": _first(a, "limitations"), "numbers": nums})
    divergent = []
    for (ds, metric), vals in results.items():
        ids = {v[0] for v in vals}
        if ds != "(unspecified)" and len(ids) >= 2:
            vs = [v[1] for v in vals]
            if max(vs) - min(vs) >= 5:
                divergent.append({"dataset": ds, "metric": metric, "spread": round(max(vs) - min(vs), 2),
                                  "values": [{"paper_id": v[0], "ref": state["selected"].index(v[0]) + 1, "value": v[1],
                                              "quote": v[2], "page": v[3]} for v in vals],
                                  "note": "Same dataset and metric, materially different values. May reflect different splits/settings; not proof of error."})
    by_year = defaultdict(Counter)
    for r in rows:
        if r["year"]:
            for al in (r["algorithms"].split(", ") if r["algorithms"] else []): by_year[r["year"]][al] += 1
    out = {"matrix": rows,
           "common_datasets": sorted([(k, len(v)) for k, v in ds_count.items() if len(v) >= 2], key=lambda x: -x[1]),
           "common_algorithms": sorted([(k, len(v)) for k, v in algo_count.items()], key=lambda x: -x[1]),
           "common_metrics": sorted([(k, len(v)) for k, v in metric_count.items()], key=lambda x: -x[1]),
           "divergent_findings": divergent,
           "trends_by_year": {str(y): dict(c) for y, c in sorted(by_year.items())}}
    ctx.emit(state, "Literature Comparison", f"{len(rows)} papers compared; {len(divergent)} divergent finding(s)", "done")
    return {"comparison": out}
