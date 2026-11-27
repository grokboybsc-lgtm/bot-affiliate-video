import time
from playwright.sync_api import sync_playwright

chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=chrome_exe, headless=True)
    page = browser.new_page()
    page.goto("http://localhost:8501", wait_until="networkidle")
    time.sleep(3)
    
    # Type product name
    prod_input = page.locator('input[aria-label="Tên sản phẩm:"]').first
    print("Found prod input:", prod_input.count())
    if prod_input.count() > 0:
        prod_input.fill("Loa Bluetooth Boombox")
        prod_input.press("Enter")
        time.sleep(3)
        
    page.screenshot(path="temp/debug_after_typing.png", full_page=True)
    
    # Check values after typing
    vals = page.evaluate("""() => {
        return {
            name: document.querySelector('input[aria-label="Tên sản phẩm:"]')?.value,
            feat: document.querySelector('input[aria-label*="Tính năng"]')?.value,
            bene: document.querySelector('input[aria-label*="Lợi ích"]')?.value,
            script: document.querySelector('textarea[aria-label*="Nội dung kịch bản"]')?.value,
            musePrompt: document.querySelector('textarea[aria-label*="Prompt mô tả video"]')?.value
        };
    }""")
    print("Values after typing Loa Bluetooth Boombox and pressing Enter:")
    print(vals)
    browser.close()
