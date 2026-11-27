import time
from playwright.sync_api import sync_playwright

chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=chrome_exe, headless=True)
    page = browser.new_page()
    page.goto("http://localhost:8501", wait_until="domcontentloaded")
    time.sleep(3)

    # 1. Check sidebar Gemini section
    sidebar = page.locator('section[data-testid="stSidebar"]')
    sidebar_text = sidebar.inner_text()
    has_gemini = "Gemini" in sidebar_text
    print("Sidebar contains Gemini section:", has_gemini)
    assert has_gemini

    # 2. Type a product name (e.g. Áo Polo Nam)
    prod_input = page.locator('input[aria-label="Tên sản phẩm:"]').first
    prod_input.fill("Áo Polo Nam Cổ Bẻ")
    prod_input.press("Enter")
    time.sleep(3)

    val = page.evaluate("""() => ({
        feat: document.querySelector('input[aria-label*="Tính năng"]')?.value,
        bene: document.querySelector('input[aria-label*="Lợi ích"]')?.value,
        script: document.querySelector('textarea[aria-label*="Nội dung kịch bản"]')?.value
    })""")
    print("\nResult for Áo Polo Nam:")
    print("  Feature:", val["feat"])
    print("  Benefit:", val["bene"])
    print("  Script preview:", val["script"][:120] if val["script"] else "")

    assert "cotton" in val["feat"]
    assert "gấm" not in val["feat"]
    assert "áo dài" not in val["script"].lower()

    print("\n🎉 GIAO DIỆN & TÍCH HỢP GEMINI HOẠT ĐỘNG HOÀN HẢO!")
    browser.close()
