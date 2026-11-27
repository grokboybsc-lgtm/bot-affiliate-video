import os
import time
import base64
from playwright.sync_api import sync_playwright

profile_dir = os.path.abspath("muse_profile")
chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
out_file = os.path.abspath("temp/real_aodai_video.mp4")

with sync_playwright() as p:
    browser = p.chromium.launch_persistent_context(
        user_data_dir=profile_dir,
        headless=True,
        executable_path=chrome_exe,
        args=["--no-sandbox", "--disable-gpu"]
    )
    page = browser.pages[0] if browser.pages else browser.new_page()
    page.goto("https://muse.ai/library/media?view=video", wait_until="domcontentloaded", timeout=30000)
    time.sleep(4)

    # Click on the first video card in the gallery
    card = page.locator('div:has(> video), [data-id], .group').first
    # Or let's inspect all video elements currently on page
    vids = page.evaluate("""async () => {
        const vids = Array.from(document.querySelectorAll('video'));
        const res = [];
        for (let v of vids) {
            let bSize = 0;
            if (v.src && v.src.startsWith('blob:')) {
                try {
                    const r = await fetch(v.src);
                    const b = await r.blob();
                    bSize = b.size;
                } catch(e) {}
            }
            res.push({
                src: v.src,
                duration: v.duration,
                width: v.videoWidth,
                height: v.videoHeight,
                size: bSize,
                className: v.className
            });
        }
        return res;
    }""")
    print("All videos on page:", vids)

    # Let's find the largest video or the real product video (> 500KB)
    extract_js = """async () => {
        const vids = Array.from(document.querySelectorAll('video'));
        let best = null;
        let maxLen = 0;
        for (let v of vids) {
            if (v.src && v.src.startsWith('blob:')) {
                try {
                    const resp = await fetch(v.src);
                    const blob = await resp.blob();
                    // The mascot is ~189KB. Real generated videos are > 1MB!
                    if (blob.size > 500000 && blob.size > maxLen) {
                        maxLen = blob.size;
                        best = { src: v.src, size: blob.size };
                    }
                } catch(e) {}
            }
        }
        if (!best) return null;

        const resp = await fetch(best.src);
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
        with open(out_file, "wb") as f:
            f.write(raw_bytes)
        print(f"SUCCESS: Extracted real video! Size: {len(raw_bytes)} bytes")
    else:
        print("Could not find video > 500KB in DOM yet, let's click the first card...")
        # Click on the first card
        first_thumb = page.locator('div:has-text("CHÂU SA"), video').first
        if first_thumb.is_visible():
            first_thumb.click()
            time.sleep(3)
            page.screenshot(path="temp/after_click_card.png")
            # Try again
            res2 = page.evaluate(extract_js)
            if res2 and res2.get("b64"):
                raw_bytes = base64.b64decode(res2["b64"])
                with open(out_file, "wb") as f:
                    f.write(raw_bytes)
                print(f"SUCCESS on click: Extracted real video! Size: {len(raw_bytes)} bytes")

    browser.close()
