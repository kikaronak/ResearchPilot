# Troubleshooting

| Symptom | Fix |
|---|---|
| "Python not found" | Install Python 3.10+ from python.org, tick *Add to PATH*, reopen the window. |
| Package install fails | Check internet/proxy; re-run `setup.bat` (finished packages are skipped). On very old Windows try `python -m pip install -U pip`. |
| Ollama install failed / needs admin | Install manually from https://ollama.com/download, then re-run `setup.bat`. |
| "Ollama service did not start" | Open the Ollama app once, or run `ollama serve` in a terminal. |
| Model download interrupted | Re-run `setup.bat`; Ollama resumes and skips completed layers. |
| App says "No local model is configured" | Settings page -> *Run automatic model setup*. |
| Out of memory / very slow | Settings -> change model to a smaller tier (`qwen3:4b` or `qwen3:1.7b`); close other apps; reduce papers to retrieve. |
| "Embedding model unavailable" / lexical fallback warning | `pip install sentence-transformers`, then re-run setup (needs internet once). |
| A paper shows *unavailable* | Expected: no open-access PDF exists. It is analysed from its abstract only. Upload the PDF yourself if you have legal access. |
| Scanned PDF rejected | OCR is not included; use a text-based PDF. |
| Source unreachable warning | OpenAlex/arXiv/Crossref were offline or rate-limited; the run continues with the other sources. |
| Changed embedding model, search errors | Delete `data/vectorstore` and `data/cache/pages`, then re-run; vectors from different models are incompatible. |
| `python scripts/health_check.py` | Prints which component is failing. |
