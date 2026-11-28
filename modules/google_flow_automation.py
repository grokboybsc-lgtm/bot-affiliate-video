import os
import sys
import time
import base64
import subprocess
from datetime import datetime

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except (ImportError, ModuleNotFoundError):
    sync_playwright = None
    PLAYWRIGHT_AVAILABLE = False

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DIRS

def is_google_flow_logged_in() -> bool:
    """Kiểm tra xem thư mục profile của Google Flow đã tồn tại và có dữ liệu hay chưa"""
    if not PLAYWRIGHT_AVAILABLE:
        return False
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    profile_dir = os.path.join(base_dir, "google_flow_profile")
    if os.path.exists(profile_dir) and len(os.listdir(profile_dir)) > 3:
        return True
    return False

def _clean_zombie_chrome(profile_dir: str):
    """Dọn dẹp lock file Chrome để tránh xung đột ProcessSingleton"""
    lock_files = ["lockfile", "SingletonLock", "SingletonCookie", "SingletonSocket"]
    for lf in lock_files:
        fpath = os.path.join(profile_dir, lf)
        if os.path.exists(fpath):
            try:
                os.remove(fpath)
            except Exception:
                pass

def generate_image_from_google_flow(prompt: str, image_path: str = None, output_path: str = None, timeout_seconds: int = 90) -> str | None:
    """
    Tự động hóa 100% việc tạo ảnh quảng cáo từ Google Flow / ImageFX:
    1. Khởi động Chrome với phiên đăng nhập Google của người dùng.
    2. Điều hướng vào trang ImageFX / Google Flow.
    3. Đính kèm ảnh tham chiếu (nếu giao diện hỗ trợ) hoặc điền câu lệnh Prompt 'Kiểu PRO'.
    4. Bấm nút Generate (Tạo ảnh).
    5. Chờ AI render xong ảnh chất lượng cao.
    6. Trích xuất file ảnh tải về thư mục dự án và trả về đường dẫn file.
    """
    if not PLAYWRIGHT_AVAILABLE or sync_playwright is None:
        print("[Google Flow Bot] Playwright chưa khả dụng.")
        return None

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    profile_dir = os.path.join(base_dir, "google_flow_profile")
    chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    if not os.path.exists(chrome_exe):
        chrome_exe = r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"

    if not output_path:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(DIRS["temp"], f"flow_ai_{timestamp}.png")

    print(f"\n[Google Flow Bot] Bắt đầu tự động tạo ảnh với prompt: '{prompt[:100]}...'")

    with sync_playwright() as p:
        _clean_zombie_chrome(profile_dir)
        launch_args = {
            "user_data_dir": profile_dir,
            "headless": True, # Chạy ngầm mượt mà
            "args": [
                "--no-sandbox",
                "--disable-gpu",
                "--disable-blink-features=AutomationControlled"
            ]
        }
        if os.path.exists(chrome_exe):
            launch_args["executable_path"] = chrome_exe

        try:
            context = p.chromium.launch_persistent_context(**launch_args)
            print("[Google Flow Bot] Đã khởi động Chrome ngầm với profile Google.")
        except Exception as launch_err:
            print(f"[Google Flow Bot] Lỗi khởi động Chrome: {launch_err}")
            try:
                subprocess.run(["taskkill", "/F", "/IM", "chrome.exe", "/T"], capture_output=True, timeout=3)
                time.sleep(1)
                _clean_zombie_chrome(profile_dir)
                context = p.chromium.launch_persistent_context(**launch_args)
            except Exception as e2:
                print(f"[Google Flow Bot] Không thể mở Chrome: {e2}")
                return None

        page = context.pages[0] if context.pages else context.new_page()

        # Mở trang ImageFX / Google Flow
        target_url = "https://aitestkitchen.withgoogle.com/tools/image-fx"
        try:
            page.goto(target_url, wait_until="domcontentloaded", timeout=45000)
            time.sleep(4)
        except Exception as e:
            print(f"[Google Flow Bot] Tải trang {target_url} gặp lỗi: {e}")

        # Xử lý các popup chấp thuận điều khoản nếu có
        try:
            for btn_txt in ["Accept", "I agree", "Got it", "Tiếp tục", "Đồng ý", "Chấp nhận"]:
                agree_btn = page.locator(f"button:has-text('{btn_txt}')").first
                if agree_btn.is_visible(timeout=1500):
                    agree_btn.click()
                    time.sleep(1)
        except Exception:
            pass

        # Tìm ô nhập Prompt
        prompt_box = None
        selectors = [
            'textarea[placeholder*="Describe" i]',
            'textarea[placeholder*="Mô tả" i]',
            'textarea',
            'div[contenteditable="true"]',
            'input[type="text"]'
        ]
        for sel in selectors:
            loc = page.locator(sel).first
            if loc.is_visible(timeout=2000):
                prompt_box = loc
                break

        if not prompt_box:
            print("[Google Flow Bot] Không tìm thấy ô nhập prompt. Có thể cần đăng nhập lại tài khoản Google.")
            debug_path = os.path.join(DIRS["temp"], "google_flow_debug.png")
            page.screenshot(path=debug_path)
            context.close()
            return None

        # Tải ảnh tham chiếu lên nếu có
        if image_path and os.path.exists(image_path):
            file_inputs = page.locator('input[type="file"]')
            if file_inputs.count() > 0:
                try:
                    file_inputs.first.set_input_files(os.path.abspath(image_path))
                    print(f"[Google Flow Bot] Đã nạp ảnh tham chiếu: {image_path}")
                    time.sleep(2)
                except Exception as up_err:
                    print(f"[Google Flow Bot] Tải ảnh tham chiếu: {up_err}")

        # Điền prompt
        print(f"[Google Flow Bot] Điền câu lệnh tạo ảnh...")
        prompt_box.click()
        prompt_box.fill(prompt)
        time.sleep(1)

        # Bấm nút Tạo (Generate)
        gen_btn = page.locator('button:has-text("Generate"), button:has-text("Tạo"), button[aria-label*="Generate" i]').first
        if gen_btn.is_visible(timeout=2000):
            gen_btn.click()
            print("[Google Flow Bot] Đã bấm nút Generate...")
        else:
            prompt_box.press("Enter")
            print("[Google Flow Bot] Nhấn Enter để tạo...")

        # Chờ ảnh được tạo xong
        print("[Google Flow Bot] Đang chờ Google Flow tạo ảnh...")
        start_wait = time.time()
        image_found = None

        while time.time() - start_wait < timeout_seconds:
            time.sleep(3)
            img_candidates = page.locator('img[src*="googleusercontent"], img[src*="blob:"], img[alt*="Generated" i]')
            if img_candidates.count() > 0:
                for idx in range(img_candidates.count()):
                    cand = img_candidates.nth(idx)
                    box = cand.bounding_box()
                    if box and box["width"] > 200 and box["height"] > 200:
                        image_found = cand
                        break
            if image_found:
                print("[Google Flow Bot] 🎉 Đã phát hiện ảnh kết quả tạo thành công!")
                time.sleep(2)
                break

        # Tải ảnh về
        downloaded = False
        if image_found:
            try:
                dl_btn = page.locator('button[aria-label*="Download" i], button:has-text("Download"), button[title*="Download" i]').first
                if dl_btn.is_visible(timeout=2000):
                    with page.expect_download(timeout=10000) as download_info:
                        dl_btn.click()
                    download = download_info.value
                    download.save_as(output_path)
                    downloaded = True
                    print(f"[Google Flow Bot] Đã tải ảnh qua nút Download về: {output_path}")
            except Exception:
                pass

            if not downloaded:
                try:
                    src = image_found.get_attribute("src")
                    if src and src.startswith("http"):
                        import urllib.request
                        req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
                        with urllib.request.urlopen(req, timeout=15) as resp:
                            with open(output_path, "wb") as f_out:
                                f_out.write(resp.read())
                        downloaded = True
                        print(f"[Google Flow Bot] Đã tải ảnh qua URL về: {output_path}")
                    elif src and src.startswith("data:image"):
                        b64 = src.split(",", 1)[1]
                        with open(output_path, "wb") as f_out:
                            f_out.write(base64.b64decode(b64))
                        downloaded = True
                    else:
                        image_found.screenshot(path=output_path)
                        downloaded = True
                        print(f"[Google Flow Bot] Đã chụp ảnh phần tử về: {output_path}")
                except Exception as get_err:
                    print(f"[Google Flow Bot] Lỗi trích xuất ảnh: {get_err}")

        context.close()
        return output_path if (downloaded and os.path.exists(output_path)) else None
