import os
import sys
import time
import base64
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import DIRS
from modules.broll_engine import render_broll_video

profile_dir = os.path.abspath("muse_profile")
chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
job_dir = os.path.abspath("temp/job_áo_dài_châu_sa_-_các_20261125_213917")
muse_video_path = os.path.join(job_dir, "muse_video.mp4")
final_output_path = os.path.abspath("output/video_áo_dài_châu_sa_-_các_20261125_213917.mp4")
audio_path = os.path.join(job_dir, "voice.mp3")

with sync_playwright() as p:
    browser = p.chromium.launch_persistent_context(
        user_data_dir=profile_dir,
        headless=True,
        executable_path=chrome_exe,
        args=["--no-sandbox", "--disable-gpu"]
    )
    page = browser.pages[0] if browser.pages else browser.new_page()
    page.goto("https://muse.ai/library/media?view=video", wait_until="domcontentloaded", timeout=30000)
    page.wait_for_selector("button.group.squircle-16 img", timeout=15000)

    btns = page.locator("button.group.squircle-16").all()
    print(f"Clicking Button 0 (currently {len(btns)} cards)...")
    btns[0].click()
    time.sleep(3)

    extract_js = """async () => {
        const vids = Array.from(document.querySelectorAll('video')).filter(v => v.getAttribute('data-hatch-media-owner') !== 'avatar-layer');
        if (vids.length === 0) return null;
        const v = vids[0];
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
        raw_bytes = base64.b64decode(res["b64"])
        with open(muse_video_path, "wb") as f:
            f.write(raw_bytes)
        print(f"SUCCESS: Saved real Light Blue Áo Dài video to {muse_video_path}, size: {len(raw_bytes)} bytes!")
    else:
        print("Failed to extract video")

    browser.close()

# Re-render the final 9:16 vertical video with the correct Light Blue Áo Dài
if os.path.exists(muse_video_path):
    print("Re-rendering final vertical video...")
    render_broll_video(
        video_path=muse_video_path,
        audio_path=audio_path,
        subtitle_path=None, # Clean video, no text
        output_video_path=final_output_path,
        bgm_path=None,
        flip_horizontal=False
    )
    print(f"FINAL VIDEO RE-RENDERED AT: {final_output_path}")
