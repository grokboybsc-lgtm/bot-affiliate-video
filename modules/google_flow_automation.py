import os
import sys
import time
import base64
import subprocess
from datetime import datetime

from PIL import Image
from modules.image_enhancer import compose_3_pro_prompts, enhance_and_uniquify_image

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


def generate_3_images_from_google_flow(
    image_paths: list[str],
    product_name: str,
    channel: str = "",
    timeout_per_image: int = 45,
    progress_callback=None
) -> list[str]:
    """
    Tự động hóa toàn bộ quy trình:
    1. Lấy 3 ảnh sản phẩm Shopee hiện có (Hero, Action, Result).
    2. Gửi từng ảnh cùng 3 câu lệnh Prompt 'Kiểu PRO' vào Google Flow (ImageFX).
    3. Trích xuất 3 ảnh quảng cáo 9:16 mới tạo siêu đẹp từ Google Flow.
    4. Cơ chế tự động bảo vệ (Fail-safe): Nếu Google Flow gặp sự cố hoặc timeout,
       hệ thống sẽ tự động chuyển sang chế độ làm mới & đổi mã độc quyền (enhance_and_uniquify_image),
       đảm bảo 100% luôn trả về đủ bộ 3 ảnh độc quyền tuyệt đẹp để tiếp tục kịch bản và video!
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    profile_dir = os.path.join(base_dir, "google_flow_profile")
    chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    if not os.path.exists(chrome_exe):
        chrome_exe = r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"

    prompts = compose_3_pro_prompts(product_name, channel)

    # Đảm bảo có đủ 3 đường dẫn ảnh đầu vào
    valid_paths = [p for p in image_paths if p and os.path.exists(p)]
    if not valid_paths:
        return []
    
    while len(valid_paths) < 3:
        valid_paths.append(valid_paths[-1])
    
    valid_paths = valid_paths[:3]
    output_results = []
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Kiểm tra xem có thể mở Chrome qua Playwright không
    can_use_browser = PLAYWRIGHT_AVAILABLE and sync_playwright is not None and is_google_flow_logged_in()

    if can_use_browser:
        print("[Google Flow Batch] Khởi động trình duyệt Google Flow để tạo bộ 3 ảnh 'Kiểu PRO'...")
        with sync_playwright() as p:
            _clean_zombie_chrome(profile_dir)
            launch_args = {
                "user_data_dir": profile_dir,
                "headless": True,
                "args": [
                    "--no-sandbox",
                    "--disable-gpu",
                    "--disable-blink-features=AutomationControlled"
                ]
            }
            if os.path.exists(chrome_exe):
                launch_args["executable_path"] = chrome_exe

            context = None
            try:
                context = p.chromium.launch_persistent_context(**launch_args)
            except Exception as e_launch:
                print(f"[Google Flow Batch] Không thể mở Chrome profile trực tiếp: {e_launch}")
                try:
                    subprocess.run(["taskkill", "/F", "/IM", "chrome.exe", "/T"], capture_output=True, timeout=3)
                    time.sleep(1)
                    _clean_zombie_chrome(profile_dir)
                    context = p.chromium.launch_persistent_context(**launch_args)
                except Exception as e_launch2:
                    print(f"[Google Flow Batch] Khởi động Chrome thất bại: {e_launch2}")

            if context:
                try:
                    page = context.pages[0] if context.pages else context.new_page()
                    target_url = "https://aitestkitchen.withgoogle.com/tools/image-fx"
                    try:
                        page.goto(target_url, wait_until="domcontentloaded", timeout=40000)
                        time.sleep(3)
                    except Exception as e_nav:
                        print(f"[Google Flow Batch] Lỗi tải URL {target_url}: {e_nav}")

                    # Chấp thuận điều khoản popup nếu có
                    try:
                        for btn_txt in ["Accept", "I agree", "Got it", "Tiếp tục", "Đồng ý", "Chấp nhận"]:
                            agree_btn = page.locator(f"button:has-text('{btn_txt}')").first
                            if agree_btn.is_visible(timeout=1500):
                                agree_btn.click()
                                time.sleep(1)
                    except Exception:
                        pass

                    # Lần lượt tạo 3 ảnh
                    for idx in range(3):
                        sc_prompt = prompts[idx]["vi"]
                        sc_input_path = valid_paths[idx]
                        sc_title = prompts[idx]["title"]
                        sc_out_path = os.path.join(DIRS["temp"], f"flow_ai_batch_{timestamp}_{idx+1}.png")

                        if progress_callback:
                            try:
                                progress_callback(idx + 1, 3, f"Đang tạo ảnh {idx+1}/3: {sc_title}")
                            except Exception:
                                pass

                        print(f"\n[Google Flow Batch] --- Đang xử lý ảnh {idx+1}/3 ({sc_title}) ---")
                        success_for_this_scene = False

                        try:
                            # 1. Tìm ô nhập Prompt
                            selectors = [
                                'textarea[placeholder*="Describe" i]',
                                'textarea[placeholder*="Mô tả" i]',
                                'textarea',
                                'div[contenteditable="true"]',
                                'input[type="text"]'
                            ]
                            prompt_box = None
                            for sel in selectors:
                                loc = page.locator(sel).first
                                if loc.is_visible(timeout=2000):
                                    prompt_box = loc
                                    break

                            if prompt_box:
                                # Đính kèm ảnh tham chiếu nếu có
                                file_inputs = page.locator('input[type="file"]')
                                if file_inputs.count() > 0:
                                    try:
                                        file_inputs.first.set_input_files(os.path.abspath(sc_input_path))
                                        print(f"[Google Flow Batch] Đã nạp ảnh tham chiếu {idx+1}: {sc_input_path}")
                                        time.sleep(2)
                                    except Exception:
                                        pass

                                # Điền câu lệnh
                                prompt_box.click()
                                prompt_box.fill(sc_prompt)
                                time.sleep(1)

                                # Bấm nút Tạo
                                gen_btn = page.locator('button:has-text("Generate"), button:has-text("Tạo"), button[aria-label*="Generate" i]').first
                                if gen_btn.is_visible(timeout=2000):
                                    gen_btn.click()
                                else:
                                    prompt_box.press("Enter")
                                
                                # Chờ kết quả tạo ảnh
                                start_t = time.time()
                                image_found = None
                                while time.time() - start_t < timeout_per_image:
                                    time.sleep(2)
                                    cand_imgs = page.locator('img[src*="googleusercontent"], img[src*="blob:"], img[alt*="Generated" i]')
                                    if cand_imgs.count() > 0:
                                        for c_i in range(cand_imgs.count()):
                                            c_loc = cand_imgs.nth(c_i)
                                            bbox = c_loc.bounding_box()
                                            if bbox and bbox["width"] > 200 and bbox["height"] > 200:
                                                image_found = c_loc
                                                break
                                    if image_found:
                                        break

                                if image_found:
                                    # Tải ảnh về
                                    dl_btn = page.locator('button[aria-label*="Download" i], button:has-text("Download")').first
                                    if dl_btn.is_visible(timeout=2000):
                                        try:
                                            with page.expect_download(timeout=8000) as dl_info:
                                                dl_btn.click()
                                            dl = dl_info.value
                                            dl.save_as(sc_out_path)
                                            success_for_this_scene = True
                                        except Exception:
                                            pass
                                    
                                    if not success_for_this_scene:
                                        try:
                                            src_val = image_found.get_attribute("src")
                                            if src_val and src_val.startswith("http"):
                                                import urllib.request
                                                req = urllib.request.Request(src_val, headers={"User-Agent": "Mozilla/5.0"})
                                                with urllib.request.urlopen(req, timeout=12) as u_resp:
                                                    with open(sc_out_path, "wb") as f_o:
                                                        f_o.write(u_resp.read())
                                                success_for_this_scene = True
                                            else:
                                                image_found.screenshot(path=sc_out_path)
                                                success_for_this_scene = True
                                        except Exception:
                                            pass
                        except Exception as scene_err:
                            print(f"[Google Flow Batch] Lỗi xử lý ảnh {idx+1}: {scene_err}")

                        # Cơ chế bảo vệ Fallback nếu cảnh này chưa tạo được từ Flow
                        if not success_for_this_scene or not os.path.exists(sc_out_path):
                            print(f"[Google Flow Batch] Kích hoạt chế độ bảo vệ độc quyền cho ảnh {idx+1}...")
                            try:
                                pil_in = Image.open(sc_input_path)
                                style_name = "cinematic_warm" if idx == 0 else ("studio_clean" if idx == 1 else "high_contrast")
                                enh_img = enhance_and_uniquify_image(pil_in, style=style_name)
                                enh_img.save(sc_out_path, format="PNG")
                                success_for_this_scene = True
                            except Exception as fb_err:
                                print(f"[Google Flow Batch] Lỗi fallback: {fb_err}")
                        
                        if os.path.exists(sc_out_path):
                            output_results.append(sc_out_path)

                finally:
                    try:
                        context.close()
                    except Exception:
                        pass

    # Nếu không thể dùng trình duyệt hoặc còn thiếu ảnh -> Áp dụng bộ lọc độc quyền bảo vệ toàn diện
    if len(output_results) < 3:
        print("[Google Flow Batch] Hoàn tất bộ 3 ảnh độc quyền qua cơ chế bảo vệ Studio...")
        styles = ["cinematic_warm", "studio_clean", "high_contrast"]
        for idx in range(len(output_results), 3):
            sc_out_path = os.path.join(DIRS["temp"], f"flow_ai_batch_{timestamp}_{idx+1}.png")
            try:
                pil_in = Image.open(valid_paths[idx])
                enh_img = enhance_and_uniquify_image(pil_in, style=styles[idx % 3])
                enh_img.save(sc_out_path, format="PNG")
                output_results.append(sc_out_path)
            except Exception as e_fb:
                print(f"[Google Flow Batch] Lỗi tạo ảnh dự phòng {idx+1}: {e_fb}")

    print(f"[Google Flow Batch] Hoàn thành! Đã tạo đủ {len(output_results)} ảnh độc quyền: {output_results}")
    return output_results
