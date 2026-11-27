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

    # Click Card 0
    page.locator("button.group.squircle-16").first.click()
    time.sleep(3)

    dialog_src = page.evaluate("""() => {
        const dialog = document.querySelector('[role="dialog"]');
        const v = dialog ? dialog.querySelector('video') : null;
        return v ? v.src : null;
    }""")
    print("Modal dialog video src for Card 0:", dialog_src)

    context.close()
