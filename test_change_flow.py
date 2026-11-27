import time
from playwright.sync_api import sync_playwright

chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=chrome_exe, headless=True)
    page = browser.new_page()
    page.goto("http://localhost:8501", wait_until="networkidle")
    time.sleep(2)
    
    # 1. First type Áo Dài
    prod_input = page.locator('input[aria-label="Tên sản phẩm:"]').first
    prod_input.fill("Áo Dài Châu Sa")
    prod_input.press("Enter")
    time.sleep(2)
    
    vals1 = page.evaluate("""() => ({
        name: document.querySelector('input[aria-label=\"Tên sản phẩm:\"]')?.value,
        feat: document.querySelector('input[aria-label*=\"Tính năng\"]')?.value,
        bene: document.querySelector('input[aria-label*=\"Lợi ích\"]')?.value,
        script: document.querySelector('textarea[aria-label*=\"Nội dung kịch bản\"]')?.value
    })""")
    print("STEP 1 (Áo Dài):", vals1)
    
    # 2. Now change to Loa Bluetooth
    prod_input.fill("Loa Bluetooth Boombox")
    prod_input.press("Enter")
    time.sleep(2)
    
    vals2 = page.evaluate("""() => ({
        name: document.querySelector('input[aria-label=\"Tên sản phẩm:\"]')?.value,
        feat: document.querySelector('input[aria-label*=\"Tính năng\"]')?.value,
        bene: document.querySelector('input[aria-label*=\"Lợi ích\"]')?.value,
        script: document.querySelector('textarea[aria-label*=\"Nội dung kịch bản\"]')?.value
    })""")
    print("STEP 2 (Change to Loa Bluetooth):", vals2)
    
    browser.close()
