# Streamlit Chat with Ollama (llama3.2:latest)

A minimal Streamlit interface to chat with a local LLM served by Ollama. Defaults to the `llama3.2:latest` model.

## Prerequisites

- Python 3.9+
- [Ollama](https://ollama.com) installed and running locally
- The model pulled locally (you mentioned: `llama3.2:latest`)

```bash
# If you haven't yet:
ollama serve                 # starts the local server (port 11434 by default)
ollama pull llama3.2:latest  # ensure the model is available
```

If the Ollama server is not on the default host, set:

```bash
export OLLAMA_HOST="http://localhost:11434"
```

## Setup

```bash
pip install -r requirements.txt
```

## Run

```bash
streamlit run app.py
```

Then open the URL Streamlit prints (usually `http://localhost:8501`).

## Features

- Chat UI with memory (session-based)
- Streaming responses from the model
- Sidebar controls:
  - Model name (defaults to `llama3.2:latest`)
  - Temperature and Top-p
  - Optional additional system instructions
  - Clear chat

## Backend system prompt (mini-RAG)

This app always sends a persistent backend system prompt to the LLM that acts as a lightweight RAG context with instructions plus a small embedded dataset.

- The backend prompt is loaded from `prompt.txt`.
- Your typed question is coupled with this backend prompt on every request (sent as a `system` message).
- You can optionally append extra guardrails or persona via the sidebar field “Additional system instructions (optional)”.

To customize the knowledge and rules the assistant follows, edit `prompt.txt` and save; Streamlit will reload it automatically on rerun.

## Suggested questions panel

To help users discover what the dataset can answer, the main interface provides a collapsible “Suggested questions” panel. Questions are sourced from `possible_questions.md`.

- Click any question to auto-ask it in the chat.
- To change or expand the list, edit `possible_questions.md`.

## Troubleshooting

- If you see an error about connecting to Ollama:
  - Make sure the server is running: `ollama serve`
  - Confirm the host/port: `echo $OLLAMA_HOST` (default is `http://localhost:11434`)
  - Verify the model exists: `ollama list`
  - Try a quick curl: `curl http://localhost:11434/api/tags`

## Notes

- The app uses the official `ollama` Python client and streams tokens for a responsive UX.
- All chat history is kept in memory for the current browser session only.