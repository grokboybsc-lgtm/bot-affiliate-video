import os
import re
import sys
import time
import base64
import subprocess
import threading
import traceback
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

_FLOW_PROFILE_LOCK = threading.Lock()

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


def _ensure_normal_composer_mode(page) -> None:
    """Đóng bảng Tác nhân Flow (nếu đang mở) và tắt chế độ spark để hiện khung tạo Video/Ảnh chuẩn."""
    try:
        close_agent = page.locator("button:has-text('right_panel_close'):visible").first
        if close_agent.count() > 0 and close_agent.is_visible(timeout=800):
            close_agent.click()
            time.sleep(0.8)
    except Exception:
        pass

    try:
        spark_btn = page.locator("button[aria-label='Tác nhân Flow']:visible").first
        if spark_btn.count() > 0 and spark_btn.is_visible(timeout=1000):
            if (spark_btn.inner_text() or "").strip() == "spark":
                spark_btn.click()
                time.sleep(1.0)
    except Exception:
        pass


def _save_flow_debug_state(page, debug_img: str, err: Exception = None) -> None:
    """Lưu ảnh chụp màn hình Google Flow và log lỗi chi tiết để chuẩn đoán."""
    if page is not None:
        try:
            page.screenshot(path=debug_img)
        except Exception:
            pass
    if err is not None:
        try:
            err_log = os.path.join(DIRS["temp"], "google_flow_error.log")
            cur_url = ""
            try:
                cur_url = page.url if page is not None else ""
            except Exception:
                pass
            with open(err_log, "a", encoding="utf-8") as ef:
                ef.write(f"\n[{datetime.now().isoformat()}] URL={cur_url}\n")
                ef.write(traceback.format_exc())
        except Exception:
            pass


def _open_flow_project(page, account_slot: int = 0) -> str:
    """
    Điều hướng vào dự án làm việc trên https://flow.google.com/ theo slot tài khoản (/u/0/, /u/1/...).
    Trả về: 'ok', 'login_required', hoặc 'unavailable'.
    """
    target_url = f"https://flow.google.com/u/{account_slot}/" if account_slot > 0 else "https://flow.google.com/"
    page.goto(target_url, wait_until="domcontentloaded", timeout=45000)

    # Chờ SPA render xong (hoặc chuyển hướng sang login) tối đa 12s
    for _ in range(12):
        if "accounts.google.com" in page.url:
            return "login_required"
        ready = page.locator("a[href*='/project/']:visible, button:has-text('Dự án mới'):visible, [contenteditable='true']:visible").first
        if ready.count() > 0:
            try:
                if ready.is_visible(timeout=500):
                    break
            except Exception:
                pass
        time.sleep(1.0)

    if "accounts.google.com" in page.url:
        return "login_required"

    if account_slot > 0 and f"/u/{account_slot}" not in page.url:
        return "unavailable"

    for btn_txt in ["Accept", "I agree", "Got it", "Tiếp tục", "Đồng ý", "Chấp nhận"]:
        try:
            agree_btn = page.locator(f"button:has-text('{btn_txt}')").first
            if agree_btn.is_visible(timeout=800):
                agree_btn.click(timeout=5000)
                time.sleep(0.8)
        except Exception:
            pass

    first_proj = page.locator("a[href*='/project/']").first
    if first_proj.is_visible(timeout=4000):
        print(f"[Google Flow Video] Mở dự án Google Flow sẵn có (tài khoản #{account_slot})...")
        first_proj.click(timeout=10000)
    else:
        btn_new = page.locator("button:has-text('Dự án mới')").first
        if btn_new.is_visible(timeout=3000):
            print(f"[Google Flow Video] Tạo dự án Google Flow mới (tài khoản #{account_slot})...")
            btn_new.click(timeout=10000)

    # Chờ khung soạn thảo trong project xuất hiện
    for _ in range(10):
        composer = page.locator("div[aria-label*='Bạn muốn tạo những gì' i]:visible, [contenteditable='true']:visible, button[aria-label*='Điều kiện kích hoạt cài đặt' i]:visible").first
        if composer.count() > 0:
            try:
                if composer.is_visible(timeout=500):
                    break
            except Exception:
                pass
        time.sleep(1.0)

    _ensure_normal_composer_mode(page)
    return "ok"


