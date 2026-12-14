"""Verify the installation. Exit code 0 only if everything required is working."""
import importlib, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config

REQ = ["requests", "numpy", "pandas", "pypdf", "docx", "reportlab", "openpyxl", "streamlit", "plotly"]
OPT = ["langgraph", "sentence_transformers", "psutil"]


def main() -> int:
    ok = True
    def line(name, good, detail="", required=True):
        nonlocal ok
        print(f"[{'OK' if good else ('FAIL' if required else 'WARN')}] {name} {detail}")
        if required and not good: ok = False
    line("Python >= 3.10", sys.version_info >= (3, 10), sys.version.split()[0])
    for m in REQ:
        try: importlib.import_module(m); line(f"package {m}", True)
        except ImportError: line(f"package {m}", False, "- run setup again")
    for m in OPT:
        try: importlib.import_module(m); line(f"package {m}", True, required=False)
        except ImportError: line(f"package {m}", False, "(optional; a fallback is used)", required=False)
    cfg = config.load_config()
    from src.llm.ollama_manager import ollama_running, list_local_models
    up = ollama_running(cfg["ollama_host"]); line("Ollama service", up, cfg["ollama_host"])
    model = cfg.get("llm_model"); line("Model configured", bool(model), str(model))
    if up and model:
        names = {m["name"] for m in list_local_models(cfg["ollama_host"])}
        line("Model downloaded", model in names or f"{model}:latest" in names)
        from src.llm.ollama_manager import OllamaLLM
        try: line("Test inference", "ready" in OllamaLLM(model, cfg["ollama_host"], timeout=180).text("t", "Reply with the single word: ready", {}).lower())
        except Exception as e: line("Test inference", False, str(e)[:80])
    from src.embeddings.embedding_manager import get_embedder
    e = get_embedder(cfg["embedding_model"]); line("Embedding model", "sentence-transformers" in e.backend, e.backend, required=False)
    free = shutil.disk_usage(config.DATA).free / 1e9; line("Free disk >= 3 GB", free >= 3, f"{free:.1f} GB")
    print("\nAll required checks passed." if ok else "\nSome required checks failed - see above and TROUBLESHOOTING.md.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
