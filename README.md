# AI Research Agent

A Python-based research workspace that searches academic records and presents relevant results in a modern web interface.

## Features

- Live academic search using OpenAlex
- Crossref fallback support
- Relevance-based result ranking
- Author, year, source, summary, and DOI metadata
- Sorting and copy actions
- Responsive dark interface
- Persistent JSON result storage
- Local Qwen 3.5 AI summaries through Ollama
- Chat and Jarvis-style coding agent
- Browser voice input

## Run locally

```powershell
Set-Location D:\AI_Agent_Project
$env:PYTHONPATH="D:\AI_Agent_Project\src"
.\.venv\Scripts\python.exe -m research_agent.web_server
```

Open `http://127.0.0.1:8000`.

For AI summaries, install Ollama and run the local model:

```powershell
ollama pull qwen3.5:4b
```

## Run tests

```powershell
$env:PYTHONPATH="D:\AI_Agent_Project\src"
.\.venv\Scripts\python.exe -m pytest -q
```