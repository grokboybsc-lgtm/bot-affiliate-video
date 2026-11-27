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
    time.sleep(5)

    # Click '+ Create a video' to open chat if closed
    create_btn = page.locator('button:has-text("Create a video"), button:has-text("Create")').first
    if create_btn.is_visible():
        create_btn.click()
        time.sleep(3)

    page.screenshot(path="temp/debug_chat_opened.png", full_page=True)

    # Extract all messages, images, and videos in the chat drawer
    chat_details = page.evaluate("""() => {
        const drawer = document.querySelector('[role="dialog"], [aria-label*="chat" i], div.fixed.right-0, div[class*="drawer"]');
        
        // Find all message bubbles or text in chat container
        const allText = Array.from(document.querySelectorAll('p, span, div'))
            .filter(el => el.innerText && el.innerText.length > 5 && el.children.length === 0)
            .map(el => el.innerText)
            .filter(t => t.includes('Áo dài') || t.includes('fashion') || t.includes('video') || t.includes('commercial') || t.includes('Prompt'));

        // Find all videos currently in DOM
        const vids = Array.from(document.querySelectorAll('video')).map((v, i) => ({
            i,
            src: v.src,
            w: v.videoWidth,
            h: v.videoHeight,
            dur: v.duration,
            owner: v.getAttribute('data-hatch-media-owner'),
            parentClass: v.parentElement ? v.parentElement.className : ''
        }));

        // Find all images in chat
        const imgs = Array.from(document.querySelectorAll('img')).map((img, i) => ({
            i,
            src: img.src.substring(0, 80),
            w: img.naturalWidth,
            h: img.naturalHeight,
            alt: img.alt
        }));

        return {
            vids,
            texts: allText.slice(-15),
            totalImgs: imgs.length
        };
    }""")
    print("Chat details:", chat_details)

    context.close()
