import os, time
from playwright.sync_api import sync_playwright

profile_dir = os.path.abspath('muse_profile')
chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(user_data_dir=profile_dir, executable_path=chrome_exe, headless=True)
    page = ctx.new_page()
    page.goto('https://muse.ai/library/media?view=video', wait_until='domcontentloaded')
    time.sleep(3)
    
    # Check videos BEFORE opening chat
    vids_before = page.evaluate("() => Array.from(document.querySelectorAll('video')).map(v => v.src)")
    print('Videos before opening chat:', len(vids_before))
    
    # Open chat
    btn = page.locator('button:has-text("Create a video")').first
    if btn.is_visible():
        btn.click()
        time.sleep(3)
    
    vids_after = page.evaluate("() => Array.from(document.querySelectorAll('video')).map(v => v.src)")
    print('Videos AFTER opening chat:', len(vids_after))
    ctx.close()
