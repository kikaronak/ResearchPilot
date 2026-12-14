"""Generate the synthetic sample dataset (fictional papers) used by tests, evaluation and demos."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config
from src.evaluation import dataset as D


def main():
    out = config.SAMPLES_DIR
    for p in D.CORPUS:
        (out / f"{p['id']}_synthetic.pdf").write_bytes(D.make_pdf_bytes(p))
    (out / "catalog.json").write_text(json.dumps(D.catalog_records(), indent=1), encoding="utf-8")
    (out / "README.txt").write_text("These 12 PDFs and catalog.json are FICTIONAL, template-generated papers with known ground truth, "
                                    "used for tests and evaluation. They are not real research. Upload any of them in the Research Workspace to try the app offline.\n")
    print(f"Wrote {len(D.CORPUS)} sample PDFs to {out}")


if __name__ == "__main__":
    main()
