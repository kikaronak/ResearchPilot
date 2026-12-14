# Architecture

```
Topic -> [1 Planner] -> [2 Search] -> [3 Acquisition] -> [4 Paper Understanding] -> [5 Comparison]
      -> [6 Evidence Verification] -> [7 Research Gaps] -> [8 Report] -> [6 again: verify report citations]
```
Orchestration: `src/orchestration/graph.py` builds a LangGraph `StateGraph` (nodes = agents, shared `ResearchState`). If LangGraph is not installed an equivalent sequential runner executes the same nodes (the build sandbox used this path; `state["engine"]` records which ran). `workflow.py` handles cancellation (`Ctx.cancel`), timing and persistence of run summaries.

## Design rules that make outputs trustworthy
* **Quotes are checked by code, not by the LLM.** Agent 4 asks the model for an exact quote + page per extracted fact; `quote_in_pages` then confirms the quote exists in the real page text and overwrites the page number with where it truly is. Unverifiable items are marked `verified=False`, excluded from the matrix, report and gaps.
* **Numbers are never generated.** The comparison agent extracts metric values with regex from verified quotes only. Divergent results on the same dataset+metric (>=5 points) are reported as *divergent*, with the quotes, not as errors.
* **References are rebuilt from stored metadata** (`reporting/citations.py`); `[n]` markers outside 1..N are stripped from LLM text; the report verifier flags invalid references, uncited factual sentences, numbers absent from the cited paper, and low lexical support.
* **Gaps** are `literature-supported` (valid reference numbers + quotes) or explicitly `analytical-hypothesis`.
* **Access:** only `pdf_url`s that OpenAlex marks open-access or arXiv are fetched; everything else is recorded as *unavailable* and analysed from the abstract only (flagged `abstract-only`). URLs pass an SSRF guard; PDFs pass magic-byte/size/EOF checks and must parse before being kept; SHA-256 prevents duplicates.
* **Untrusted text:** page text is scanned for instruction-like phrases (`prompt_protection.py`), redacted before reaching the model, wrapped as data, and the system prompt forbids following it. Affected papers get an `injection-flagged` tag.

## RAG
Recursive splitter (default 900 chars / 150 overlap, per page so every chunk has a page number) -> `BAAI/bge-small-en-v1.5` via sentence-transformers -> NumPy exact-cosine store persisted in `data/vectorstore` -> hybrid retrieval (dense + BM25 fused with Reciprocal Rank Fusion) -> optional cross-encoder rerank. Metadata kept: title, authors, year, DOI, URL, PDF name, page, chunk id. Indexing is idempotent per paper, so restarts do not reprocess.
Deviation from the brief: a NumPy store is used instead of FAISS/Chroma (exact search, no native dependency, ample for tens of thousands of chunks).

## Model layer
`model_selector.py` (hardware -> tier), `model_installer.py` (install Ollama, start service, pull, validate inference/JSON/tools, save config, fallback chain), `ollama_manager.py` (`/api/chat` client with JSON-mode and retry). `extractive_llm.py` is a rule-based stand-in used only by tests/evaluation or if the user sets `allow_extractive_fallback`.
