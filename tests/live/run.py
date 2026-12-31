"""The whole flow against the real model, with a video as the camera and a recorded answer as the customer.

Start the backend first and keep what it prints in a file: uv run --env-file .env backend/server.py > server.log
Then: uv run --group live tests/live/run.py server.log <folder for the results>
Uses Google Chrome. Saves pictures, everything the page showed, and the guide's voice (voice.webm).
"""

import base64
import json
import pathlib
import sys
import time

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).parent
server_log, results = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
browser_name = sys.argv[3] if len(sys.argv) > 3 else "chrome"
results.mkdir(parents=True, exist_ok=True)
flags = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-video-capture={HERE / 'tree.mjpeg'}",
         "--autoplay-policy=no-user-gesture-required", "--enable-unsafe-swiftshader"]  # fmt: skip
answer = HERE / "tree.wav"
if answer.exists():
    flags.append(f"--use-file-for-fake-audio-capture={answer}%noloop")
RECORD_VOICE = """() => { const a = document.getElementById('voice'); const wait = setInterval(() => { if (!a.srcObject) return; clearInterval(wait);
  window.parts = []; window.recorder = new MediaRecorder(a.srcObject); recorder.ondataavailable = (e) => parts.push(e.data); recorder.start(1000); }, 50); }"""
SAVE_VOICE = """async () => { if (!window.parts?.length) return ''; const r = new FileReader(); return new Promise((done) => {
  r.onload = () => done(r.result.split(',')[1]); r.readAsDataURL(new Blob(parts)); }); }"""

with sync_playwright() as p:
    browser = p.chromium.launch(channel=None if browser_name == "chromium" else browser_name, args=flags)
    page = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, permissions=["camera", "microphone"]).new_page()
    page.on("pageerror", lambda error: print("Page error:", error))
    page.goto("http://localhost:8100/")
    page.screenshot(path=results / "landing.png")
    page.fill("[name=email]", f"karen{time.time():.0f}@example.com")
    page.click("#start .go")
    page.fill("[name=name]", "Karen Hill")
    page.fill("[name=phone]", "555 010 0190")
    page.fill("[name=address]", "1 Oak Street")
    page.click("#details .go")
    page.click("#film")
    page.fill("#invite", page.text_content("#mailcode"))
    page.click("#open")
    page.wait_for_selector("#home.on")
    page.wait_for_timeout(1500)
    page.screenshot(path=results / "home.png")
    page.click("#toguide")
    for _ in range(2):
        page.wait_for_timeout(900)
        page.click("#next")
    page.wait_for_timeout(900)
    page.evaluate(RECORD_VOICE)
    page.click("#next")
    start, log, before, shot = time.time(), [], None, 0
    while time.time() - start < 100 and not page.evaluate("document.getElementById('result').classList.contains('on')"):
        now = page.evaluate("[document.getElementById('line').textContent, document.getElementById('score').textContent]")
        if now != before:
            log.append([round(time.time() - start, 1), *now])
            if before and now[1] != before[1]:
                page.screenshot(path=results / f"score-{now[1]}.png")
        before = now
        if time.time() - start > 20 * (shot + 1):
            shot += 1
            page.screenshot(path=results / f"after-{20 * shot}s.png")
        page.wait_for_timeout(200)
    print("Screen when it stopped:", page.evaluate("document.querySelector('.on').id"), "| button:", page.text_content("#next"))
    (results / "voice.webm").write_bytes(base64.b64decode(page.evaluate(SAVE_VOICE)))
    if page.evaluate("document.getElementById('cam').classList.contains('on')"):
        page.click("#finish")
        page.wait_for_timeout(2500)
    if page.query_selector(".overlay"):  # the height needs a phone
        page.click(".overlay .plain")
    page.screenshot(path=results / "result.png")
    page.click("#send")
    page.wait_for_function("document.getElementById('send').textContent.startsWith('Sent.')", timeout=60_000)
    print("Estimate:", page.inner_text("#estimate"))
    print(
        "Result:",
        page.text_content("#score2"),
        "|",
        page.evaluate("[...document.querySelectorAll('#finds .row')].map((r) => r.innerText.replace(/\\n/g, ': '))"),
    )
    owner = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2).new_page()
    owner.on("pageerror", lambda error: print("Page error:", error))
    owner.goto("http://localhost:8100/owner.html")
    owner.fill("input", "dave@example.com")
    owner.click(".go")
    owner.wait_for_selector("input[type=text]")
    owner.fill("input", server_log.read_text().rsplit("Code for dave@example.com: ", 1)[1][:6])
    owner.click(".go")
    owner.wait_for_selector(".job")
    owner.screenshot(path=results / "list.png", full_page=True)
    owner.click(".job")
    owner.wait_for_selector(".acts")
    owner.click(".acts .go")
    if owner.query_selector(".at"):
        owner.click(".at >> nth=-1")
        owner.wait_for_timeout(2500)
        print("Video:", owner.evaluate("[document.querySelector('video').currentTime, document.querySelector('.film p').textContent]"))
    owner.screenshot(path=results / "owner.png", full_page=True)
    print("Prices:", owner.evaluate("[...document.querySelectorAll('.option')].map((o) => o.innerText)"))
    print("Warnings:", owner.evaluate("[...document.querySelectorAll('.warn')].map((w) => w.textContent)"))
    (results / "log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
    for i, line in enumerate(log):  # the last state of each sentence
        if i + 1 == len(log) or not log[i + 1][1].startswith(line[1][:12] or "?"):
            print(*line)
    browser.close()
