import asyncio, logging, os, re
from dotenv import load_dotenv
from livekit.agents import Agent, AgentServer, AgentSession, JobContext, StopResponse, cli, room_io, stt
from livekit.plugins import silero

from app.api.routes.interview import process_interview_turn
from app.db.database import get_connection, init_db
from app.models.interview_turn import InterviewTurnRequest
from livekit_agent.custom_stt import WhisperSTT
from livekit_agent.custom_tts import EdgeTTS

load_dotenv()
log = logging.getLogger("ai-interviewer")
INTERVIEWER = os.getenv("INTERVIEWER_NAME", "Alex")
TOPICS = {"genai": "Generative AI", "python": "Python", "technical": "technical",
          "hr": "HR", "resume": "resume based"}
TRANSITIONS = {"follow_up": "Thank you. One quick follow up. ", "next_question": "Thank you. Next question. "}


def first_name(full_name):
    """'rahul sharma' -> 'Rahul', so the interviewer can say the candidate's name."""
    parts = (full_name or "").split()
    return parts[0][:1].upper() + parts[0][1:] if parts else "there"


def intro_text(state):
    """Spoken as soon as the candidate joins: greets by name, says who the interviewer is."""
    total = state["total"]
    return (f"Hello {first_name(state['name'])}, welcome! I am {INTERVIEWER}, your AI interviewer. "
            f"This is your {TOPICS.get(state['mode'], state['mode'])} interview, with {total} "
            f"question{'s' if total != 1 else ''}. Take your time and answer naturally. "
            "You can interrupt me at any moment. Let us begin.")


def closing_text(state):
    return (f"That completes your interview, {first_name(state['name'])}. Thank you. "
            "Your report is now ready.")


def load_state(sid):
    """Current question, rebuilt from the database so a reconnect resumes correctly."""
    db = get_connection()
    try:
        s = db.execute("SELECT * FROM interview_sessions WHERE session_id=?", (sid,)).fetchone()
        if not s:
            return None
        turns = db.execute("SELECT decision,next_question FROM interview_turns WHERE session_id=? "
                           "ORDER BY turn_number", (sid,)).fetchall()
        number = 1 + sum(t["decision"] != "follow_up" for t in turns)
        if turns and turns[-1]["decision"] == "follow_up":
            question = turns[-1]["next_question"]
        else:
            row = db.execute("SELECT question FROM interview_questions WHERE session_id=? AND "
                             "question_number=?", (sid, number)).fetchone()
            question = row["question"] if row else ""
        return {"status": s["status"], "number": min(number, s["total_questions"]),
                "total": s["total_questions"], "question": question,
                "name": s["candidate_name"], "mode": s["mode"], "answered": len(turns)}
    finally:
        db.close()


class Interviewer(Agent):
    def __init__(self, sid, room):
        super().__init__(instructions="Interviewer")
        self.sid, self.room, self.busy, self.task = sid, room, False, None
        self.extra, self.done = [], asyncio.Event()
        self.ready = False    # False while the introduction plays: speech then is not an answer
        self.nudged = False   # one gentle "take your time" per question

    async def publish(self, phase):
        s = load_state(self.sid)
        await self.room.local_participant.set_attributes({
            "phase": phase, "question": "" if phase == "intro" else s["question"],
            "progress": f"{s['number']}/{s['total']}",
            "interviewer": INTERVIEWER, "candidate": first_name(s["name"])})

    async def greet(self):
        """Introduce the interviewer by name and greet the candidate by name, then continue."""
        await self.publish("intro")
        await self.session.say(intro_text(load_state(self.sid)), allow_interruptions=False)
        self.ready = True

    async def ask(self, prefix=""):
        s = load_state(self.sid)
        self.ready, self.nudged = True, False
        await self.publish("listening")
        self.session.say(prefix + s["question"], allow_interruptions=True)

    def nudge(self):
        """The candidate has been quiet for a while: reassure once, offer a repeat."""
        if (self.ready and not self.busy and not self.nudged and not self.done.is_set()
                and load_state(self.sid)["status"] == "in_progress"):
            self.nudged = True
            self.session.say("Take your time, I am listening. If you like, say repeat "
                             "and I will ask the question again.", allow_interruptions=True)

    async def on_user_turn_completed(self, turn_ctx, new_message):
        text = (new_message.text_content or "").strip()
        words = text.split()
        if not self.ready:
            pass  # greeting or other speech during the introduction is not an answer
        elif self.busy:
            self.extra.append(text)  # spoken during evaluation: keep it
        elif load_state(self.sid)["status"] == "in_progress":
            if len(words) <= 6 and re.search(r"\brepeat\b|say that again", text, re.I):
                await self.ask("Sure. ")
            elif len(words) >= 2:  # ignore coughs and one-word backchannels
                self.busy = True
                self.task = asyncio.create_task(self.answer(text))
        raise StopResponse()  # no chat LLM: LangGraph drives the replies

    async def answer(self, text):
        try:
            await self.publish("evaluating")
            request = InterviewTurnRequest(session_id=self.sid, answer=text[:8000],
                                           question=load_state(self.sid)["question"])
            for attempt in (1, 2):  # keep the same answer for one retry
                try:
                    result = await asyncio.to_thread(process_interview_turn, request)
                    break
                except Exception:
                    log.exception("Evaluation attempt %s failed", attempt)
                    if attempt == 2:
                        await self.publish("listening")
                        self.session.say("Sorry, I could not evaluate that. Please answer again.")
                        return
                    await asyncio.sleep(2)
            self.save_extra()
            if result.decision == "finish":
                await self.publish("completed")
                await self.session.say(closing_text(load_state(self.sid)), allow_interruptions=False)
                self.done.set()
            else:
                await self.ask(TRANSITIONS.get(result.decision, ""))
        finally:
            self.busy = False

    def save_extra(self):
        """Append late speech to the answer just saved (not scored again)."""
        if not self.extra:
            return
        db = get_connection()
        try:
            with db:
                db.execute("UPDATE interview_turns SET answer = answer || ' ' || ? WHERE id = "
                           "(SELECT MAX(id) FROM interview_turns WHERE session_id=?)",
                           (" ".join(self.extra), self.sid))
            self.extra.clear()
        finally:
            db.close()


