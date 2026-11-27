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

    # Click '+ Create a video' or open chat
    create_btn = page.locator('button:has-text("Create a video"), button:has-text("Create")').first
    if create_btn.is_visible():
        create_btn.click()
        time.sleep(3)

    # Inspect the last assistant message and its action buttons / video elements
    chat_bubble_info = page.evaluate("""() => {
        // Find all video elements inside the chat container
        const chatVideos = Array.from(document.querySelectorAll('video')).filter(v => 
            v.getAttribute('data-hatch-media-owner') !== 'avatar-layer'
        );
        
        return chatVideos.map((v, i) => {
            const container = v.closest('[role="presentation"], [data-hatch-message], .chat-message') || v.parentElement;
            const buttons = container ? Array.from(container.querySelectorAll('button, a')).map(b => ({
                text: b.innerText,
                href: b.getAttribute('href'),
                aria: b.getAttribute('aria-label'),
                title: b.getAttribute('title')
            })) : [];
            return {
                videoIndex: i,
                src: v.src,
                w: v.videoWidth,
                h: v.videoHeight,
                dur: v.duration,
                buttons: buttons,
                parentHtml: container ? container.outerHTML.substring(0, 300) : ''
            };
        });
    }""")

    print(f"Chat videos found: {len(chat_bubble_info)}")
    for cb in chat_bubble_info:
        print(cb)

    context.close()
