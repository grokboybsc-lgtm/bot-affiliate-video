import time
from playwright.sync_api import sync_playwright

chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=chrome_exe, headless=True)
    page = browser.new_page()
    page.goto("http://localhost:8501", wait_until="networkidle")
    time.sleep(3)
    page.screenshot(path="temp/debug_streamlit_screen.png", full_page=True)
    
    # Extract all text inputs, text areas, and values on page
    inputs_info = page.evaluate("""() => {
        const inputs = Array.from(document.querySelectorAll('input, textarea')).map(el => ({
            tag: el.tagName,
            type: el.type,
            placeholder: el.placeholder,
            value: el.value,
            id: el.id
        }));
        return inputs;
    }""")
    print("Page inputs:")
    for inp in inputs_info:
        print(inp)
        
    browser.close()