server = AgentServer(num_idle_processes=1, initialize_process_timeout=120)


def prewarm(proc):
    proc.userdata["vad"] = silero.VAD.load(
        min_silence_duration=float(os.getenv("VAD_SILENCE_SECONDS", "0.8")), force_cpu=True)


server.setup_fnc = prewarm


@server.rtc_session(agent_name="ai-interviewer")
async def entrypoint(ctx: JobContext):
    sid = ctx.room.name.removeprefix("interview-")
    init_db()
    state = load_state(sid)
    if not state or state["status"] == "created":
        log.error("Session %s is missing or not started", sid)
        return
    await ctx.connect()
    await ctx.wait_for_participant()
    session = AgentSession(
        aec_warmup_duration=float(os.getenv("AEC_WARMUP_SECONDS", "1.0")),
        stt=stt.StreamAdapter(stt=WhisperSTT(), vad=ctx.proc.userdata["vad"]), vad=ctx.proc.userdata["vad"],
        tts=EdgeTTS(voice=os.getenv("TTS_VOICE", "en-IN-PrabhatNeural")),
        user_away_timeout=float(os.getenv("SILENCE_NUDGE_SECONDS", "20")),
        turn_handling={
            "turn_detection": "vad",
            # generous pause so thinking time does not cut an answer off
            "endpointing": {"min_delay": float(os.getenv("END_OF_ANSWER_SECONDS", "2.0")),
                            "max_delay": 6.0},
            "interruption": {"mode": "vad", "min_duration": 0.6,
                             "resume_false_interruption": True},
        })
    agent = Interviewer(sid, ctx.room)
    await session.start(agent=agent, room=ctx.room,
                        room_options=room_io.RoomOptions(close_on_disconnect=False))

    def rejoined(_):
        if load_state(sid)["status"] == "in_progress" and not agent.busy:
            name = first_name(load_state(sid)["name"])
            asyncio.create_task(agent.ask(f"Welcome back, {name}. "))

    ctx.room.on("participant_connected", rejoined)
    session.on("user_state_changed", lambda ev: agent.nudge() if ev.new_state == "away" else None)

    async def finish():
        """Leave after the closing message, or after 5 minutes with nobody in the room."""
        empty = 0
        while not agent.done.is_set() and empty < 300:
            await asyncio.sleep(1)
            empty = 0 if ctx.room.remote_participants else empty + 1
        await asyncio.sleep(2)
        ctx.shutdown()

    agent.watcher = asyncio.create_task(finish())
    if state["status"] == "completed":
        await agent.publish("completed")
        agent.done.set()
    elif state["answered"] == 0:
        await agent.greet()  # starts by itself: no button, no waiting for the candidate
        await agent.ask()
    else:
        await agent.ask(f"Welcome back, {first_name(state['name'])}. Let us continue. ")


if __name__ == "__main__":
    cli.run_app(server)
