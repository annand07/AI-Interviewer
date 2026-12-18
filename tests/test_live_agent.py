"""Spoken text, intro gating and silence nudge of the live interviewer (no LiveKit server needed)."""
import asyncio
import pytest
from livekit.agents import StopResponse
import app.db.database as database
from livekit_agent import agent as live


def make_session(tmp_path, monkeypatch, name="rahul sharma", mode="python", total=3, answered=0):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "t.db")
    database.init_db()
    db = database.get_connection()
    with db:
        db.execute("INSERT INTO interview_sessions(session_id,candidate_name,mode,difficulty,total_questions,status) "
                   "VALUES('s1',?,?,2,?,'in_progress')", (name, mode, total))
        db.executemany("INSERT INTO interview_questions(session_id,question_number,topic,question,difficulty) "
                       "VALUES('s1',?,'T',?,2)", [(n, f"Question {n}?") for n in range(1, total + 1)])
        for n in range(answered):
            db.execute("INSERT INTO interview_turns(session_id,turn_number,question,answer,decision,next_question) "
                       "VALUES('s1',?,?,'a','next_question','')", (n + 1, f"Question {n + 1}?"))
    db.close()
    return "s1"


@pytest.mark.parametrize("raw, spoken", [("rahul sharma", "Rahul"), ("  priya ", "Priya"),
                                         ("McDonald Lee", "McDonald"), ("", "there"), (None, "there")])
def test_first_name(raw, spoken):
    assert live.first_name(raw) == spoken


def test_intro_uses_names_and_never_reveals_the_question(tmp_path, monkeypatch):
    sid = make_session(tmp_path, monkeypatch)
    state = live.load_state(sid)
    text = live.intro_text(state)
    assert "Hello Rahul" in text and live.INTERVIEWER in text
    assert "Python interview" in text and "3 questions" in text and "interrupt" in text
    assert "Question 1?" not in text
    assert "That completes your interview, Rahul" in live.closing_text(state)
    assert "1 question." in live.intro_text({**state, "total": 1})


def test_state_has_name_mode_and_answered_count(tmp_path, monkeypatch):
    sid = make_session(tmp_path, monkeypatch, answered=2)
    state = live.load_state(sid)
    assert (state["name"], state["mode"], state["answered"], state["number"]) == ("rahul sharma", "python", 2, 3)
    assert state["question"] == "Question 3?"


def test_speech_during_intro_is_not_an_answer(tmp_path, monkeypatch):
    sid = make_session(tmp_path, monkeypatch)

    class Msg:
        text_content = "hello alex good morning to you"

    async def run():
        agent = live.Interviewer(sid, room=None)
        assert agent.ready is False
        with pytest.raises(StopResponse):
            await agent.on_user_turn_completed(None, Msg())
        return agent

    agent = asyncio.run(run())
    assert agent.task is None and agent.busy is False


def test_nudge_speaks_once_per_question(tmp_path, monkeypatch):
    sid = make_session(tmp_path, monkeypatch)
    said = []

    class FakeSession:
        def say(self, text, **kw):
            said.append(text)

    agent = live.Interviewer(sid, room=None)
    monkeypatch.setattr(type(agent), "session", property(lambda self: FakeSession()))
    agent.nudge()
    assert said == []                      # still in the introduction
    agent.ready = True
    agent.nudge(); agent.nudge()
    assert len(said) == 1 and "repeat" in said[0]
    agent.nudged = False                   # a new question re-arms it
    agent.busy = True
    agent.nudge()
    assert len(said) == 1                  # never while an answer is being evaluated