def _configure_flow_video_settings(page) -> None:
    """Bật chế độ tạo Video mặc định: Omni 1.2 Flash, Thành phần, 9:16, 360p, 15 giây, x1 (20 tín dụng)."""
    _ensure_normal_composer_mode(page)
    settings_btn = page.locator("button[aria-label*='Điều kiện kích hoạt cài đặt' i]:visible").first
    if not settings_btn.is_visible(timeout=4000):
        return

    settings_btn.click()
    time.sleep(1)
    for opt_text in ["Video", "Thành phần", "9:16", "360p", "x1"]:
        try:
            opt = page.locator(f".cdk-overlay-container [role='radio']:has-text('{opt_text}')").first
            if opt.count() > 0 and opt.is_visible(timeout=1500):
                if opt.get_attribute("aria-checked") != "true":
                    opt.click()
                    time.sleep(0.35)
        except Exception:
            pass

    # Đảm bảo mô hình là Omni 1.2 Flash
    try:
        mbtn = page.locator(".cdk-overlay-container button[aria-label='Chọn nhóm mô hình']").first
        if mbtn.count() > 0 and mbtn.is_visible(timeout=1500):
            if "Omni 1.2 Flash" not in (mbtn.inner_text() or ""):
                mbtn.click()
                time.sleep(0.4)
                omni_opt = page.locator(".cdk-overlay-container button:has-text('Omni 1.2 Flash')").last
                if omni_opt.count() > 0 and omni_opt.is_visible(timeout=1500):
                    omni_opt.click()
                    time.sleep(0.35)
                    for opt_text in ["9:16", "360p", "x1"]:
                        opt = page.locator(f".cdk-overlay-container [role='radio']:has-text('{opt_text}')").first
                        if opt.count() > 0 and opt.is_visible(timeout=1000) and opt.get_attribute("aria-checked") != "true":
                            opt.click()
                            time.sleep(0.25)
    except Exception:
        pass

    # Kéo thanh Độ dài lên tối đa 15 giây
    try:
        slider = page.locator(".cdk-overlay-container mat-slider.duration-slider, .cdk-overlay-container input[aria-label='Độ dài']").first
        if slider.count() > 0:
            box = slider.bounding_box()
            if box and box["width"] > 10:
                page.mouse.click(box["x"] + box["width"] - 2, box["y"] + box["height"] / 2)
                time.sleep(0.35)
    except Exception:
        pass

    page.keyboard.press("Escape")
    time.sleep(0.5)


def _get_composer_img_count(page) -> int:
    """Đếm số ảnh sản phẩm đã gắn vào ô nhập câu lệnh của Google Flow."""
    return page.evaluate("""() => {
        const ces = Array.from(document.querySelectorAll("[contenteditable='true']"));
        const ce = ces.find(el => el.getBoundingClientRect().width > 0) || ces[0];
        let box = ce;
        for (let i = 0; i < 6; i++) if (box && box.parentElement) box = box.parentElement;
        return box ? box.querySelectorAll("img").length : 0;
    }""")


def _dismiss_flow_overlays(page) -> None:
    """Đóng sạch mọi lớp phủ CDK overlay/backdrop đang mở để tránh chặn thao tác nhập câu lệnh."""
    for _ in range(4):
        has_backdrop = page.evaluate("() => document.querySelectorAll('.cdk-overlay-backdrop').length > 0")
        if not has_backdrop:
            break
        page.keyboard.press("Escape")
        time.sleep(0.4)
        try:
            bd = page.locator(".cdk-overlay-backdrop").last
            if bd.count() > 0 and bd.is_visible(timeout=400):
                bd.click(force=True, position={"x": 10, "y": 10})
                time.sleep(0.3)
        except Exception:
            pass


