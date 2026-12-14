# ResearchPilot AI - Autonomous Research & Evidence Intelligence Platform

A local, multi-agent research assistant. Enter a topic; eight agents plan the research, search OpenAlex / arXiv / Crossref,
download **legally open-access** PDFs (or use your uploads), extract structured findings with page-level quotes, compare papers,
verify every claim against the source text, find research gaps and write an IEEE/APA literature review (DOCX/PDF/XLSX/CSV).

All language-model inference runs **locally through Ollama**. No API key is needed. No cloud LLM is ever used as a fallback.

## Quick start (Windows)
1. Extract the ZIP. 2. Double-click **setup.bat** (installs Python packages, Ollama, picks + downloads a model for your hardware, downloads the embedding model, runs health checks). 3. Double-click **start.bat**. Details: `QUICKSTART.md`.
Linux/macOS: `./setup.sh` then `./start.sh`.

## Why the model is not inside the ZIP
Model weights are 1.4-9 GB, the right size depends on the user's RAM/GPU, and the licence terms are the publisher's to distribute.
`setup.bat` therefore detects the computer, chooses a tier, downloads **once** through Ollama and keeps it cached (re-running setup never re-downloads).

| Tier | Trigger | Model (Ollama tag) | ~Download |
|---|---|---|---|
| high | >=24 GB RAM or >=12 GB VRAM | `qwen3:14b` | 9.3 GB |
| medium | >=12 GB RAM or >=8 GB VRAM | `qwen3:8b` | 5.2 GB |
| low | >=6 GB RAM | `qwen3:4b` | 2.6 GB |
| minimal | otherwise | `qwen3:1.7b` | 1.4 GB |

Each candidate must pass three live checks (plain inference, structured JSON, tool-calling) before it is saved; if it fails, the next smaller tier is tried.
Qwen3 models are published as open-weight under Apache-2.0 (check the model card yourself before redistributing). "Open-weight" is not "open-source": training data/code are not released.

## What is verified vs. not (be honest in demos)
See `EVALUATION.md` and `tests/TEST_RESULTS.txt`. In short: the retrieval/ingestion/verification/reporting pipeline is covered by 46 automated tests and a 30-case synthetic evaluation.
The live API clients, Ollama installer, real embedding model, LangGraph engine and Streamlit UI could not be exercised in the build sandbox (no network) - they are implemented but you should run `setup` and `scripts/health_check.py` on your machine.

## Layout
`app.py` UI entry - `src/agents` the 8 agents - `src/orchestration` graph/state/workflow - `src/search` API clients - `src/ingestion` PDF+chunking -
`src/retrieval` vector store/hybrid retriever/reranker - `src/llm` hardware detection, model selection, installer, Ollama client - `src/reporting` DOCX/PDF/XLSX/citations -
`src/evaluation` synthetic dataset + metrics - `src/security` validation + prompt-injection defence - `tests/` - `scripts/`.

