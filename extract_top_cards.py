import os
import sys
import time
import base64
import subprocess
from playwright.sync_api import sync_playwright
from config import FFMPEG_PATH

profile_dir = os.path.abspath("muse_profile")
chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

with sync_playwright() as p:
    args = {
        "user_data_dir": profile_dir,
        "headless": True,
        "args": [
            "--no-sandbox",
            "--disable-gpu",
            "--disable-blink-features=AutomationControlled"
        ]
    }
    if os.path.exists(chrome_exe):
        args["executable_path"] = chrome_exe

    context = p.chromium.launch_persistent_context(**args)
    page = context.new_page()
    os.makedirs("temp/inspect_all", exist_ok=True)
    page.goto("https://muse.ai/library/media?view=video", wait_until="domcontentloaded", timeout=45000)
    time.sleep(4)

    cards = page.locator("button.group.squircle-16")
    count = min(cards.count(), 3)
    print(f"Inspecting top {count} cards...")

    for i in range(count):
        print(f"Clicking card {i}...")
        cards.nth(i).click()
        time.sleep(3)

        extract_js = """async () => {
            const vids = Array.from(document.querySelectorAll('video')).filter(v => 
                v.getAttribute('data-hatch-media-owner') !== 'avatar-layer'
            );
            if (vids.length === 0) return null;
            const v = vids.find(v => v.videoWidth >= 700 || v.duration >= 5) || vids[0];
            const resp = await fetch(v.src);
            const blob = await resp.blob();
            return new Promise((resolve, reject) => {
                const reader = new FileReader();
                reader.onloadend = () => resolve({
                    size: blob.size,
                    b64: reader.result.split(',')[1]
                });
                reader.onerror = reject;
                reader.readAsDataURL(blob);
            });
        }"""
        res = page.evaluate(extract_js)
        if res and res.get("b64"):
            raw = base64.b64decode(res["b64"])
            vpath = f"temp/inspect_all/muse_card_{i}.mp4"
            with open(vpath, "wb") as f:
                f.write(raw)
            frame_path = f"temp/inspect_all/frame_card_{i}.jpg"
            subprocess.run([FFMPEG_PATH, '-y', '-i', vpath, '-vframes', '1', frame_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"Card {i} saved: {vpath} ({len(raw)} bytes), frame: {frame_path}")
        else:
            print(f"Card {i}: failed to extract video")

        page.keyboard.press("Escape")
        time.sleep(1.5)

    context.close()
