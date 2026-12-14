#!/usr/bin/env bash
cd "$(dirname "$0")"; . .venv/bin/activate
command -v ollama >/dev/null && ! curl -s localhost:11434/api/tags >/dev/null && (ollama serve >/dev/null 2>&1 &) && sleep 4
python -m streamlit run app.py
