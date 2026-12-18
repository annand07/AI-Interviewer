"""Real services check (internet + GROQ_API_KEY): python -m tests.live_check"""
import tempfile
from pathlib import Path
from app.services.stt_service import stt_service
from app.services.tts_service import tts_service
from app.services.llm.answer_evaluator import evaluate_answer

SAMPLES = {"English": ("en-IN-PrabhatNeural", "A tuple is immutable but a list can be changed."),
           "Hindi": ("hi-IN-MadhurNeural", "मुझे पायथन में काम करना पसंद है।"),
           "Hinglish": ("en-IN-PrabhatNeural", "Maine apne project mein FastAPI use kiya tha.")}
with tempfile.TemporaryDirectory() as folder:
    for name, (voice, text) in SAMPLES.items():
        tts_service.voice = voice
        path = tts_service.generate_audio(text, str(Path(folder) / f"{name}.mp3"))
        print(name, "| said:", text, "| heard:", stt_service.transcribe(path)["transcript"])
print(evaluate_answer("Difference between a list and a tuple?", SAMPLES["English"][1], "python"))
