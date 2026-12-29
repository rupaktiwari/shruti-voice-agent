# API_URL = "https://wandererupak-shruti.hf.space"
import base64
import uuid
from pathlib import Path

import requests
import streamlit as st
import streamlit.components.v1 as components

API_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="Shruti", page_icon="🎙️", layout="centered")

# The big mic lives in mic_component/index.html, next to this file
big_mic = components.declare_component(
    "big_mic", path=str(Path(__file__).parent / "mic_component")
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Mukta:wght@400;700&display=swap');
    .stApp { background: radial-gradient(circle at 50% 22%, #2A1F5C 0%, #110D2B 55%, #0A0818 100%); color: #EDEBFF; }
    header[data-testid="stHeader"] { background: transparent; }
    .stApp p, .stApp h1, .stApp label, .stApp summary { color: #EDEBFF; font-family: 'Mukta', sans-serif; }
    section[data-testid="stSidebar"] { background: #15102F; }
    .hero { text-align: center; }
    .hero h1 { font-size: 3.4rem; margin: 0; padding: 0; }
    .hero p { opacity: .7; font-size: 1.1rem; }
    .bubble { padding: 12px 18px; border-radius: 22px; margin: 8px 0; max-width: 85%; width: fit-content; white-space: pre-wrap; font-size: 1.08rem; }
    .you { background: #6C5CE7; margin-left: auto; border-bottom-right-radius: 6px; }
    .shruti { background: #231B4D; border-bottom-left-radius: 6px; }
    .stButton button { border-radius: 999px; background: #231B4D; border: 1px solid #4B3F8F; color: #EDEBFF; }
    .stButton button:hover { border-color: #A99BFF; color: #fff; }
    .stButton button[kind="primary"] { background: #6C5CE7; border-color: #6C5CE7; }
    </style>
    """,
    unsafe_allow_html=True,
)

defaults = {
    "messages": [],
    "thread_id": f"v1-{uuid.uuid4().hex}",
    "pending_transcript": None,
    "pending_audio": None,
    "last_id": None,
    "autoplay": None,
    "selected_document_id": None,
    "selected_document_name": None,
    "uploaded_document_signature": None,
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value
state = st.session_state


def api(method, path, **kwargs):
    """Call the backend. Shows an error and returns None if it fails."""
    try:
        response = requests.request(method, f"{API_URL}{path}", timeout=300, **kwargs)
        response.raise_for_status()
        return response
    except requests.exceptions.RequestException as error:
        st.error(f"Couldn't reach Shruti ({path}): {error}")
        return None


def synthesize_speech(text):
    if not text.strip():
        return None
    response = api("POST", "/tts", json={"text": text.strip()})
    return response.content if response else None


def clear_pending():
    state.pending_transcript = None
    state.pending_audio = None


def send_to_shruti(speak):
    transcript = state.pending_transcript
    payload = {"transcript": transcript, "thread_id": state.thread_id}
    if state.selected_document_id is not None:
        payload["document_id"] = state.selected_document_id
    with st.spinner("Shruti is thinking…"):
        response = api("POST", "/converse", json=payload)
    if response is None:
        return
    result = response.json()
    reply = {"role": "assistant", "content": result.get("answer", ""),
             "route": result.get("route", ""), "audio": None,
             "citations": result.get("citations", [])}
    if speak:
        with st.spinner("Finding her voice…"):
            reply["audio"] = synthesize_speech(reply["content"])
    state.messages.append({"role": "user", "content": transcript, "audio": state.pending_audio})
    state.messages.append(reply)
    state.autoplay = len(state.messages) - 1
    clear_pending()
    st.rerun()


# ---------------- sidebar ----------------
with st.sidebar:
    if st.button("➕ New conversation", type="primary", use_container_width=True):
        state.messages = []
        state.thread_id = f"v1-{uuid.uuid4().hex}"
        clear_pending()
        st.rerun()

    speak_replies = st.toggle("Speak replies aloud", value=True)
    hands_free = st.toggle("Send without checking", value=False)

    st.markdown("### Documents")
    uploaded = st.file_uploader(
        "Upload PDF or TXT",
        type=["pdf", "txt"],
        key="document_uploader",
    )
    if uploaded is not None:
        signature = (uploaded.name, len(uploaded.getvalue()))
        if state.uploaded_document_signature == signature:
            pass
        else:
            response = api(
                "POST",
                "/ingest/document",
                files={"file": (uploaded.name, uploaded.getvalue(), uploaded.type)},
            )
            if response:
                document = response.json()
                state.selected_document_id = document["document_id"]
                state.selected_document_name = document["filename"]
                state.uploaded_document_signature = signature
                st.success(f"Uploaded {document['filename']} ({document['chunk_count']} chunks)")
                st.rerun()

    try:
        documents_response = requests.get(f"{API_URL}/ingest/documents", timeout=10)
        documents_response.raise_for_status()
        documents = documents_response.json()
    except (requests.exceptions.RequestException, ValueError):
        documents = []

    if state.selected_document_name:
        st.caption(f"Chatting with: {state.selected_document_name}")
        if st.button("Use general chat", use_container_width=True):
            state.selected_document_id = None
            state.selected_document_name = None
            st.rerun()

    for document in documents:
        selected = document["document_id"] == state.selected_document_id
        label = ("📄 " if selected else "📎 ") + document["filename"]
        col_select, col_delete = st.columns([4, 1])
        if col_select.button(label, key=f"doc_{document['document_id']}",
                             use_container_width=True):
            state.selected_document_id = document["document_id"]
            state.selected_document_name = document["filename"]
            st.rerun()
        if col_delete.button("×", key=f"delete_doc_{document['document_id']}",
                             help="Delete document"):
            response = api("DELETE", f"/ingest/documents/{document['document_id']}")
            if response:
                if state.selected_document_id == document["document_id"]:
                    state.selected_document_id = None
                    state.selected_document_name = None
                st.rerun()

    st.caption("Past conversations")
    try:
        threads = requests.get(f"{API_URL}/conversations", timeout=10).json()
    except (requests.exceptions.RequestException, ValueError):
        threads = []
    if not threads:
        st.caption("No conversations yet")

    for thread in threads:
        tid = thread["thread_id"]
        icon = "👉 " if tid == state.thread_id else "💬 "
        if st.button(icon + (thread["title"] or "(empty)"), key=f"thread_{tid}",
                     use_container_width=True):
            history = api("GET", f"/conversations/{tid}")
            if history:
                state.thread_id = tid
                state.messages = [
                    {"role": m["role"], "content": m["content"],
                     "route": m.get("route"), "citations": m.get("citations", []),
                     "audio": None}
                    for m in history.json()
                ]
                clear_pending()
                st.rerun()

    st.caption("V2 is an experimental streaming ASR, still in progress. It can behave erratically.")


# ---------------- hero + mic ----------------
st.markdown(
    '<div class="hero"><h1>श्रुति</h1>'
    "<p>Speak Nepali. Shruti listens and talks back.</p></div>",
    unsafe_allow_html=True,
)

recording = big_mic(done=state.last_id, key="mic", default=None)

if recording and recording["id"] != state.last_id:
    state.last_id = recording["id"]
    audio_bytes = base64.b64decode(recording["audio"])
    response = api("POST", "/transcribe",
                   files={"file": ("audio.wav", audio_bytes, "audio/wav")})
    if response:
        transcript = response.json().get("transcription", "").strip()
        if transcript:
            state.pending_transcript = transcript
            state.pending_audio = audio_bytes
        else:
            st.toast("I didn't hear any speech. Tap the mic and try again.", icon="🔇")
        st.rerun()  # also resets the mic to "Tap to speak"

# ---------------- transcript check ----------------
if state.pending_transcript:
    if hands_free:
        send_to_shruti(speak_replies)

    st.code(state.pending_transcript, language=None, wrap_lines=True)
    col_send, col_discard = st.columns(2)
    if col_send.button("➤ Send", type="primary", use_container_width=True):
        send_to_shruti(speak_replies)
    if col_discard.button("↺ Record again", use_container_width=True):
        clear_pending()
        st.rerun()


# ---------------- conversation, newest first ----------------
def show(i, message):
    who = "you" if message["role"] == "user" else "shruti"
    safe = (message["content"].replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace("\n", "<br>"))
    st.markdown(f'<div class="bubble {who}">{safe}</div>', unsafe_allow_html=True)

    if message.get("audio"):
        st.audio(message["audio"], format="audio/wav", autoplay=state.autoplay == i)
    elif who == "shruti" and st.button("🔊 Listen", key=f"speak_{i}"):
        with st.spinner("Finding her voice…"):
            audio = synthesize_speech(message["content"])
        if audio:
            message["audio"] = audio
            state.autoplay = i
            st.rerun()

    if who == "shruti" and message.get("route"):
        st.caption(f"Route: {message['route']}")
    if who == "shruti" and message.get("citations"):
        with st.expander("Document sources"):
            for citation in message["citations"]:
                st.caption(
                    f"{citation['filename']} · chunk {citation['chunk_index']}"
                )
                st.write(citation["text"])


# pair each question with its answer, latest pair on top
turns = []
for i, message in enumerate(state.messages):
    if message["role"] == "user" or not turns:
        turns.append([])
    turns[-1].append((i, message))

for turn in reversed(turns):
    for i, message in turn:
        show(i, message)

state.autoplay = None