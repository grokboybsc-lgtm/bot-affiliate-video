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
    page.goto("https://muse.ai/library/media?view=video", wait_until="domcontentloaded", timeout=45000)
    time.sleep(4)

    # Open chat
    create_btn = page.locator('button:has-text("Create a video"), button:has-text("Create")').first
    if create_btn.is_visible():
        create_btn.click()
        time.sleep(2)

    # Test extracting the LAST video in chat
    extract_last_js = """async () => {
        const nonAvatarVids = Array.from(document.querySelectorAll('video')).filter(v => 
            v.getAttribute('data-hatch-media-owner') !== 'avatar-layer'
        );
        if (nonAvatarVids.length === 0) return null;
        // THE LAST VIDEO IS THE NEWEST VIDEO GENERATED IN CHAT
        const target = nonAvatarVids[nonAvatarVids.length - 1];
        const resp = await fetch(target.src);
        const blob = await resp.blob();
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onloadend = () => resolve({
                size: blob.size,
                src: target.src,
                w: target.videoWidth,
                h: target.videoHeight,
                dur: target.duration,
                b64: reader.result.split(',')[1]
            });
            reader.onerror = reject;
            reader.readAsDataURL(blob);
        });
    }"""

    res = page.evaluate(extract_last_js)
    if res and res.get("b64"):
        raw = base64.b64decode(res["b64"])
        print(f"Successfully extracted newest video: size={len(raw)} bytes, dur={res.get('dur')}, w={res.get('w')}, h={res.get('h')}")
        vpath = "temp/test_extracted_newest.mp4"
        with open(vpath, "wb") as f:
            f.write(raw)
        frame_path = "temp/test_extracted_newest_frame.jpg"
        subprocess.run([FFMPEG_PATH, '-y', '-i', vpath, '-vframes', '1', frame_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("Frame extracted to:", frame_path)
    else:
        print("Failed to extract newest video")

    context.close()
