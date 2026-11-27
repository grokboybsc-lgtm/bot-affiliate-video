import os, time
from playwright.sync_api import sync_playwright

profile_dir = os.path.abspath('muse_profile')
chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(user_data_dir=profile_dir, executable_path=chrome_exe, headless=True)
    page = ctx.new_page()
    page.goto('https://muse.ai/library/media?view=video', wait_until='domcontentloaded')
    time.sleep(3)
    
    # Open chat
    btn = page.locator('button:has-text("Create a video")').first
    if btn.is_visible():
        btn.click()
        time.sleep(3)
    
    chat_btns = page.evaluate("""() => {
        // find all buttons in the right drawer or header of chat
        const buttons = Array.from(document.querySelectorAll('button, a')).map(b => ({
            text: b.innerText.trim().replace(/\\n/g, ' '),
            aria: b.getAttribute('aria-label'),
            title: b.getAttribute('title')
        })).filter(b => b.text || b.aria || b.title);
        return buttons;
    }""")
    print("Found buttons:")
    for b in chat_btns:
        if any(kw in (b['text'] + str(b['aria']) + str(b['title'])).lower() for kw in ['chat', 'new', 'clear', 'plus', 'add', 'create', 'history']):
            print(b)
    ctx.close()
