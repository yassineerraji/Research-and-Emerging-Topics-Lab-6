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


def append_message(role: str, content: str) -> None:
    """
    Append a message to the chat history.
    """
    st.session_state.messages.append({"role": role, "content": content})  # type: ignore[attr-defined]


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
    system_prompt = st.sidebar.text_area(
        "System prompt (optional)",
        value="You are a helpful AI assistant.",
        height=100,
        help="Set the assistant behavior.",
    )
    if st.sidebar.button("Clear chat"):
        st.session_state.messages = []  # type: ignore[attr-defined]
        st.experimental_rerun()
    return {
        "model_name": model_name.strip(),
        "temperature": float(temperature),
        "top_p": float(top_p),
        "system_prompt": system_prompt.strip() if system_prompt else "",
    }


def main() -> None:
    st.set_page_config(page_title="Chat with llama3.2", page_icon="🦙")
    st.title("🦙 Chat with a local LLM")
    st.caption("Powered by Ollama • Model: llama3.2:latest")

    ensure_chat_history()
    params = sidebar_controls()

    # Render prior messages
    for message in st.session_state.messages:  # type: ignore[attr-defined]
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    user_prompt = st.chat_input("Type your message")
    if user_prompt:
        append_message("user", user_prompt)
        with st.chat_message("user"):
            st.markdown(user_prompt)

        # Prepare the assistant placeholder to stream tokens
        with st.chat_message("assistant"):
            assistant_placeholder = st.empty()
            accumulated_text = ""

            # Compose messages to send (include system prompt each turn)
            outgoing_messages = convert_to_ollama_messages(params["system_prompt"], st.session_state.messages)  # type: ignore[attr-defined]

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