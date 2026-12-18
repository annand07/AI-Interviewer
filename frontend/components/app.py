
import streamlit as st

st.set_page_config(
    page_title="AI Interviewer",
    page_icon="🎙️",
    layout="wide",
)

st.title("🎙️ AI Interviewer")
st.subheader("AI-Powered Voice Mock Interview Platform")

st.markdown(
    """
    Welcome to your personal AI mock interview platform.

    Practice technical interviews, answer questions using your voice,
    and receive AI-powered feedback on your performance.
    """
)

st.divider()

st.header("Start Your Interview")

candidate_name = st.text_input(
    "Candidate Name",
    placeholder="Enter your name"
)

mode = st.selectbox(
    "Interview Mode",
    ["GenAI", "Python", "Technical", "HR"]
)

difficulty = st.slider(
    "Difficulty Level",
    min_value=1,
    max_value=5,
    value=3
)

total_questions = st.number_input(
    "Number of Questions",
    min_value=1,
    max_value=20,
    value=5
)

if st.button("Start Interview", type="primary"):
    if not candidate_name.strip():
        st.warning("Please enter your name.")
    else:
        st.success("Your interview configuration is ready!")
        st.write("Candidate:", candidate_name)
        st.write("Mode:", mode)
        st.write("Difficulty:", difficulty)
        st.write("Questions:", total_questions)
