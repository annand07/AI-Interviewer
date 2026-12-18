"""Drives the real Streamlit page with a fake microphone. Run through browser.sh.

Nothing is clicked inside the live room: the page must connect, turn the microphone on and let the
interviewer greet by name on its own, with every word shown as a live caption beside it.
"""
import os, subprocess, time, wave
from playwright.sync_api import sync_playwright, expect
from tests.e2e.run import make_session

LEAD = int(os.getenv("MIC_LEAD_SECONDS", "24"))  # silence before the candidate speaks (greeting + start of Q1)
subprocess.run(["espeak-ng", "-s", "130", "-w", "/tmp/s.wav", "I would write automated tests for every important part"], check=True)
with wave.open("/tmp/s.wav") as i, wave.open("/tmp/mic.wav", "wb") as o:
    o.setparams(i.getparams())
    o.writeframes(bytes(i.getframerate() * 2 * LEAD) + i.readframes(i.getnframes()) + bytes(i.getframerate() * 2 * 60))
make_session()
exe, js = os.getenv("CHROMIUM"), os.getenv("LIVEKIT_JS")  # optional overrides (no CDN access)


def open_room(page):
    if js:
        page.route("**/livekit-client.umd.js", lambda r: r.fulfill(path=js, content_type="application/javascript"))
    page.goto("http://127.0.0.1:8501")
    page.get_by_text("History", exact=True).click()
    page.get_by_role("button", name="Resume interview").click()
    page.get_by_text("Live interview", exact=True).click()
    return page.frame_locator("iframe").first


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=exe, args=["--no-sandbox", "--no-zygote", "--autoplay-policy=no-user-gesture-required",
        "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--use-file-for-fake-audio-capture=/tmp/mic.wav%noloop"])
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    room = open_room(page)
    app = room.locator("#app")

    # 1. automatic start: no button pressed
    expect(room.locator("#conn")).to_have_text("connected", timeout=40000)
    expect(room.locator("#mic")).to_have_text("mic on")
    print("PASS room connects and turns the microphone on by itself")
    frame = next(f for f in page.frames if f.query_selector("#app"))

    # 2. the interviewer speaks first and greets by name; its words stream in beside it
    first_ai = room.locator(".row.ai .bub").first
    expect(first_ai).to_contain_text("Hello E2e", timeout=40000)
    sizes = set()
    end = time.time() + 20
    while time.time() < end and "Let us begin" not in first_ai.inner_text():
        sizes.add(len(first_ai.inner_text()))
        time.sleep(0.15)
    assert len(sizes) >= 4, f"captions should grow word by word, saw only {sorted(sizes)}"
    print(f"PASS greeting names the candidate and streams in live ({len(sizes)} growth steps seen)")
    frame.wait_for_function("[...document.querySelectorAll('audio')].some(a => !a.paused && a.currentTime > 1)")
    print("PASS interviewer audio is playing")
    expect(room.locator("#ivname")).to_have_text("Alex")
    assert "Question 1." not in room.locator("#q").inner_text(), "question card must stay empty during the greeting"
    expect(room.locator("#q")).to_contain_text("Question 1.", timeout=30000)
    expect(room.locator("#prog")).to_have_text("Question 1 of 2")
    print("PASS question card hidden during the greeting, then shows the question; progress shown")

    # 3. barge-in: candidate speaks while the question is still being read
    expect(room.locator(".row.me .bub")).to_contain_text("candidate answer lasting", timeout=70000)
    print("PASS spoken answer appears on the right")
    try:
        expect(room.locator(".row.ai .cut")).to_have_count(1, timeout=15000)
    except AssertionError:
        print("DEBUG", frame.evaluate("JSON.stringify({S, segs: Object.entries(segs).map(([k,g]) => [g.kind, g.startedAt, g.intro, g.t.textContent.slice(0,40)])})"))
        raise
    assert "Let us begin" not in room.locator(".row.ai:has(.cut)").inner_text(), "greeting is not interruptible"
    assert room.locator(".row.ai:has(.cut)").inner_text().strip().startswith("Alex")
    print("PASS the cut-off question is marked as interrupted")

    # 4. evaluation, then a spoken follow-up appears in both captions and question card
    expect(room.locator(".row.ai .bub").nth(2)).to_contain_text("One quick follow up", timeout=60000)
    expect(room.locator("#q")).to_contain_text("Follow up", timeout=30000)
    print("PASS follow-up spoken, captioned and shown on the question card")
    page.screenshot(path="/tmp/ui.png")

    # 5. mute control
    expect(app).to_have_attribute("data-state", "turn", timeout=60000)
    room.locator("#mute").click()
    expect(room.locator("#mic")).to_have_text("muted")
    expect(app).to_have_attribute("data-state", "muted")
    room.locator("#mute").click()
    expect(room.locator("#mic")).to_have_text("mic on")
    print("PASS mute and unmute")

    # 6. blocked microphone: clear message, nothing connects
    denied = browser.new_page()
    denied.add_init_script("navigator.mediaDevices.getUserMedia=()=>Promise.reject(new DOMException('Permission denied','NotAllowedError'))")
    room = open_room(denied)
    expect(room.locator("#conn")).to_have_text("microphone blocked", timeout=30000)
    expect(room.locator("#omsg")).to_contain_text("Microphone access was blocked")
    print("PASS blocked microphone shows a clear message")
    browser.close()