def _accept_flow_upload_consent(page) -> bool:
    """Bấm 'Tôi đồng ý' / 'I agree' nếu Google Flow hiện bảng xác nhận quyền sử dụng hình ảnh."""
    clicked = False
    for sel in [
        ".cdk-overlay-container button:has-text('Tôi đồng ý')",
        ".cdk-overlay-container button:has-text('I agree')",
        ".cdk-overlay-container button:has-text('Accept')",
        ".cdk-overlay-container button:has-text('Tiếp tục')",
    ]:
        try:
            btn = page.locator(sel).first
            if btn.count() > 0 and btn.is_visible(timeout=600):
                btn.click()
                clicked = True
                time.sleep(1.0)
                break
        except Exception:
            pass
    return clicked


def _upload_flow_reference_images(page, image_paths: list[str]) -> None:
    """Đính kèm tối đa 4 ảnh sản phẩm vào khung tạo video Google Flow."""
    if not image_paths:
        return

    add_btn = page.locator("button[aria-label*='Thêm thành phần vào ô nhập câu lệnh' i]:visible").first
    if not add_btn.is_visible(timeout=5000):
        return

    target_imgs = image_paths[:4]
    before_imgs = _get_composer_img_count(page)
    _dismiss_flow_overlays(page)

    add_btn.click(timeout=8000)
    time.sleep(0.8)
    _accept_flow_upload_consent(page)

    for attempt in range(2):
        upload_btn = page.locator(".cdk-overlay-container button:has-text('Tải nội dung nghe nhìn lên')").first
        if not upload_btn.is_visible(timeout=3500):
            break
        try:
            with page.expect_file_chooser(timeout=6000) as fc_info:
                upload_btn.click(timeout=6000)
            fc_info.value.set_files(target_imgs)
        except Exception:
            if _accept_flow_upload_consent(page):
                continue
            break

        time.sleep(1.5)
        if _accept_flow_upload_consent(page) and attempt == 0:
            # Lần đầu đồng ý điều khoản có thể hủy lượt upload vừa chọn -> chọn lại file
            ov_txt = page.evaluate("() => document.querySelector('.cdk-overlay-container')?.innerText || ''")
            if "Đang tải lên" not in ov_txt and os.path.basename(target_imgs[0]) not in ov_txt:
                continue
        break

    # Chờ tải lên hoàn tất (tối đa 35s)
    for _ in range(35):
        _accept_flow_upload_consent(page)
        time.sleep(1)
        ov_txt = page.evaluate("() => document.querySelector('.cdk-overlay-container')?.innerText || ''")
        if "Đang tải lên" not in ov_txt:
            time.sleep(1.2)
            break

    # Chọn từng ảnh vừa tải lên -> bấm 'Thêm vào câu lệnh' để gắn chip vào khung prompt
    if _get_composer_img_count(page) < before_imgs + len(target_imgs):
        for img_p in target_imgs:
            fname = os.path.basename(img_p)
            ov_has_menu = page.locator(".cdk-overlay-container button:has-text('Tải nội dung nghe nhìn lên')").first.is_visible(timeout=800)
            if not ov_has_menu and add_btn.is_visible(timeout=2000):
                add_btn.click(timeout=5000)
                time.sleep(0.8)
            item = page.locator(f".cdk-overlay-container button:has-text('{fname}')").last
            if item.count() > 0 and item.is_visible(timeout=2500):
                item.click(timeout=5000)
                time.sleep(0.8)
                btn_add_prompt = page.locator(".cdk-overlay-container button:has-text('Thêm vào câu lệnh')").first
                if btn_add_prompt.count() > 0 and btn_add_prompt.is_visible(timeout=2500):
                    btn_add_prompt.click(timeout=5000)
                    time.sleep(0.8)

    _dismiss_flow_overlays(page)


