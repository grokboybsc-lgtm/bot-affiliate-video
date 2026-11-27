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

    os.makedirs("temp/cards", exist_ok=True)
    cards = page.locator("button.group.squircle-16")
    count = cards.count()
    print(f"Total cards: {count}")

    for i in range(count):
        card = cards.nth(i)
        card.screenshot(path=f"temp/cards/card_{i}.png")
        # Click to see URL
        card.click()
        time.sleep(2)
        url = page.url
        print(f"Card {i} URL: {url}")
        page.keyboard.press("Escape")
        time.sleep(1)

    context.close()
