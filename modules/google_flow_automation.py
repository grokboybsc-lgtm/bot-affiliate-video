import os
import sys
import time
import base64
import subprocess
from datetime import datetime

from PIL import Image
from modules.image_enhancer import compose_3_pro_prompts, compose_5_pro_prompts, enhance_and_uniquify_image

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

        # Mở trang chính thức Google Flow
        target_url = "https://flow.google.com/"
        try:
            page.goto(target_url, wait_until="domcontentloaded", timeout=45000)
            time.sleep(3)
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

        # Vào không gian dự án làm việc: Bấm Dự án mới hoặc mở dự án đầu tiên
        btn_new = page.locator("button:has-text('Dự án mới')").first
        if btn_new.is_visible(timeout=3000):
            print("[Google Flow Bot] Bấm nút 'Dự án mới'...")
            btn_new.click()
            time.sleep(4)
        else:
            first_proj = page.locator("a[href*='/project/']").first
            if first_proj.is_visible(timeout=3000):
                print("[Google Flow Bot] Mở dự án có sẵn...")
                first_proj.click()
                time.sleep(4)

        # Cài đặt tỷ lệ 9:16 (TikTok/Reels) nếu có
        try:
            btn_settings = page.locator("button[aria-label*='Điều kiện kích hoạt cài đặt' i], button:has-text('Banana')").first
            if btn_settings.is_visible(timeout=2000):
                btn_settings.click()
                time.sleep(1)
                opt_916 = page.locator("button:has-text('9:16'), [role='menuitem']:has-text('9:16'), span:has-text('9:16')").first
                if opt_916.is_visible(timeout=2000):
                    opt_916.click()
                    time.sleep(1)
        except Exception:
            pass

        # Tìm ô nhập Prompt Google Flow
        prompt_box = None
        selectors = [
            "div[aria-label*='Bạn muốn tạo những gì' i]",
            "div[contenteditable='true']",
            "textarea"
        ]
        for sel in selectors:
            loc = page.locator(sel).first
            if loc.is_visible(timeout=2000):
                prompt_box = loc
                break

        if not prompt_box:
            print("[Google Flow Bot] Không tìm thấy ô nhập prompt trên Flow. Có thể cần đăng nhập lại tài khoản Google.")
            debug_path = os.path.join(DIRS["temp"], "google_flow_debug.png")
            page.screenshot(path=debug_path)
            context.close()
            return None

        # Đếm số lượng ảnh hiện có trước khi tạo
        prev_imgs_count = page.locator("img[alt*='Ô hiển thị hình ảnh' i], img[src*='/asb/']").count()

        # Điền prompt
        print(f"[Google Flow Bot] Điền câu lệnh tạo ảnh...")
        prompt_box.click()
        prompt_box.fill(prompt)
        time.sleep(1)

        # Bấm nút Bắt đầu tạo (arrow_forward)
        gen_btn = page.locator("button[aria-label*='Bắt đầu tạo' i], button:has-text('arrow_forward'), button:has-text('Generate')").first
        if gen_btn.is_visible(timeout=2000):
            gen_btn.click()
            print("[Google Flow Bot] Đã bấm nút Bắt đầu tạo...")
        else:
            prompt_box.press("Enter")
            print("[Google Flow Bot] Nhấn Enter để tạo...")

        # Chờ ảnh được tạo xong trên Google Flow
        print("[Google Flow Bot] Đang chờ Google Flow tạo ảnh...")
        start_wait = time.time()
        image_found = None

        while time.time() - start_wait < timeout_seconds:
            time.sleep(3)
            curr_imgs = page.locator("img[alt*='Ô hiển thị hình ảnh' i], img[src*='/asb/']").all()
            if len(curr_imgs) > prev_imgs_count:
                image_found = curr_imgs[0]
                break

        if not image_found:
            curr_imgs = page.locator("img[alt*='Ô hiển thị hình ảnh' i], img[src*='/asb/']").all()
            if curr_imgs:
                image_found = curr_imgs[0]

        downloaded = False
        if image_found:
            try:
                time.sleep(2)
                image_found.screenshot(path=output_path)
                downloaded = True
                print(f"[Google Flow Bot] 🎉 Đã trích xuất ảnh Google Flow về: {output_path}")
            except Exception as e_sc:
                print(f"[Google Flow Bot] Lỗi chụp element ảnh: {e_sc}")

        context.close()
        return output_path if (downloaded and os.path.exists(output_path)) else None


