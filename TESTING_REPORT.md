# Testing report (13 Dec 2026, Linux, Python 3.12)

The end-to-end tests use the real LiveKit server 1.9.1 (local), agent, Silero VAD, LangGraph, FastAPI, SQLite and Streamlit.
Groq, Whisper model output and Edge TTS are **stubbed** (speech is made with espeak-ng), so they prove the plumbing, not transcription or AI quality.

## Passed
- `pytest`: full API flow, TTS MP3 decoding, follow-up cap, lifecycle guards.
- `tests/e2e/run.sh` (12 checks, 3 consecutive runs): spoken question, barge-in (agent silent 1.78 s after speech began), 7.2 s answer fully captured, follow-up, disconnect and reconnect, next question, completion, report numbering, PDF, token refused afterwards.
- `tests/e2e/browser.sh` (4 checks, headless Chromium 158, fake microphone): connect, mic on, audio element playing, transcripts and follow-up shown, blocked-microphone error.
- `requirements.txt` resolves to Windows x64 / Python 3.12 wheels (dry run, not installed on Windows).

## Failed during the audit, then fixed
- Reconnect used a new identity, which the agent would not listen to.
- Blocked-microphone error was overwritten by "disconnected".
- The browser script URL named a file missing from the npm package.
- Test cleanup left agent processes running, causing flaky repeat runs.

## Blocked here (no access or keys)
- Whisper Tiny on English, Hindi, Hinglish; real Edge TTS; real Groq; LiveKit Cloud.
  Run `python -m tests.live_check` and compare "said" with "heard".

## Needs your machine
- Physical microphone and speakers (echo, false interruptions, pause length), Chrome/Edge permission prompt, Windows 11, speed on an i3 with 8 GB, Hindi text appearance in the PDF.

## Known limits
- Speech during evaluation is appended to the saved answer but not re-scored (not covered by a test).
- PDF uses Nirmala on Windows for Hindi; complex letter shaping may be imperfect.
- No login; keep the app on localhost.

## Live interview update (16 Dec 2026, Linux, Python 3.12)
Same setup as above (real LiveKit server 1.9.1, agent, Silero VAD, LangGraph, FastAPI, SQLite, Streamlit, headless Chromium with a fake microphone; Groq, Whisper and Edge TTS stubbed).
- `pytest`: 13 passed.
- `tests/e2e/run.sh`: 20 checks passed (interviewer speaks first on its own, greets the candidate by name, live captions, intro hides the question, barge-in, spoken transitions, reconnect greets by name without a second intro, one silence nudge, closing by name, report, PDF).
- `tests/e2e/browser.sh`: passed (no click needed to connect, captions grow word by word, question marked as interrupted only when cut, mute, blocked microphone message).
- Not tested here: real Groq/Whisper/Edge TTS, LiveKit Cloud, a physical microphone and speakers (echo, false interruptions), Hindi/Hinglish accuracy.
- The user's own words appear after they finish speaking (Whisper is not streaming); a typing indicator shows meanwhile.