def _download_flow_video_file(page, context, output_path: str) -> bool:
    """Trích xuất file MP4 gốc từ modal chi tiết video Google Flow."""
    vsrc = None
    for _ in range(15):
        time.sleep(1.0)
        try:
            vsrc = page.evaluate("""() => {
                const vids = Array.from(document.querySelectorAll('video'));
                for (const v of vids) {
                    const s = v.getAttribute('src') || v.currentSrc || '';
                    if (s.startsWith('http')) return s;
                }
                return null;
            }""")
            if vsrc:
                break
        except Exception:
            pass

    if vsrc:
        try:
            resp = context.request.get(vsrc, timeout=30000)
            if resp.status == 200:
                raw = resp.body()
                if len(raw) > 50000:
                    with open(output_path, "wb") as f:
                        f.write(raw)
                    print(f"[Google Flow Video] ✅ Đã tải MP4 trực tiếp: {output_path} ({len(raw):,} bytes)")
                    return True
        except Exception as req_err:
            print(f"[Google Flow Video] Tải trực tiếp lỗi, thử nút Tải xuống: {req_err}")

    # Phương án dự phòng: bấm Tuỳ chọn khác -> Tải xuống
    try:
        more_btn = page.locator("button[aria-label='Tuỳ chọn khác']:visible").first
        if more_btn.is_visible(timeout=3000):
            more_btn.click()
            time.sleep(0.8)
            dl_btn = page.locator(".cdk-overlay-container button:has-text('Tải xuống'), .cdk-overlay-container [role='menuitem']:has-text('Tải xuống')").first
            if dl_btn.is_visible(timeout=3000):
                with page.expect_download(timeout=30000) as dl_info:
                    dl_btn.click()
                dl_info.value.save_as(output_path)
                if os.path.exists(output_path) and os.path.getsize(output_path) > 50000:
                    print(f"[Google Flow Video] ✅ Đã lưu MP4 qua Tải xuống: {output_path}")
                    return True
    except Exception as dl_err:
        print(f"[Google Flow Video] Lỗi fallback Tải xuống: {dl_err}")

    return False


