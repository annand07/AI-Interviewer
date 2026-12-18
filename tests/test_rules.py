from fastapi.testclient import TestClient
import app.db.database as database
from app.agent.nodes.decision_node import decision_node


def test_follow_up_cap_and_finish():
    state = {"evaluation": {"overall_score": 2}, "turn_count": 2, "max_turns": 2, "max_follow_ups": 2}
    assert decision_node({**state, "follow_up_count": 1})["decision"] == "follow_up"
    assert decision_node({**state, "follow_up_count": 2})["decision"] == "finish"


def test_lifecycle_guards(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "t.db")
    database.init_db()
    for key in ("LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET"):
        monkeypatch.setenv(key, "x" * 40)
    from app.main import app
    c = TestClient(app)
    sid = c.post("/api/v1/sessions", json={"candidate_name": "Test", "mode": "resume"}).json()["session_id"]
    assert c.post(f"/api/v1/sessions/{sid}/plan").status_code >= 400
    assert c.post("/api/livekit/token", json={"session_id": sid}).status_code == 409
    assert c.post("/api/livekit/token", json={"session_id": "missing"}).status_code == 404
