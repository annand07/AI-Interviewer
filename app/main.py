
from fastapi import FastAPI
from app.db.database import init_db

from app.core.config import settings

from app.api.routes.sessions import router as sessions_router
from app.api.routes.questions import router as questions_router
from app.api.routes.evaluations import router as evaluations_router
from app.api.routes.interview import router as interview_router
from app.api.routes.reports import router as reports_router
from app.api.routes.audio import router as audio_router
from app.api.routes.tts import router as tts_router
from app.api.routes.voice_interview import router as voice_interview_router
from app.api.routes.livekit import router as livekit_router
from app.api.routes.resume import router as resume_router


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered voice-based mock interview platform",
    version="1.0.0",
)


init_db()


@app.get("/")
def home():
    return {
        "message": "AI Interviewer API is running",
        "status": "success",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": settings.APP_NAME,
    }


app.include_router(sessions_router)
app.include_router(questions_router)
app.include_router(evaluations_router)
app.include_router(interview_router)
app.include_router(reports_router)
app.include_router(audio_router)
app.include_router(tts_router)
app.include_router(voice_interview_router)
app.include_router(livekit_router)
app.include_router(resume_router)