def generate_video_from_google_flow(
    prompt: str,
    image_path=None,
    output_path: str = None,
    timeout_seconds: int = 240
) -> str | None:
    """
    Tự động hóa 100% việc tạo video 9:16 từ https://flow.google.com/:
    1. Kết nối CDP cổng 9223 (nếu đã mở sẵn) hoặc chạy Chrome ngầm bằng google_flow_profile.
    2. Chuyển chế độ sang Video (Thành phần), tỷ lệ 9:16, số lượng x1.
    3. Đính kèm ảnh sản phẩm tham chiếu (nếu có) và điền câu lệnh prompt.
    4. Chờ Google Flow render xong video mới rồi trích xuất file MP4 chất lượng cao về máy.
    """
    if not PLAYWRIGHT_AVAILABLE or sync_playwright is None:
        raise RuntimeError(
            "Tính năng tự động mở Google Flow chỉ hoạt động trên máy tính cá nhân. "
            "Khi chạy trên Cloud / điện thoại, hãy chọn 'Dựng slide ảnh tĩnh' hoặc tải file MP4 có sẵn nhé!"
        )

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    profile_dir = os.path.join(base_dir, "google_flow_profile")
    chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    if not os.path.exists(chrome_exe):
        chrome_exe = r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"

    if not output_path:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(DIRS["temp"], f"flow_video_{timestamp}.mp4")

    valid_images = []
    if isinstance(image_path, (list, tuple)):
        for p_item in image_path:
            if p_item and os.path.exists(p_item):
                valid_images.append(os.path.abspath(p_item))
    elif isinstance(image_path, str) and os.path.exists(image_path):
        valid_images.append(os.path.abspath(image_path))

    print(f"\n[Google Flow Video] Bắt đầu tạo video trên https://flow.google.com/ với {len(valid_images)} ảnh...")
    downloaded_path = None

    with _FLOW_PROFILE_LOCK, sync_playwright() as p:
        browser = None
        context = None
        is_cdp = False

        try:
            browser = p.chromium.connect_over_cdp("http://localhost:9223", timeout=2000)
            if browser.contexts:
                context = browser.contexts[0]
                is_cdp = True
                print("[Google Flow Video] Đã kết nối Chrome Google Flow đang mở qua cổng 9223.")
            else:
                browser = None
        except Exception:
            pass

        if not context:
            _clean_zombie_chrome(profile_dir)
            launch_args = {
                "user_data_dir": profile_dir,
                "headless": True,
                "accept_downloads": True,
                "args": [
                    "--no-sandbox",
                    "--disable-gpu",
                    "--disable-blink-features=AutomationControlled",
                    "--remote-debugging-port=9223",
                ],
            }
            if os.path.exists(chrome_exe):
                launch_args["executable_path"] = chrome_exe
            try:
                context = p.chromium.launch_persistent_context(**launch_args)
            except Exception as launch_err:
                if "Executable doesn't exist" in str(launch_err) or "playwright install" in str(launch_err):
                    raise RuntimeError("Trình duyệt Playwright chưa được cài đặt trên máy.")
                try:
                    subprocess.run(["taskkill", "/F", "/IM", "chrome.exe", "/T"], capture_output=True, timeout=3)
                    time.sleep(1.0)
                except Exception:
                    pass
                _clean_zombie_chrome(profile_dir)
                context = p.chromium.launch_persistent_context(**launch_args)

        page = context.pages[0] if context.pages else context.new_page()
        debug_img = os.path.join(DIRS["temp"], "google_flow_debug.png")
        slot_cache_path = os.path.join(DIRS["temp"], "flow_active_slot.txt")
        if os.path.exists(debug_img):
            try:
                os.remove(debug_img)
            except Exception:
                pass

        try:
            # Ưu tiên slot tài khoản đã dùng thành công gần nhất (nếu có), sau đó tự động duyệt /u/0/, /u/1/, /u/2/
            preferred_slot = None
            if os.path.exists(slot_cache_path):
                try:
                    preferred_slot = int(open(slot_cache_path, "r", encoding="utf-8").read().strip())
                except Exception:
                    preferred_slot = None
            candidate_slots = [s for s in ([preferred_slot] if preferred_slot is not None else []) + [1, 2, 0] if s is not None]
            # Khử trùng lặp giữ nguyên thứ tự
            candidate_slots = list(dict.fromkeys(candidate_slots))

            active_slot = None
            prompt_box = None
            login_expired_count = 0
            out_of_credit_count = 0
            opened_slot_count = 0
            for slot in candidate_slots:
                open_state = _open_flow_project(page, account_slot=slot)
                if open_state == "login_required":
                    login_expired_count += 1
                    continue
                if open_state != "ok":
                    continue
                opened_slot_count += 1
                _configure_flow_video_settings(page)

                pb = page.locator("div[aria-label*='Bạn muốn tạo những gì' i]:visible, [contenteditable='true']:visible").first
                if not pb.is_visible(timeout=6000):
                    continue

                pb.click(timeout=8000)
                pb.fill((prompt or "").strip()[:3000])
                time.sleep(0.8)

                # Nếu thiếu tín dụng ở mức 15 giây (20 tín dụng), tự động hạ độ dài về mức nhẹ (~8 giây / 8 tín dụng)
                warn_btn = page.locator("button.prompt-warning-button:visible, button[aria-label*='không đủ tín dụng' i]:visible").first
                if warn_btn.count() > 0 and warn_btn.is_visible(timeout=800):
                    try:
                        settings_btn = page.locator("button[aria-label*='Điều kiện kích hoạt cài đặt' i]:visible").first
                        if settings_btn.is_visible(timeout=2000):
                            settings_btn.click(timeout=5000)
                            time.sleep(0.6)
                            r360 = page.locator(".cdk-overlay-container [role='radio']:has-text('360p')").first
                            if r360.count() > 0 and r360.is_visible(timeout=1500):
                                r360.click(timeout=5000)
                                time.sleep(0.3)
                            slider = page.locator(".cdk-overlay-container mat-slider.duration-slider, .cdk-overlay-container input[aria-label='Độ dài']").first
                            if slider.count() > 0:
                                box = slider.bounding_box()
                                if box and box["width"] > 10:
                                    page.mouse.click(box["x"] + box["width"] * 0.42, box["y"] + box["height"] / 2)
                                    time.sleep(0.35)
                            page.keyboard.press("Escape")
                            time.sleep(0.8)
                    except Exception:
                        pass

                warn_after = page.locator("button.prompt-warning-button:visible, button[aria-label*='không đủ tín dụng' i]:visible").first
                if warn_after.count() > 0 and warn_after.is_visible(timeout=800):
                    out_of_credit_count += 1
                    print(f"[Google Flow Video] Tài khoản #{slot} đã hết tín dụng, thử tài khoản tiếp theo...")
                    continue

                active_slot = slot
                prompt_box = pb
                break

            if active_slot is None or prompt_box is None:
                _save_flow_debug_state(page, debug_img)
                if login_expired_count > 0 and opened_slot_count == 0:
                    raise RuntimeError(
                        "⚠️ Phiên đăng nhập Google Flow đã hết hạn! Hãy bấm đúp file `login_google_flow.bat` để đăng nhập lại Google 1 lần nhé."
                    )
                if out_of_credit_count > 0:
                    raise RuntimeError(
                        "⚠️ Tất cả tài khoản Google đang đăng nhập trong `google_flow_profile` đều đã hết tín dụng tạo video AI (cần tối thiểu 8 tín dụng cho 360p hoặc 24 tín dụng cho 720p).\n\n"
                        "👉 Bạn hãy nạp thêm tín dụng / mở `login_google_flow.bat` đăng nhập Gmail mới còn tín dụng, "
                        "hoặc chọn chế độ **'🖼️ Dựng slide ảnh tĩnh đơn giản (FFmpeg)'** (0 tín dụng) ngay bên trên để tạo video luôn từ bộ ảnh vừa lấy!"
                    )
                raise RuntimeError(
                    "⚠️ Không thể mở khung tạo video trên Google Flow (giao diện chưa tải xong hoặc tài khoản chưa khả dụng). "
                    "Hãy thử bấm lại tạo video hoặc chọn chế độ **'🖼️ Dựng slide ảnh tĩnh (FFmpeg)'**."
                )

            try:
                with open(slot_cache_path, "w", encoding="utf-8") as sf:
                    sf.write(str(active_slot))
            except Exception:
                pass

            # Đính kèm ảnh sản phẩm vào khung prompt của tài khoản còn tín dụng trước khi ghi nhận baseline card
            _upload_flow_reference_images(page, valid_images)

            # Chuyển sang tab Video (nếu có) để chỉ theo dõi các card Video mới tạo, tránh nhận nhầm ảnh tải lên
            try:
                vid_filter = page.locator("button:has-text('videocam'):visible, button:has-text('Video'):visible").first
                if vid_filter.count() > 0 and vid_filter.is_visible(timeout=1500):
                    if "videocam" in (vid_filter.inner_text() or "").lower():
                        vid_filter.click(timeout=5000)
                        time.sleep(1.0)
            except Exception:
                pass

            _dismiss_flow_overlays(page)
            initial_tile_srcs = set(page.evaluate("""() => {
                return Array.from(document.querySelectorAll("flow-video-tile img, img[alt*='video đã tạo' i], img[src*='/asb/']:not([src*='=s512-rw'])")).map(im => im.src);
            }"""))
            initial_tile_count = page.locator("flow-video-tile").count()

            # Truy vấn lại prompt_box mới nhất sau khi upload ảnh & chuyển tab để tránh stale element
            prompt_box = page.locator("div[aria-label*='Bạn muốn tạo những gì' i]:visible, [contenteditable='true']:visible").first
            prompt_box.click(timeout=8000)
            prompt_box.fill((prompt or "").strip()[:3000])
            time.sleep(1)

            gen_btn = page.locator("button[aria-label*='Bắt đầu tạo' i]:visible, button:has-text('arrow_forward'):visible").first
            if gen_btn.is_visible(timeout=4000):
                gen_btn.click(timeout=8000)
            else:
                prompt_box.press("Enter")
            print(f"[Google Flow Video] Đã gửi yêu cầu tạo video trên tài khoản #{active_slot}, đang chờ Google Flow render...")

            # Chờ card VIDEO mới xuất hiện và render xong hoàn toàn (tuyệt đối không lấy nhầm video cũ)
            start_t = time.time()
            new_card_src = None
            new_tile_ready = False
            while time.time() - start_t < timeout_seconds:
                time.sleep(4)
                status = page.evaluate("""({initSrcs, initCount}) => {
                    const snackTxt = Array.from(document.querySelectorAll("snack-bar-container, [role='alert'], .mat-mdc-snack-bar-container")).map(el => el.innerText || '').join(' ').trim();
                    if (snackTxt) {
                        const lowSnack = snackTxt.toLowerCase();
                        if (lowSnack.includes('không đủ tín dụng') || lowSnack.includes('not enough credits')) {
                            return {error: snackTxt};
                        }
                        if (lowSnack.includes('không thể tạo') || lowSnack.includes('vi phạm') || lowSnack.includes('unable to generate') || lowSnack.includes('something went wrong') || lowSnack.includes('đã xảy ra lỗi') || lowSnack.includes('failed')) {
                            return {failToast: snackTxt};
                        }
                    }
                    const warnBtn = document.querySelector("button.prompt-warning-button, button[aria-label*='không đủ tín dụng' i]");
                    if (warnBtn && warnBtn.offsetParent !== null) {
                        return {error: warnBtn.getAttribute('aria-label') || 'Không đủ tín dụng Google Flow'};
                    }
                    const tiles = Array.from(document.querySelectorAll("flow-video-tile"));
                    for (let idx = 0; idx < tiles.length; idx++) {
                        const tile = tiles[idx];
                        const tileTxt = (tile.innerText || '').trim();
                        const im = tile.querySelector("img");
                        const src = im ? (im.getAttribute("src") || im.src || "") : "";
                        const isNewBySrc = src && src.startsWith("http") && !initSrcs.includes(src);
                        const isNewTopTile = (idx === 0 && tiles.length > initCount);
                        if (!isNewBySrc && !isNewTopTile) continue;

                        if (tileTxt.includes('%') || tileTxt.includes('Đang tạo') || tileTxt.includes('Generating')) {
                            return {generating: tileTxt};
                        }
                        if (tileTxt.toLowerCase().includes('không thể tạo') || tileTxt.toLowerCase().includes('failed') || tileTxt.toLowerCase().includes('lỗi')) {
                            return {failToast: tileTxt};
                        }
                        if (tileTxt.includes('360p') || tileTxt.includes('720p') || tileTxt.includes('1080p') || (isNewBySrc && tileTxt.includes('play_circle'))) {
                            return {readySrc: src || null, readyTile: true};
                        }
                        return {generating: tileTxt || 'pending_tile'};
                    }
                    return {waiting: true, tileCount: tiles.length};
                }""", {"initSrcs": list(initial_tile_srcs), "initCount": initial_tile_count})

                if status.get("error") and time.time() - start_t < 20:
                    _save_flow_debug_state(page, debug_img)
                    raise RuntimeError(f"⚠️ Google Flow báo lỗi tín dụng: {status['error']}")

                if status.get("failToast"):
                    _save_flow_debug_state(page, debug_img)
                    raise RuntimeError(f"⚠️ Google Flow từ chối tạo video: {status['failToast']}")

                if status.get("readyTile") or status.get("readySrc"):
                    new_card_src = status.get("readySrc")
                    new_tile_ready = True
                    # Đợi thêm 2 giây cho URL CDN video gắn xong sau khi badge 360p/720p hiện lên
                    time.sleep(2.0)
                    print("[Google Flow Video] 🎉 Video mới đã render xong! Đang mở đúng video vừa tạo để tải MP4...")
                    break

            # Chỉ mở đúng card VIDEO MỚI vừa render xong (tuyệt đối không fallback về video cũ)
            opened = False
            if new_tile_ready:
                if new_card_src:
                    target_img = page.locator(f"img[src='{new_card_src}']").first
                    if target_img.count() > 0:
                        target_img.click(force=True)
                        opened = True
                if not opened and page.locator("flow-video-tile").count() > initial_tile_count:
                    page.locator("flow-video-tile").first.click(force=True)
                    opened = True

            if opened and _download_flow_video_file(page, context, output_path):
                downloaded_path = output_path
            else:
                _save_flow_debug_state(page, debug_img)
                print(f"[Google Flow Video] ⚠️ Video mới chưa sẵn sàng hoặc không tải được sau {timeout_seconds}s.")

        except Exception as flow_err:
            _save_flow_debug_state(page, debug_img, flow_err)
            if isinstance(flow_err, RuntimeError):
                raise
            raise RuntimeError(f"⚠️ Lỗi tự động hóa Google Flow: {flow_err}") from flow_err

        finally:
            if not is_cdp:
                try:
                    context.close()
                except Exception:
                    pass

    return downloaded_path

