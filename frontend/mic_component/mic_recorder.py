
from pathlib import Path
import streamlit.components.v1 as components

COMPONENT_DIR = Path(__file__).parent

_component = components.declare_component(
    "ai_interview_mic_recorder",
    path=str(COMPONENT_DIR),
)


def mic_recorder(
    key=None,
    silence_seconds=2.0,
    max_record_seconds=90,
):
    return _component(
        silence_seconds=silence_seconds,
        max_record_seconds=max_record_seconds,
        key=key,
        default=None,
    )
