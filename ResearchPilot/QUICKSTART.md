# Quick start

## Windows
1. Extract the ZIP anywhere (avoid folders needing admin rights).
2. Install **Python 3.10+** from python.org if you don't have it (tick *Add python.exe to PATH*).
3. Double-click `setup.bat`. It will: create `.venv`, install packages, detect your hardware, install Ollama (via winget; if that fails it tells you to use ollama.com/download),
   download and validate the chosen model, download the embedding model (BAAI/bge-small-en-v1.5), create sample data and run a health check.
   First run needs internet and 2-10 GB of disk. Windows may show a permission prompt for the Ollama installer - accept it, then re-run `setup.bat` if it stopped.
4. Double-click `start.bat`. The browser opens at http://localhost:8501.

## First research run
Research Workspace -> type a topic -> choose years / number of papers / sources -> **Start autonomous research**. Watch the agent timeline, then open Dashboard, Literature Review, Evidence Explorer, Research Gaps and Report Studio.
No internet for academic APIs? Upload the PDFs in `data/sample_documents/` (fictional demo papers) to try the analysis/verification features.

## Useful commands
`python scripts/health_check.py` check install - `python scripts/evaluate.py` run the 30-case evaluation - `python -m unittest discover -s tests` run tests - `python scripts/setup.py --model qwen3:8b` force a model.
Optional: copy `.env.example` to `.env` and add your email for faster OpenAlex/Crossref "polite pool" limits.
