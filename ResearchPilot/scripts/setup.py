"""One-shot setup: hardware check -> Ollama -> model download+validation -> embedding model -> samples -> health check."""
import argparse, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-model", action="store_true"); ap.add_argument("--model", help="force an Ollama tag instead of auto-selection")
    a = ap.parse_args()
    print("== ResearchPilot AI setup ==")
    from src.llm.model_selector import detect_hardware, select_model
    hw = detect_hardware(config.DATA); rec = select_model(hw)
    print(f"Detected: {hw.os} | {hw.cpu_cores} CPU threads | {hw.ram_gb} GB RAM | GPU: {hw.gpu_name or 'none'} "
          f"({hw.gpu_vram_gb or 0} GB VRAM) | {hw.disk_free_gb} GB free disk | Ollama installed: {hw.ollama_installed}")
    print(f"Recommended model tier: {rec.tier} -> {rec.tag} (~{rec.approx_download_gb} GB download, licence {rec.licence})")
    model_ok = True
    if not a.skip_model:
        from src.llm.model_installer import setup_model
        res = setup_model(force_tag=a.model)
        model_ok = bool(res.get("model"))
        if not model_ok: print(f"\n!! Model setup incomplete: {res.get('error')}\nFix the issue above, then run setup again (finished downloads are kept).")
    cfg = config.load_config()
    print(f"\nPreparing embedding model {cfg['embedding_model']} (downloaded once, then cached)...")
    try:
        from src.embeddings.embedding_manager import STEmbedder
        STEmbedder(cfg["embedding_model"]); print("Embedding model ready.")
    except Exception as e:
        print(f"!! Embedding model not available ({type(e).__name__}: {e}). Check your internet connection and re-run setup.")
    subprocess.run([sys.executable, str(config.ROOT / "scripts" / "make_samples.py")], check=False)
    print("\n== Health check =="); rc = subprocess.run([sys.executable, str(config.ROOT / "scripts" / "health_check.py")]).returncode
    print("\nSetup finished. Run start.bat to open the app." if rc == 0 and model_ok else "\nSetup finished with problems (see above).")
    return 0 if rc == 0 and model_ok else 1


if __name__ == "__main__":
    sys.exit(main())
