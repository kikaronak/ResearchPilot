from __future__ import annotations
from pathlib import Path
import pandas as pd

COLS = ["ref", "title", "year", "evidence_level", "objective", "methodology", "datasets", "algorithms", "metrics",
        "reported_results", "limitations"]


def matrix_df(matrix: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([{c: r.get(c, "") for c in COLS} for r in matrix], columns=COLS)


def export_matrix(matrix: list[dict], path: str | Path) -> Path:
    path = Path(path); df = matrix_df(matrix); path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".xlsx": df.to_excel(path, index=False, sheet_name="Comparison")
    else: df.to_csv(path, index=False, encoding="utf-8-sig")
    return path
