
import os

from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from livekit import api
from app.db.database import get_connection

load_dotenv()

router = APIRouter(
    prefix="/api/livekit",
    tags=["LiveKit"],
)


class TokenRequest(BaseModel):
    session_id: str


@router.post("/token")
async def create_livekit_token(payload: TokenRequest):

    session_id = payload.session_id.strip()

    if not session_id or len(session_id) > 64:
        raise HTTPException(
            status_code=400,
            detail="Invalid session_id",
        )

    if not all(c.isalnum() or c in "-_" for c in session_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid session_id format",
        )

    api_key = os.getenv("LIVEKIT_API_KEY")
    api_secret = os.getenv("LIVEKIT_API_SECRET")
    livekit_url = os.getenv("LIVEKIT_URL")

    if not api_key or not api_secret or not livekit_url:
        raise HTTPException(
            status_code=500,
            detail="LiveKit credentials are not configured",
        )

    room_name = f"interview-{session_id}"
    identity = f"candidate-{session_id}"  # stable, so a reconnect is heard

    connection = get_connection()
    try:
        row = connection.execute("SELECT status FROM interview_sessions WHERE session_id = ?", (session_id,)).fetchone()
    finally:
        connection.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Interview session not found")
    if row["status"] != "in_progress":
        raise HTTPException(status_code=409, detail="Interview is not in progress")

    try:
        token = (
            api.AccessToken(api_key, api_secret)
            .with_identity(identity)
            .with_name("Interview Candidate")
            .with_ttl(__import__("datetime").timedelta(hours=2))
            .with_grants(
                api.VideoGrants(
                    room_join=True,
                    room=room_name,
                    can_publish=True,
                    can_subscribe=True,
                )
            )
            .with_room_config(
                api.RoomConfiguration(
                    agents=[
                        api.RoomAgentDispatch(
                            agent_name="ai-interviewer"
                        )
                    ]
                )
            )
            .to_jwt()
        )

        return {
            "server_url": livekit_url,
            "participant_token": token,
            "room_name": room_name,
            "participant_identity": identity,
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Could not generate LiveKit token: {error}",
        ) from error
