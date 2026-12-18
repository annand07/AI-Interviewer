"""Full interview over a local LiveKit server: python tests/e2e/run.py (needs livekit-server --dev and espeak-ng)."""
import asyncio, subprocess, sys, time
import av, numpy as np
from fastapi.testclient import TestClient
from livekit import rtc
from app.main import app
from app.db.database import get_connection

c = TestClient(app)
LONG = "Question {}. Please describe in detail how you would design, test and deploy a reliable service for many users."


def make_session():
    sid = c.post("/api/v1/sessions", json={"candidate_name": "e2e tester", "mode": "python", "total_questions": 2}).json()["session_id"]
    db = get_connection()
    with db:
        db.executemany("INSERT INTO interview_questions(session_id,question_number,topic,question,difficulty) VALUES(?,?,?,?,2)",
                       [(sid, n, "T", LONG.format(n)) for n in (1, 2)])
        db.execute("UPDATE interview_sessions SET status='in_progress' WHERE session_id=?", (sid,))
    db.close()
    return sid


def speech():
    subprocess.run(["espeak-ng", "-s", "130", "-w", "/tmp/a.wav", "I would start with clear requirements and then write automated tests for every important part"], check=True)
    r = av.AudioResampler(format="s16", layout="mono", rate=48000)
    with av.open("/tmp/a.wav") as f:
        return np.concatenate([g.to_ndarray()[0] for x in f.decode(audio=0) for g in r.resample(x)])


class Candidate:
    def __init__(self):
        self.queue, self.phase, self.loud, self.progress = np.zeros(0, np.int16), "", 0.0, ""
        self.first_question_shown = ""
        self.captions, self.phases = {}, []   # live captions: segment id -> interviewer text; phases seen

    async def join(self, sid):
        t = c.post("/api/livekit/token", json={"session_id": sid}).json()
        self.room = rtc.Room()
        self.room.on("participant_attributes_changed", lambda _, p: self.attrs(p))
        self.room.register_text_stream_handler("lk.transcription", lambda r, who: asyncio.create_task(self.caption(r, who)))
        self.room.on("track_subscribed", lambda tr, *a: setattr(self, "listener", asyncio.create_task(self.listen(tr))))
        await self.room.connect(t["server_url"], t["participant_token"])
        self.source = rtc.AudioSource(48000, 1)
        track = rtc.LocalAudioTrack.create_audio_track("mic", self.source)
        await self.room.local_participant.publish_track(track, rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE))
        self.mic = asyncio.create_task(self.send())

    def attrs(self, p):
        self.phase, self.progress = p.attributes.get("phase", ""), p.attributes.get("progress", "")
        if self.phase and (not self.phases or self.phases[-1] != self.phase):
            self.phases.append(self.phase)
        self.who = p.attributes.get("interviewer", getattr(self, "who", ""))
        if self.phase == "intro":
            self.first_question_shown = p.attributes.get("question", "")

    async def caption(self, reader, identity):
        if identity == self.room.local_participant.identity:
            return
        seg = reader.info.attributes.get("lk.segment_id", reader.info.stream_id)
        try:
            async for chunk in reader:
                self.captions[seg] = self.captions.get(seg, "") + chunk
        except Exception:  # the candidate left mid-sentence: keep what arrived
            pass

    def said(self):
        return " | ".join(self.captions.values())

    async def send(self):
        while True:
            chunk, self.queue = self.queue[:480], self.queue[480:]
            chunk = np.pad(chunk, (0, 480 - len(chunk)))
            await self.source.capture_frame(rtc.AudioFrame(chunk.tobytes(), 48000, 1, 480))

    async def listen(self, track):
        async for e in rtc.AudioStream(track):
            if np.abs(np.frombuffer(e.frame.data, np.int16)).max() > 500:
                self.loud = time.monotonic()

    async def leave(self):
        self.mic.cancel()
        await self.room.disconnect()


async def until(check, what, timeout=60):
    end = time.monotonic() + timeout
    while not check():
        assert time.monotonic() < end, "timed out waiting for " + what
        await asyncio.sleep(0.05)
    print("PASS", what, flush=True)


def turns(sid):
    return c.get(f"/api/v1/sessions/{sid}").json()["history"]


async def main():
    sid, voice = make_session(), speech()
    length = len(voice) / 48000
    me = Candidate()
    await me.join(sid)
    await until(lambda: me.loud, "interviewer starts speaking by itself, nobody pressed anything")
    await until(lambda: "Hello E2e" in me.said(), "greeting names the candidate")
    await until(lambda: "Let us begin" in me.said(), "whole greeting arrives as live captions, word by word with the speech")
    assert me.who and me.who in me.said(), "interviewer introduces itself by name"
    assert "interrupt" in me.said() and "2 questions" in me.said()
    assert me.phases[:1] == ["intro"], me.phases
    assert not me.first_question_shown, "the question card must stay empty during the introduction"
    print("PASS intro phase published first;", repr(me.said()[:90]))
    await until(lambda: "Question 1." in me.said(), "first question spoken after the greeting")
    assert me.said().index("Hello E2e") < me.said().index("Question 1.")
    await asyncio.sleep(2)
    start = time.monotonic()
    me.queue = voice.copy()
    await asyncio.sleep(2.5)
    stopped = me.loud - start
    print("PASS" if stopped < 1.8 else "FAIL", f"barge-in: agent audio stopped {stopped:.2f}s after candidate began", flush=True)
    await until(lambda: len(turns(sid)) == 1, "answer 1 transcribed, evaluated, saved")
    first = turns(sid)[0]
    heard = float(first["answer"].split()[3])
    print("PASS" if heard > length - 1 else "FAIL", f"barge-in audio kept: sent {length:.1f}s, STT got {heard}s")
    assert first["decision"] == "follow_up"
    await until(lambda: "One quick follow up" in me.said(), "spoken transition into the follow-up")
    await asyncio.sleep(1)
    await me.leave()
    print("PASS follow-up chosen; candidate disconnected")
    await asyncio.sleep(2)
    me = Candidate()
    await me.join(sid)
    await until(lambda: me.loud, "reconnect: agent speaks again")
    await until(lambda: "Welcome back, E2e" in me.said(), "reconnect greets by name, no second introduction")
    assert "Hello E2e" not in me.said()
    await until(lambda: "Take your time" in me.said(), "silent candidate gets one gentle nudge", 40)
    for n in (2, 3):
        await asyncio.sleep(1)
        await until(lambda: time.monotonic() - me.loud > 1.5 and me.phase != "evaluating", "agent finished speaking", 90)
        me.queue = voice.copy()
        await until(lambda: len(turns(sid)) == n, f"answer {n} saved after reconnect")
    await until(lambda: me.phase == "completed", "completion published")
    await until(lambda: "completes your interview, E2e" in me.said(), "closing message uses the name")
    assert [t["decision"] for t in turns(sid)] == ["follow_up", "next_question", "finish"]
    report = c.get(f"/api/v1/reports/{sid}").json()
    assert report["attempted_questions"] == 2 and c.get(f"/api/v1/reports/{sid}/pdf").content[:4] == b"%PDF"
    assert c.post("/api/livekit/token", json={"session_id": sid}).status_code == 409
    print("PASS report, PDF, numbering, completed session refuses new token")
    await me.leave()


if __name__ == "__main__":
    asyncio.run(main())
