import os
import sys
import time
import json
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
    time.sleep(5)

    # 1. Take full page screenshot
    os.makedirs("temp", exist_ok=True)
    page.screenshot(path="temp/debug_muse_library.png", full_page=True)
    print("Saved temp/debug_muse_library.png")

    # 2. Inspect buttons/cards in gallery
    cards_info = page.evaluate("""() => {
        const btns = Array.from(document.querySelectorAll('button.group.squircle-16'));
        return btns.map((b, idx) => {
            const img = b.querySelector('img');
            const title = b.innerText || b.getAttribute('aria-label') || '';
            const loading = b.querySelector('[data-visualcompletion="loading-state"], [aria-label="Loading"]') !== null;
            return {
                idx,
                title: title.replace(/\\n/g, ' '),
                imgSrc: img ? img.src : null,
                isLoading: loading
            };
        });
    }""")
    print(f"Total cards found in gallery: {len(cards_info)}")
    for c in cards_info[:10]:
        print(c)

    # 3. Check if chat drawer exists or can be opened
    chat_info = page.evaluate("""() => {
        const ta = document.querySelector('textarea');
        const msgs = Array.from(document.querySelectorAll('[data-hatch-message], .chat-message, [role="log"], [role="presentation"]'));
        const vids = Array.from(document.querySelectorAll('video')).map(v => ({
            src: v.src,
            w: v.videoWidth,
            h: v.videoHeight,
            dur: v.duration,
            owner: v.getAttribute('data-hatch-media-owner')
        }));
        return {
            hasTextarea: !!ta,
            vids: vids
        };
    }""")
    print("Chat / DOM info:", chat_info)

    # 4. Open first card and inspect player modal
    first_btn = page.locator("button.group.squircle-16").first
    if first_btn.is_visible():
        first_btn.click()
        time.sleep(4)
        page.screenshot(path="temp/debug_muse_modal_0.png")
        print("Clicked card 0, saved temp/debug_muse_modal_0.png")

        modal_info = page.evaluate("""() => {
            const vids = Array.from(document.querySelectorAll('video')).map(v => ({
                src: v.src,
                w: v.videoWidth,
                h: v.videoHeight,
                dur: v.duration,
                owner: v.getAttribute('data-hatch-media-owner')
            }));
            const titleEl = document.querySelector('h1, h2, h3, [role="dialog"]');
            return {
                dialogTitle: titleEl ? titleEl.innerText : null,
                vids: vids,
                currentUrl: window.location.href
            };
        }""")
        print("Modal info for card 0:", modal_info)

    context.close()
