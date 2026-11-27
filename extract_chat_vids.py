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

    # Click create to open chat
    create_btn = page.locator('button:has-text("Create a video"), button:has-text("Create")').first
    if create_btn.is_visible():
        create_btn.click()
        time.sleep(3)

    # Extract all chat videos
    extract_all_js = """async () => {
        const vids = Array.from(document.querySelectorAll('video')).filter(v => 
            v.getAttribute('data-hatch-media-owner') !== 'avatar-layer'
        );
        const results = [];
        for (let i = 0; i < vids.length; i++) {
            const v = vids[i];
            const resp = await fetch(v.src);
            const blob = await resp.blob();
            const b64 = await new Promise((resolve) => {
                const reader = new FileReader();
                reader.onloadend = () => resolve(reader.result.split(',')[1]);
                reader.readAsDataURL(blob);
            });
            results.push({ idx: i, size: blob.size, b64: b64 });
        }
        return results;
    }"""

    res = page.evaluate(extract_all_js)
    print(f"Extracted {len(res)} videos from chat!")

    os.makedirs("temp/chat_vids", exist_ok=True)
    for item in res:
        idx = item["idx"]
        raw = base64.b64decode(item["b64"])
        vpath = f"temp/chat_vids/chat_video_{idx}.mp4"
        with open(vpath, "wb") as f:
            f.write(raw)
        frame_path = f"temp/chat_vids/frame_{idx}.jpg"
        subprocess.run([FFMPEG_PATH, '-y', '-i', vpath, '-vframes', '1', frame_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"Video {idx}: {vpath} ({len(raw)} bytes), frame: {frame_path}")

    context.close()