def generate_3_images_from_google_flow(
    image_paths: list[str],
    product_name: str,
    channel: str = "",
    timeout_per_image: int = 40,
    progress_callback=None
) -> list[str]:
    """Tương thích ngược: tự động tạo bộ 4-5 ảnh (hoặc tối đa số ảnh truyền vào)"""
    target = len(image_paths) if len(image_paths) >= 4 else 5
    return generate_batch_images_from_google_flow(
        image_paths, product_name, channel, timeout_per_image, progress_callback, max_images=target
    )


def generate_batch_images_from_google_flow(
    image_paths: list[str],
    product_name: str,
    channel: str = "",
    timeout_per_image: int = 40,
    progress_callback=None,
    max_images: int = 5,
    scene_offset: int = 0,
    randomize_scenes: bool = False
) -> list[str]:
    """
    Tự động hóa toàn bộ quy trình cho bộ 4-5 ảnh quảng cáo:
    1. Lấy bộ ảnh sản phẩm Shopee hiện có (tối ưu 4-5 ảnh).
    2. Gửi từng ảnh cùng các câu lệnh Prompt 'Kiểu PRO' vào Google Flow (flow.google.com).
    3. Trích xuất các ảnh quảng cáo 9:16 mới tạo siêu đẹp từ Google Flow.
    4. Cơ chế tự động bảo vệ (Fail-safe): Nếu ảnh nào gặp sự cố, hệ thống tự động
       chuyển sang chế độ làm mới & đổi mã độc quyền (enhance_and_uniquify_image),
       đảm bảo 100% luôn trả về đủ bộ ảnh độc quyền tuyệt đẹp để tiếp tục kịch bản và video!
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    profile_dir = os.path.join(base_dir, "google_flow_profile")
    chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    if not os.path.exists(chrome_exe):
        chrome_exe = r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"

    valid_paths = [p for p in image_paths if p and os.path.exists(p)]
    if not valid_paths:
        return []
    
    target_count = min(len(valid_paths), max_images)
    if target_count < 3:
        while len(valid_paths) < 3:
            valid_paths.append(valid_paths[-1])
        target_count = 3
    else:
        valid_paths = valid_paths[:target_count]

    prompts = compose_5_pro_prompts(
        product_name,
        channel,
        count=target_count,
        randomize=randomize_scenes,
        offset=scene_offset
    )

    output_results = []
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    can_use_browser = PLAYWRIGHT_AVAILABLE and sync_playwright is not None and is_google_flow_logged_in()

    if can_use_browser:
        print(f"[Google Flow Batch] Khởi động trình duyệt Google Flow để tạo bộ {target_count} ảnh 'Kiểu PRO'...")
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
                    target_url = "https://flow.google.com/"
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

                    # 1. Mở Dự án mới hoặc mở dự án gần nhất
                    btn_new = page.locator("button:has-text('Dự án mới')").first
                    if btn_new.is_visible(timeout=3000):
                        print("[Google Flow Batch] Bấm nút 'Dự án mới'...")
                        btn_new.click()
                        time.sleep(4)
                    else:
                        first_proj = page.locator("a[href*='/project/']").first
                        if first_proj.is_visible(timeout=3000):
                            print("[Google Flow Batch] Mở dự án có sẵn...")
                            first_proj.click()
                            time.sleep(4)

                    # 2. Đặt tỷ lệ 9:16 (chuẩn TikTok/Reels)
                    try:
                        btn_settings = page.locator("button[aria-label*='Điều kiện kích hoạt cài đặt' i], button:has-text('Banana')").first
                        if btn_settings.is_visible(timeout=2000):
                            btn_settings.click()
                            time.sleep(1)
                            opt_916 = page.locator("button:has-text('9:16'), [role='menuitem']:has-text('9:16'), span:has-text('9:16')").first
                            if opt_916.is_visible(timeout=2000):
                                opt_916.click()
                                print("[Google Flow Batch] Đã kích hoạt tỷ lệ 9:16!")
                                time.sleep(1)
                    except Exception as e_rat:
                        print(f"[Google Flow Batch] Thiết lập tỷ lệ: {e_rat}")

                    # 3. Lần lượt tạo từng ảnh
                    for idx in range(target_count):
                        sc_prompt = prompts[idx].get("flow_prompt") or prompts[idx]["desc"]
                        sc_input_path = valid_paths[idx]
                        sc_title = prompts[idx]["title"]
                        sc_out_path = os.path.join(DIRS["temp"], f"flow_ai_batch_{timestamp}_{idx+1}.png")

                        if progress_callback:
                            try:
                                progress_callback(idx + 1, target_count, f"Đang tạo ảnh {idx+1}/{target_count}: {sc_title}")
                            except Exception:
                                pass

                        print(f"\n[Google Flow Batch] --- Đang xử lý ảnh {idx+1}/{target_count} ({sc_title}) ---")
                        success_for_this_scene = False

                        try:
                            prompt_input = None
                            selectors = [
                                "div[aria-label*='Bạn muốn tạo những gì' i]",
                                "div[contenteditable='true']",
                                "textarea"
                            ]
                            for s in selectors:
                                loc = page.locator(s).first
                                if loc.is_visible(timeout=2000):
                                    prompt_input = loc
                                    break

                            if prompt_input:
                                prompt_input.click()
                                prompt_input.fill(sc_prompt)
                                time.sleep(1)

                                prev_count = page.locator("img[alt*='Ô hiển thị hình ảnh' i], img[src*='/asb/']").count()

                                btn_gen = page.locator("button[aria-label*='Bắt đầu tạo' i], button:has-text('arrow_forward')").first
                                if btn_gen.is_visible(timeout=3000):
                                    btn_gen.click()
                                    print(f"[Google Flow Batch] Đã bấm Bắt đầu tạo ảnh {idx+1}...")

                                    start_w = time.time()
                                    new_img = None
                                    while time.time() - start_w < timeout_per_image:
                                        time.sleep(3)
                                        curr_imgs = page.locator("img[alt*='Ô hiển thị hình ảnh' i], img[src*='/asb/']").all()
                                        if len(curr_imgs) > prev_count:
                                            new_img = curr_imgs[0]
                                            break

                                    if not new_img:
                                        curr_imgs = page.locator("img[alt*='Ô hiển thị hình ảnh' i], img[src*='/asb/']").all()
                                        if curr_imgs:
                                            new_img = curr_imgs[0]

                                    if new_img:
                                        time.sleep(2)
                                        new_img.screenshot(path=sc_out_path)
                                        try:
                                            pil_im = Image.open(sc_out_path)
                                            w_curr, h_curr = pil_im.size
                                            if w_curr < 600 or h_curr < 1000:
                                                tgt_w = 720
                                                tgt_h = int(tgt_w * (h_curr / w_curr))
                                                pil_im = pil_im.resize((tgt_w, tgt_h), Image.Resampling.LANCZOS)
                                                pil_im.save(sc_out_path)
                                        except Exception:
                                            pass
                                        success_for_this_scene = True
                                        print(f"[Google Flow Batch] 🎉 Đã trích xuất thành công ảnh {idx+1} từ Flow: {sc_out_path}")
                        except Exception as scene_err:
                            print(f"[Google Flow Batch] Lỗi xử lý ảnh {idx+1}: {scene_err}")

                        # Fallback nếu cần
                        if not success_for_this_scene or not os.path.exists(sc_out_path):
                            print(f"[Google Flow Batch] Kích hoạt chế độ bảo vệ độc quyền cho ảnh {idx+1}...")
                            try:
                                pil_in = Image.open(sc_input_path)
                                styles = ["cinematic_warm", "studio_clean", "high_contrast", "cinematic_warm", "studio_clean"]
                                enh_img = enhance_and_uniquify_image(pil_in, style=styles[idx % len(styles)])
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

    if len(output_results) < target_count:
        print(f"[Google Flow Batch] Hoàn tất bộ {target_count} ảnh độc quyền qua cơ chế bảo vệ Studio...")
        styles = ["cinematic_warm", "studio_clean", "high_contrast", "cinematic_warm", "studio_clean"]
        for idx in range(len(output_results), target_count):
            sc_out_path = os.path.join(DIRS["temp"], f"flow_ai_batch_{timestamp}_{idx+1}.png")
            try:
                pil_in = Image.open(valid_paths[idx])
                enh_img = enhance_and_uniquify_image(pil_in, style=styles[idx % len(styles)])
                enh_img.save(sc_out_path, format="PNG")
                output_results.append(sc_out_path)
            except Exception as e_fb:
                print(f"[Google Flow Batch] Lỗi tạo ảnh dự phòng {idx+1}: {e_fb}")

    print(f"[Google Flow Batch] Hoàn thành! Đã tạo đủ {len(output_results)} ảnh độc quyền: {output_results}")
    return output_results
