
import streamlit as st
import requests

# ---------------- CONFIG ----------------

API = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="AI Interviewer",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# ---------------- DESIGN ----------------

st.markdown("""
<style>
.stApp {
    background: #0b1020;
    color: #f1f5f9;
}

header {
    visibility: hidden;
}

.block-container {
    padding-top: 2rem;
    max-width: 1250px;
}

.brand {
    font-size: 30px;
    font-weight: 800;
    color: #a78bfa;
}

.subtitle {
    color: #94a3b8;
    font-size: 14px;
}

.panel {
    background: #151d32;
    border: 1px solid #293550;
    padding: 24px;
    border-radius: 16px;
    margin-bottom: 18px;
}

.question {
    font-size: 23px;
    font-weight: 650;
    line-height: 1.6;
    color: #f8fafc;
}

.muted {
    color: #94a3b8;
    font-size: 14px;
}

.metric {
    background: #1c2740;
    border-radius: 12px;
    padding: 15px;
    text-align: center;
}

div.stButton > button {
    background: #7c3aed;
    color: white;
    border: none;
    border-radius: 10px;
    padding: 10px 20px;
    font-weight: 650;
    width: 100%;
}

div.stButton > button:hover {
    background: #6d28d9;
    color: white;
}

[data-testid="stAudioInput"] {
    background: #151d32;
    border-radius: 12px;
    padding: 10px;
}

[data-testid="stMetric"] {
    background: #151d32;
    border: 1px solid #293550;
    padding: 14px;
    border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)


# ---------------- SESSION STATE ----------------

defaults = {
    "session_id": None,
    "candidate_name": "",
    "mode": "genai",
    "difficulty": 3,
    "total_questions": 5,

    "current_question": None,
    "question_audio": None,

    "turn_count": 0,
    "evaluation": None,
    "transcript": None,

    "started": False,
    "completed": False,

    "history": [],
    "audio_key": 0,

    # LiveKit session details
    "livekit_url": None,
    "livekit_token": None,
    "livekit_room": None,
    "livekit_identity": None,
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


def reset_interview():

    for key, value in defaults.items():

        if key == "history":
            st.session_state[key] = []

        else:
            st.session_state[key] = value

    st.rerun()


# ---------------- HELPERS ----------------

def api_error(response):

    try:
        data = response.json()
        return data.get("detail", data)

    except Exception:
        return response.text


def audio_url(path):

    if not path:
        return None

    if path.startswith("http"):
        return path

    return API + path


def normalize_evaluation(evaluation):

    if hasattr(evaluation, "model_dump"):
        return evaluation.model_dump()

    if isinstance(evaluation, dict):
        return evaluation

    try:
        return dict(evaluation)

    except Exception:
        return {}


# ---------------- CREATE INTERVIEW ----------------

def start_new_interview(
    name,
    mode,
    difficulty,
    total_questions,
    resume_file=None,
):

    try:

        with st.spinner("Creating your interview..."):

            # Step 1: Create interview session

            response = requests.post(
                f"{API}/api/v1/sessions",
                json={
                    "candidate_name": name,
                    "mode": mode,
                    "difficulty": difficulty,
                    "total_questions": total_questions,
                },
                timeout=30,
            )

            if response.status_code != 201:

                st.error(
                    f"Session creation failed: "
                    f"{api_error(response)}"
                )
                return

            session = response.json()

            session_id = session["session_id"]

            st.session_state.session_id = session_id
            st.session_state.candidate_name = name
            st.session_state.mode = mode
            st.session_state.difficulty = difficulty
            st.session_state.total_questions = total_questions

                        # Step 2: Upload resume if provided

            if resume_file is not None:

                resume_response = requests.post(
                    f"{API}/api/v1/resumes/{session_id}/upload",
                    files={
                        "file": (
                            resume_file.name,
                            resume_file.getvalue(),
                            "application/pdf",
                        )
                    },
                    timeout=120,
                )

                if not resume_response.ok:
                    st.error(
                        f"Resume upload failed: "
                        f"{api_error(resume_response)}"
                    )
                    return

                st.success("Resume uploaded and processed successfully!")

            # Step 2: Generate interview plan

            plan_response = requests.post(
                f"{API}/api/v1/sessions/{session_id}/plan",
                timeout=120,
            )

            if not plan_response.ok:

                st.error(
                    f"Interview plan failed: "
                    f"{api_error(plan_response)}"
                )
                return

            # Step 3: Start interview

            start_response = requests.post(
                f"{API}/api/v1/sessions/{session_id}/start",
                timeout=120,
            )

            if not start_response.ok:

                st.error(
                    f"Interview start failed: "
                    f"{api_error(start_response)}"
                )
                return

            # Step 4: Generate LiveKit participant token

            livekit_response = requests.post(
                f"{API}/api/livekit/token",
                json={
                    "session_id": session_id,
                },
                timeout=30,
            )

            if not livekit_response.ok:

                st.error(
                    f"LiveKit token generation failed: "
                    f"{api_error(livekit_response)}"
                )
                return

            livekit_data = livekit_response.json()

            # Save LiveKit session details

            st.session_state.livekit_url = (
                livekit_data["server_url"]
            )

            st.session_state.livekit_token = (
                livekit_data["participant_token"]
            )

            st.session_state.livekit_room = (
                livekit_data["room_name"]
            )

            st.session_state.livekit_identity = (
                livekit_data["participant_identity"]
            )

            # Step 5: Save first interview question

            data = start_response.json()

            st.session_state.current_question = data.get(
                "current_question",
                {},
            )

            st.session_state.question_audio = data.get(
                "current_question_audio"
            )

            # Reset interview progress

            st.session_state.started = True
            st.session_state.completed = False

            st.session_state.turn_count = 0
            st.session_state.evaluation = None
            st.session_state.transcript = None

            st.session_state.history = []
            st.session_state.audio_key = 0

            st.rerun()

    except requests.RequestException as error:

        st.error(
            f"Backend connection error: {error}"
        )

    except Exception as error:

        st.error(
            f"Unexpected error: {error}"
        )


# ---------------- SUBMIT VOICE ANSWER ----------------

def submit_voice_answer(audio_file):

    if audio_file is None:

        st.warning(
            "Please record your answer first."
        )
        return

    current_question = (
        st.session_state.current_question or {}
    )

    question = current_question.get(
        "question",
        "",
    )

    try:

        with st.spinner(
            "AI is listening and evaluating your answer..."
        ):

            response = requests.post(
                f"{API}/api/v1/interview/voice-turn",

                data={
                    "session_id": st.session_state.session_id,
                    "question": question,
                },

                files={
                    "file": (
                        "answer.wav",
                        audio_file.getvalue(),
                        "audio/wav",
                    )
                },

                timeout=180,
            )

            if not response.ok:

                st.error(
                    f"Answer submission failed: "
                    f"{api_error(response)}"
                )
                return

            data = response.json()

            transcript = data.get("transcript")
            evaluation = data.get("evaluation")

            st.session_state.transcript = transcript
            st.session_state.evaluation = evaluation

            # Save interview history

            st.session_state.history.append({
                "question": question,
                "transcript": transcript,
                "evaluation": evaluation,
            })

            # Update question count

            st.session_state.turn_count = data.get(
                "turn_count",
                st.session_state.turn_count + 1,
            )

            # Get next question

            next_question = data.get("next_question")

            if next_question:

                st.session_state.current_question = {
                    "question": next_question,
                    "question_number": (
                        st.session_state.turn_count + 1
                    ),
                }

                st.session_state.question_audio = data.get(
                    "next_question_audio"
                )

                st.session_state.audio_key += 1

            else:

                st.session_state.completed = True
                st.session_state.started = False

            st.rerun()

    except requests.RequestException as error:

        st.error(
            f"Voice submission error: {error}"
        )

    except Exception as error:

        st.error(
            f"Unexpected error: {error}"
        )


# ---------------- HEADER ----------------

left, right = st.columns([3, 1])

with left:

    st.markdown(
        '<div class="brand">🎙️ AI INTERVIEWER</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="subtitle">'
        'Intelligent AI-powered mock interview platform'
        '</div>',
        unsafe_allow_html=True,
    )

with right:

    st.markdown(
        '<div style="text-align:right;color:#a78bfa;'
        'font-weight:700;padding-top:12px;">'
        'GENAI INTERVIEW'
        '</div>',
        unsafe_allow_html=True,
    )

st.divider()


# ==================================================
# SETUP SCREEN
# ==================================================

if (
    not st.session_state.started
    and not st.session_state.completed
):

    st.markdown(
        "## Welcome to your AI Interview"
    )

    st.markdown(
        '<p class="muted">'
        'Configure your interview and get ready to begin.'
        '</p>',
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2)

    with col1:

        candidate_name = st.text_input(
            "Candidate Name",
            placeholder="Enter your name",
        )

        mode = st.selectbox(
            "Interview Mode",
            [
                "genai",
                "python",
                "technical",
                "hr",
                "resume",
            ],
        )

    with col2:

        difficulty = st.select_slider(
            "Difficulty Level",

            options=[
                1,
                2,
                3,
                4,
                5,
            ],

            value=3,

            format_func=lambda x: {
                1: "Beginner",
                2: "Easy",
                3: "Medium",
                4: "Hard",
                5: "Expert",
            }[x],
        )

        total_questions = st.selectbox(
            "Number of Questions",
            [2, 5, 8, 10],
            index=1,
        )
        resume_file = st.file_uploader(
        "Upload Resume (Optional)",
        type=["pdf"],
        help="Upload your resume in PDF format to get personalized interview questions.",
    )    

    st.markdown(
        "<br>",
        unsafe_allow_html=True,
    )

    if st.button(
        "🚀 Start Interview",
        use_container_width=True,
    ):

        if len(candidate_name.strip()) < 2:

            st.warning(
                "Please enter a valid candidate name."
            )

        else:

            start_new_interview(
                candidate_name.strip(),
                mode,
                difficulty,
                total_questions,
                resume_file,
            )


# ==================================================
# INTERVIEW ROOM
# ==================================================

elif st.session_state.started:

    st.markdown(
        "## Live Interview Room"
    )

    total = st.session_state.total_questions

    progress = min(
        st.session_state.turn_count / total,
        1.0,
    )

    st.progress(progress)

    st.caption(
        f"Question "
        f"{min(st.session_state.turn_count + 1, total)} "
        f"of {total}"
    )

    left, right = st.columns([1.5, 1])

    # ---------------- AI INTERVIEWER ----------------

    with left:

        st.markdown(
            '<div class="panel">'
            '<div style="color:#a78bfa;font-weight:700;">'
            '🤖 AI INTERVIEWER'
            '</div>'
            '<br>',
            unsafe_allow_html=True,
        )

        current_question = (
            st.session_state.current_question or {}
        )

        question = current_question.get(
            "question",
            "Waiting for question...",
        )

        st.markdown(
            '<div class="question">'
            + str(question)
            + '</div></div>',
            unsafe_allow_html=True,
        )

        # AI question audio

        if st.session_state.question_audio:

            st.markdown(
                "**🔊 Listen to the question**"
            )

            st.audio(
                audio_url(
                    st.session_state.question_audio
                ),
                format="audio/mpeg",
            )

        # Candidate answer

        st.markdown(
            "### 🎤 Your Answer"
        )

        if not hasattr(st, "audio_input"):

            st.error(
                "Your Streamlit version does not support "
                "audio_input. Please update Streamlit."
            )

        else:

            audio_file = st.audio_input(
                "Record your answer",
                key=(
                    f"answer_{st.session_state.audio_key}"
                ),
            )

            if st.button(
                "📤 Submit Answer",
                use_container_width=True,
            ):

                submit_voice_answer(audio_file)

    # ---------------- CANDIDATE CAMERA ----------------

    with right:

        st.markdown(
            '<div class="panel">'
            '<div style="font-weight:700;color:#a78bfa;">'
            '📷 CANDIDATE CAMERA'
            '</div>'
            '<br>',
            unsafe_allow_html=True,
        )

        if hasattr(st, "camera_input"):

            camera = st.camera_input(
                "Capture your photo",
                key="candidate_camera",
            )

            if camera:

                st.image(
                    camera,
                    use_container_width=True,
                )

        else:

            st.info(
                "Camera capture is not available "
                "in this Streamlit version."
            )

        st.markdown(
            "</div>",
            unsafe_allow_html=True,
        )

        # Question counter

        st.markdown(
            f'<div class="metric">'
            f'<div class="muted">'
            f'QUESTIONS COMPLETED'
            f'</div>'
            f'<h2>{st.session_state.turn_count}/{total}</h2>'
            f'</div>',
            unsafe_allow_html=True,
        )

    # ---------------- TRANSCRIPT ----------------

    if st.session_state.transcript:

        st.markdown(
            "### 📝 Your Last Answer"
        )

        st.info(
            st.session_state.transcript
        )

    # ---------------- EVALUATION ----------------

    if st.session_state.evaluation:

        st.markdown(
            "### 📊 AI Evaluation"
        )

        evaluation = normalize_evaluation(
            st.session_state.evaluation
        )

        score = evaluation.get(
            "overall_score",
            0,
        )

        st.metric(
            "Overall Score",
            score,
        )

        score_cols = st.columns(4)

        metrics = [
            ("Correctness", "correctness"),
            ("Relevance", "relevance"),
            ("Completeness", "completeness"),
            ("Clarity", "clarity"),
        ]

        for col, (label, key) in zip(
            score_cols,
            metrics,
        ):

            with col:

                st.metric(
                    label,
                    evaluation.get(key, 0),
                )

        st.write(
            "**Feedback**"
        )

        st.write(
            evaluation.get(
                "feedback",
                "No feedback available.",
            )
        )

        st.write(
            "**Strengths**"
        )

        st.write(
            evaluation.get("strengths", [])
        )

        st.write(
            "**Areas to Improve**"
        )

        st.write(
            evaluation.get("improvements", [])
        )


# ==================================================
# FINAL INTERVIEW REPORT
# ==================================================

elif st.session_state.completed:

    st.markdown(
        "## 🎉 Interview Completed!"
    )

    st.success(
        "Your interview has been completed successfully."
    )

    # ---------------- SCORE SUMMARY ----------------

    if st.session_state.history:

        scores = []

        for item in st.session_state.history:

            evaluation = normalize_evaluation(
                item.get("evaluation") or {}
            )

            try:

                scores.append(
                    float(
                        evaluation.get(
                            "overall_score",
                            0,
                        )
                    )
                )

            except (TypeError, ValueError):

                pass

        if scores:

            average = sum(scores) / len(scores)

            st.metric(
                "Average Interview Score",
                round(average, 2),
            )

        # ---------------- QUESTION HISTORY ----------------

        st.markdown(
            "### Interview Summary"
        )

        for index, item in enumerate(
            st.session_state.history,
            1,
        ):

            with st.expander(
                f"Question {index}"
            ):

                st.write(
                    "**Question:**",
                    item.get("question"),
                )

                st.write(
                    "**Your Answer:**",
                    item.get("transcript"),
                )

                st.write(
                    "**Evaluation:**"
                )

                st.json(
                    normalize_evaluation(
                        item.get("evaluation") or {}
                    )
                )

    # ---------------- LOAD FINAL REPORT ----------------

    if st.session_state.session_id:

        if st.button(
            "📄 Load Final Report",
            use_container_width=True,
        ):

            try:

                response = requests.get(
                    f"{API}/api/v1/reports/"
                    f"{st.session_state.session_id}",
                    timeout=60,
                )

                if response.ok:

                    st.json(
                        response.json()
                    )

                else:

                    st.error(
                        f"Report error: {api_error(response)}"
                    )

            except requests.RequestException as error:

                st.error(
                    str(error)
                )

    # ---------------- NEW INTERVIEW ----------------

    if st.button(
        "🔄 Start New Interview",
        use_container_width=True,
    ):

        reset_interview()


# ---------------- FOOTER ----------------

st.divider()

st.markdown(
    '<div style="text-align:center;color:#64748b;'
    'font-size:12px;">'
    'AI Interviewer • Powered by Python, FastAPI, '
    'LiveKit & Generative AI'
    '</div>',
    unsafe_allow_html=True,
)
