import time
import sys
from playwright.sync_api import sync_playwright

chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=chrome_exe, headless=True)
    page = browser.new_page()
    page.goto("http://localhost:8501", wait_until="networkidle")
    time.sleep(2)

    prod_input = page.locator('input[aria-label="Tên sản phẩm:"]').first

    # 1. Type Áo Dài
    print("--- TEST 1: NHẬP ÁO DÀI ---")
    prod_input.fill("Áo Dài Châu Sa Cách Tân")
    prod_input.press("Enter")
    time.sleep(2)

    val1 = page.evaluate("""() => ({
        feat: document.querySelector('input[aria-label*="Tính năng"]')?.value,
        bene: document.querySelector('input[aria-label*="Lợi ích"]')?.value,
        script: document.querySelector('textarea[aria-label*="Nội dung kịch bản"]')?.value
    })""")
    print("Áo Dài Result:", val1)
    assert "gấm" in val1["feat"] or "áo dài" in val1["script"].lower()

    # 2. Change to Áo sơ mi dài tay (has 'dài' but is NOT Áo Dài)
    print("\n--- TEST 2: ĐỔI SANG ÁO SƠ MI DÀI TAY ---")
    prod_input.fill("Áo sơ mi dài tay công sở")
    prod_input.press("Enter")
    time.sleep(2)

    val2 = page.evaluate("""() => ({
        feat: document.querySelector('input[aria-label*="Tính năng"]')?.value,
        bene: document.querySelector('input[aria-label*="Lợi ích"]')?.value,
        script: document.querySelector('textarea[aria-label*="Nội dung kịch bản"]')?.value
    })""")
    print("Áo sơ mi dài tay Result:", val2)
    assert "gấm" not in val2["feat"], f"Lỗi: gấm vẫn xuất hiện trong tính năng: {val2['feat']}"
    assert "áo dài" not in val2["script"].lower(), f"Lỗi: kịch bản vẫn nói áo dài: {val2['script']}"
    assert "sơ mi" in val2["feat"] or "sơ mi" in val2["script"].lower()

    # 3. Change to Cáp sạc dài 2m (tech item with 'dài')
    print("\n--- TEST 3: ĐỔI SANG CÁP SẠC DÀI 2M (ĐỒ CÔNG NGHỆ) ---")
    prod_input.fill("Cáp sạc dài 2m Type C")
    prod_input.press("Enter")
    time.sleep(2)

    val3 = page.evaluate("""() => ({
        feat: document.querySelector('input[aria-label*="Tính năng"]')?.value,
        bene: document.querySelector('input[aria-label*="Lợi ích"]')?.value,
        script: document.querySelector('textarea[aria-label*="Nội dung kịch bản"]')?.value
    })""")
    print("Cáp sạc Result:", val3)
    assert "gấm" not in val3["feat"]
    assert "áo dài" not in val3["script"].lower()
    assert "sạc" in val3["feat"] or "sạc" in val3["script"].lower()

    # 4. Click Reset button
    print("\n--- TEST 4: BẤM NÚT TẠO SẢN PHẨM MỚI (RESET) ---")
    btn_reset = page.locator('button:has-text("Tạo Sản Phẩm Mới (Xóa Hết Cũ)")').first
    btn_reset.click()
    time.sleep(2)

    val4 = page.evaluate("""() => ({
        name: document.querySelector('input[aria-label="Tên sản phẩm:"]')?.value,
        feat: document.querySelector('input[aria-label*="Tính năng"]')?.value,
        bene: document.querySelector('input[aria-label*="Lợi ích"]')?.value
    })""")
    print("Reset Result:", val4)
    assert val4["name"] == ""
    assert val4["feat"] == ""
    assert val4["bene"] == ""

    print("\n🎉 TOÀN BỘ LUỒNG TRÊN GIAO DIỆN HOẠT ĐỘNG HOÀN HẢO!")
    browser.close()
