import asyncio
from fastapi.testclient import TestClient
import app.db.database as database


def test_full_interview(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "t.db")
    database.init_db()
    from app.main import app
    from app.services import interview_plan_service as plan
    from app.agent.nodes import evaluate_node, generate_question_node
    from app.services.tts_service import tts_service
    from livekit_agent.agent import load_state
    scores = iter([4, 9, 9])
    monkeypatch.setattr(plan, "create_interview_plan", lambda **k: {"questions": [
        {"question_number": n, "topic": "T", "question": f"Question {n}?", "difficulty": 2} for n in (1, 2)]})
    monkeypatch.setattr(evaluate_node, "evaluate_answer", lambda **k: dict(
        {m: 5 for m in ("correctness", "relevance", "completeness", "clarity")},
        overall_score=next(scores), feedback="a < b", strengths=["s"], improvements=["i"]))
    monkeypatch.setattr(generate_question_node, "generate_question", lambda **k: "Follow up?")
    monkeypatch.setattr(tts_service, "generate_audio", lambda *a: None)
    c = TestClient(app)
    sid = c.post("/api/v1/sessions", json={"candidate_name": "Test", "mode": "python", "total_questions": 2}).json()["session_id"]
    assert c.post(f"/api/v1/sessions/{sid}/plan").status_code == 200
    assert c.post(f"/api/v1/sessions/{sid}/start").status_code == 200
    for expected in ("follow_up", "next_question", "finish"):
        body = {"session_id": sid, "question": load_state(sid)["question"], "answer": "my answer"}
        assert c.post("/api/v1/interview/turn", json=body).json()["decision"] == expected
    assert c.get(f"/api/v1/reports/{sid}").json()["attempted_questions"] == 2
    assert c.get(f"/api/v1/reports/{sid}/pdf").content.startswith(b"%PDF")
    assert c.get("/api/v1/sessions").json()[0]["status"] == "completed"
