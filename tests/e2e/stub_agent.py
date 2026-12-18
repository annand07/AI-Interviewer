"""The real agent with only the cloud/model calls replaced (Groq, Whisper weights, Edge TTS)."""
import io, os, subprocess, wave
import av
from livekit.agents import cli
from livekit_agent import agent


def mp3(text):
    wav = subprocess.run(["espeak-ng", "--stdout", text], capture_output=True, check=True).stdout
    out = io.BytesIO()
    with av.open(io.BytesIO(wav)) as src, av.open(out, "w", format="mp3") as dst:
        s = dst.add_stream("mp3", rate=24000, layout="mono")
        r = av.AudioResampler(format="s16p", layout="mono", rate=24000)
        for f in src.decode(audio=0):
            for g in r.resample(f):
                dst.mux(s.encode(g))
        dst.mux(s.encode(None))
    return out.getvalue()


def prewarm(proc):
    from app.services.stt_service import stt_service
    from app.agent.nodes import evaluate_node, generate_question_node
    from livekit_agent import custom_tts

    class Speech:
        def __init__(self, text, *a, **k): self.text = text
        async def stream(self): yield {"type": "audio", "data": mp3(self.text)}

    def transcribe(path):
        with wave.open(path) as w:
            seconds = w.getnframes() / w.getframerate()
        return {"transcript": f"candidate answer lasting {seconds:.1f} seconds", "language": "en", "language_probability": 1.0}

    scores = iter([4, 9, 9])
    stt_service.transcribe = transcribe
    evaluate_node.evaluate_answer = lambda **k: dict(correctness=5, relevance=5, completeness=5, clarity=5,
        overall_score=next(scores), feedback="ठीक है", strengths=["s"], improvements=["i"])
    generate_question_node.generate_question = lambda **k: "Follow up. Please explain that in more detail with one practical example."
    custom_tts.edge_tts.Communicate = Speech
    agent.prewarm(proc)


agent.server.setup_fnc = prewarm

if __name__ == "__main__":
    cli.run_app(agent.server)
