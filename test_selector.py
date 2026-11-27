import os
import sys
import time
from playwright.sync_api import sync_playwright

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

    # Test extracting the LAST video vs FIRST video
    test_res = page.evaluate("""() => {
        const vids = Array.from(document.querySelectorAll('video')).filter(v => 
            v.getAttribute('data-hatch-media-owner') !== 'avatar-layer'
        );
        return {
            total: vids.length,
            firstSrc: vids[0] ? vids[0].src : null,
            lastSrc: vids[vids.length - 1] ? vids[vids.length - 1].src : null,
            allSrcs: vids.map(v => v.src)
        };
    }""")
    print("Test result:", test_res)

    context.close()
