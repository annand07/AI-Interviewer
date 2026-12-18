
import streamlit as st
from mic_component.mic_recorder import mic_recorder

st.set_page_config(page_title="Microphone Test", page_icon="🎤")

st.title("AI Interviewer - Microphone Test")

st.write("Click Start Answer, speak, then remain silent for 2 seconds.")

result = mic_recorder(
    key="mic_test",
    silence_seconds=2,
    max_record_seconds=90,
)

if result:
    if result.get("status") == "completed":
        st.success("Recording completed successfully!")
        st.write("Audio size:", result.get("size"), "bytes")
        st.write("Audio format:", result.get("mime_type"))

    elif result.get("status") == "error":
        st.error(result.get("message"))

