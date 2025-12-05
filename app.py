import os
from typing import List, Dict, Any

import streamlit as st

try:
    import ollama
    from ollama import Client
except Exception:  # pragma: no cover
    ollama = None
    Client = None


def get_ollama_client() -> Client:
    """
    Return a configured Ollama client pointing to the local server.
    Respects OLLAMA_HOST if present (default http://localhost:11434).
    """
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    if Client is None:
        raise RuntimeError(
            "The 'ollama' Python package is not installed. "
            "Install dependencies with: pip install -r requirements.txt"
        )
    return ollama.Client(host=host)


def ensure_chat_history() -> None:
    """
    Initialize Streamlit chat history in session state if not present.
    """
    if "messages" not in st.session_state:
        st.session_state.messages = []  # type: ignore[attr-defined]
    if "suggested_question" not in st.session_state:
        st.session_state.suggested_question = None  # type: ignore[attr-defined]


def append_message(role: str, content: str) -> None:
    """
    Append a message to the chat history.
    """
    st.session_state.messages.append({"role": role, "content": content})  # type: ignore[attr-defined]


@st.cache_data(show_spinner=False)
def load_backend_prompt() -> str:
    """
    Load the persistent backend system prompt from prompt.txt once per app run.
    """
    base_dir = os.path.dirname(os.path.abspath(__file__))
    prompt_path = os.path.join(base_dir, "prompt.txt")
    try:
        with open(prompt_path, "r", encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return "You are a helpful AI assistant."


@st.cache_data(show_spinner=False)
def load_suggested_questions() -> list[str]:
    """
    Parse possible_questions.md and extract numbered question lines.
    """
    import re

    base_dir = os.path.dirname(os.path.abspath(__file__))
    questions_path = os.path.join(base_dir, "possible_questions.md")
    questions: list[str] = []
    try:
        with open(questions_path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                # Match lines like "1. What is ...", possibly preceded by tabs/spaces
                m = re.match(r"^\d+\.\s+(.*)$", line)
                if m:
                    q = m.group(1).strip()
                    if q:
                        questions.append(q)
    except Exception:
        pass
    return questions


def convert_to_ollama_messages(system_prompt: str | None, history: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    Convert Streamlit session history to Ollama chat message format, including optional system prompt.
    """
    messages: List[Dict[str, str]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.extend(history)
    return messages


def stream_ollama_response(
    client: Client,
    model_name: str,
    messages: List[Dict[str, str]],
    options: Dict[str, Any] | None = None,
):
    """
    Yield assistant response chunks from Ollama in a streaming fashion.
    The official python client yields dicts with 'message': {'role', 'content'}.
    We accumulate 'content' as it arrives.
    """
    # The python client supports stream=True to yield incremental chunks.
    for chunk in client.chat(model=model_name, messages=messages, stream=True, options=options or {}):
        # Newer ollama clients deliver incremental content in chunk['message']['content']
        message = chunk.get("message", {})
        content_piece = message.get("content", "")
        if content_piece:
            yield content_piece


def sidebar_controls() -> Dict[str, Any]:
    """
    Render the sidebar controls and return the chosen parameters.
    """
    st.sidebar.header("Model & Settings")
    model_name = st.sidebar.text_input("Model name", value="llama3.2:latest", help="Name of the local Ollama model to use.")
    temperature = st.sidebar.slider("Temperature", min_value=0.0, max_value=1.5, value=0.7, step=0.05)
    top_p = st.sidebar.slider("Top-p", min_value=0.0, max_value=1.0, value=0.9, step=0.05)
    extra_system = st.sidebar.text_area(
        "Additional system instructions (optional)",
        value="",
        height=100,
        help="Optional extra guardrails or persona to append to the backend prompt.",
    )
    if st.sidebar.button("Clear chat"):
        st.session_state.messages = []  # type: ignore[attr-defined]
        st.rerun()
    return {
        "model_name": model_name.strip(),
        "temperature": float(temperature),
        "top_p": float(top_p),
        "extra_system": extra_system.strip() if extra_system else "",
    }


def main() -> None:
    st.set_page_config(page_title="Chat with llama3.2", page_icon="🦙")
    st.title("🦙 Chat with a local LLM")
    st.caption("Powered by Ollama • Model: llama3.2:latest")

    ensure_chat_history()
    params = sidebar_controls()
    backend_prompt = load_backend_prompt()
    combined_system_prompt = backend_prompt
    if params.get("extra_system"):
        combined_system_prompt = f"{backend_prompt}\n\n{params['extra_system']}"

    # Suggested questions panel
    with st.expander("💡 Suggested questions (click to ask)", expanded=False):
        questions = load_suggested_questions()
        if questions:
            # Render as a grid of buttons
            num_cols = 2
            rows = (len(questions) + num_cols - 1) // num_cols
            idx = 0
            for _ in range(rows):
                cols = st.columns(num_cols)
                for c in cols:
                    if idx < len(questions):
                        q = questions[idx]
                        if c.button(q, key=f"suggest_q_{idx}"):
                            st.session_state.suggested_question = q  # type: ignore[attr-defined]
                            st.rerun()
                        idx += 1
        else:
            st.info("No suggested questions found in possible_questions.md.")

    # Render prior messages
    for message in st.session_state.messages:  # type: ignore[attr-defined]
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    user_prompt = st.chat_input("Type your message")
    if not user_prompt and st.session_state.get("suggested_question"):  # type: ignore[attr-defined]
        user_prompt = st.session_state.suggested_question  # type: ignore[attr-defined]
        st.session_state.suggested_question = None  # type: ignore[attr-defined]
    if user_prompt:
        append_message("user", user_prompt)
        with st.chat_message("user"):
            st.markdown(user_prompt)

        # Prepare the assistant placeholder to stream tokens
        with st.chat_message("assistant"):
            assistant_placeholder = st.empty()
            accumulated_text = ""

            # Compose messages to send (include system prompt each turn)
            outgoing_messages = convert_to_ollama_messages(combined_system_prompt, st.session_state.messages)  # type: ignore[attr-defined]

            try:
                client = get_ollama_client()
                options = {
                    "temperature": params["temperature"],
                    "top_p": params["top_p"],
                }
                for token in stream_ollama_response(
                    client=client,
                    model_name=params["model_name"],
                    messages=outgoing_messages,
                    options=options,
                ):
                    accumulated_text += token
                    # Stream live into the placeholder
                    assistant_placeholder.markdown(accumulated_text)
            except Exception as e:  # pragma: no cover
                accumulated_text = f"Could not reach Ollama. Is it running and is the model available?\n\nError: {e}"
                assistant_placeholder.error(accumulated_text)

            # Save assistant message to history
            append_message("assistant", accumulated_text)


if __name__ == "__main__":
    main()