"""Run the 30-case evaluation. Default: rule-based extractor (no LLM needed). Use --ollama to evaluate the real local model."""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config
from src.evaluation.evaluator import run_all

ap = argparse.ArgumentParser(); ap.add_argument("--ollama", action="store_true", help="use the configured local Ollama model")
a = ap.parse_args()
llm = None
if a.ollama:
    from src.llm.ollama_manager import get_llm
    llm = get_llm(config.load_config())
r = run_all(llm=llm)
print(f"{r['n_cases']} cases | LLM: {r['llm']} | embedder: {r['embedder']}")
for k, v in r["summary"].items(): print(f"  {k:48s} {v}")
