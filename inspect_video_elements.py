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

    # Click card 0
    page.locator("button.group.squircle-16").first.click()
    time.sleep(3)

    vids_info = page.evaluate("""() => {
        const vids = Array.from(document.querySelectorAll('video'));
        return vids.map((v, i) => {
            const rect = v.getBoundingClientRect();
            return {
                idx: i,
                src: v.src,
                w: v.videoWidth,
                h: v.videoHeight,
                dur: v.duration,
                owner: v.getAttribute('data-hatch-media-owner'),
                visible: rect.width > 0 && rect.height > 0 && window.getComputedStyle(v).display !== 'none',
                rect: { top: rect.top, left: rect.left, width: rect.width, height: rect.height },
                parentTag: v.parentElement ? v.parentElement.tagName : '',
                parentClass: v.parentElement ? v.parentElement.className : '',
                modalParent: v.closest('[role="dialog"]') !== null
            };
        });
    }""")

    print(f"Total video elements found: {len(vids_info)}")
    for v in vids_info:
        print(v)

    context.close()
