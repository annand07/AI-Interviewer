import json, os
from pathlib import Path
import requests
import streamlit as st
import streamlit.components.v1 as components

API = os.getenv("API_URL", "http://127.0.0.1:8000")
st.set_page_config(page_title="AI Interviewer", page_icon="🎙️", layout="wide")


def api(method, path, **kw):
    r = requests.request(method, API + path, timeout=180, **kw)
    if not r.ok:
        raise RuntimeError(r.json().get("detail", r.text) if "json" in r.headers.get("content-type", "") else r.text)
    return r


ROOM_HTML = Path(__file__).with_name("live_room.html").read_text(encoding="utf-8")


def room_html(config):
    """Live room page with this interview's LiveKit connection details filled in."""
    data = json.dumps(config).replace("</", "<\\/")  # keep the JSON safe inside <script>
    return ROOM_HTML.replace("__CFG__", data)


def show_report(sid):
    rep = api("GET", f"/api/v1/reports/{sid}").json()
    with st.container(border=True):
        st.subheader(f"{rep['final_assessment']} performance")
        st.caption(f"{rep['candidate_name']}, {rep['interview_mode']} interview, {rep['interview_date']}")
        for col, (name, score) in zip(st.columns(5), rep["average_scores"].items()):
            col.metric(name.replace("_score", "").title(), f"{score}/10")
    summary, answers = st.tabs(["Summary", "Your answers"])
    with summary:
        for name, score in rep["topic_scores"].items():
            st.progress(min(score / 10, 1.0), f"{name}: {score}/10")
        for col, key in zip(st.columns(3), ("strengths", "weaknesses", "improvements")):
            col.markdown(f"**{key.title()}**")
            for item in rep[key]:
                col.markdown(f"- {item}")
    with answers:
        for turn in rep["question_wise_report"]:
            with st.expander(f"{turn['turn_number']}. {turn['question']} ({turn['overall_score']}/10)"):
                st.write("**Answer:**", turn["answer"])
                st.write("**Feedback:**", turn["feedback"])
    st.download_button("Download PDF report", api("GET", f"/api/v1/reports/{sid}/pdf").content,
                       f"interview-{sid[:8]}.pdf", "application/pdf")


@st.fragment(run_every=5)
def progress(sid):
    data = api("GET", f"/api/v1/sessions/{sid}").json()
    done = sum(t["decision"] != "follow_up" for t in data["history"])
    total = data["session"]["total_questions"]
    st.progress(min(done / total, 1.0), f"{done} of {total} questions completed")
    if data["session"]["status"] == "completed":
        show_report(sid)


def main():
    st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;800&display=swap');
h1,h2,h3,p,label,button,input{font-family:Manrope,sans-serif}
.block-container{max-width:1180px;padding-top:2.5rem}
[data-testid=stForm]{background:#fff;border-radius:20px;padding:28px}
</style>""", unsafe_allow_html=True)
    st.sidebar.title("AI Interviewer")
    page = st.sidebar.radio("Menu", ["Live interview", "History"], label_visibility="collapsed")
    st.sidebar.caption("Use headphones and a quiet room for the clearest interview.")
    st.title("Practice interview" if page == "Live interview" else "Past interviews")
    if page == "History":
        rows = api("GET", "/api/v1/sessions").json()
        if not rows:
            return st.info("No interviews yet.")
        s = st.selectbox("Session", rows, format_func=lambda r: f"{r['created_at']} · {r['candidate_name']} · {r['mode']} · {r['status']}")
        if s["status"] == "completed":
            show_report(s["session_id"])
        else:
            st.json(api("GET", f"/api/v1/sessions/{s['session_id']}").json()["history"])
            if s["status"] == "in_progress" and st.button("Resume interview"):
                st.session_state.update(sid=s["session_id"], lk=None)
                st.success("Open Live interview to continue.")
        return
    sid = st.session_state.get("sid")
    if not sid:
        with st.form("setup"):
            left, right = st.columns(2)
            name = left.text_input("Your name")
            mode = right.selectbox("Interview type", ["genai", "python", "technical", "hr", "resume"],
                                   format_func={"genai": "Generative AI", "python": "Python", "technical": "Technical", "hr": "HR", "resume": "Resume based"}.get)
            level = left.slider("Difficulty", 1, 5, 3)
            count = right.slider("Number of questions", 1, 15, 5)
            resume = st.file_uploader("Resume (PDF, optional)", type="pdf")
            st.caption("Your interviewer greets you by name and starts speaking on its own as soon as you press Start. "
                       "Allow the microphone when your browser asks, use headphones, and answer out loud.")
            go = st.form_submit_button("Start interview", type="primary", use_container_width=True)
        if not go:
            return
        if len(name.strip()) < 2 or (mode == "resume" and not resume):
            return st.error("Enter your name. Resume mode also needs a PDF.")
        with st.spinner("Planning your interview..."):
            sid = api("POST", "/api/v1/sessions", json={"candidate_name": name.strip(), "mode": mode,
                      "difficulty": level, "total_questions": count}).json()["session_id"]
            if resume:
                api("POST", f"/api/v1/resumes/{sid}/upload", files={"file": (resume.name, resume.getvalue(), "application/pdf")})
            api("POST", f"/api/v1/sessions/{sid}/plan")
            api("POST", f"/api/v1/sessions/{sid}/start")
        st.session_state.update(sid=sid, lk=None)
    if not st.session_state.get("lk"):
        st.session_state.lk = api("POST", "/api/livekit/token", json={"session_id": sid}).json()
    components.html(room_html(st.session_state.lk), height=700, scrolling=False)
    left, right = st.columns(2)
    if left.button("Reconnect"):
        st.session_state.lk = None
        st.rerun()
    if right.button("New interview"):
        st.session_state.clear()
        st.rerun()
    progress(sid)


try:
    main()
except (RuntimeError, requests.RequestException) as error:
    st.error(f"{error}")
