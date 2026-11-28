import os
import sys
import time
import re
import requests
from datetime import datetime

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except (ImportError, ModuleNotFoundError):
    sync_playwright = None
    PLAYWRIGHT_AVAILABLE = False

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DIRS

def is_hedra_logged_in() -> bool:
    """Kiểm tra xem thư mục profile của Hedra đã tồn tại và có dữ liệu đăng nhập hay chưa"""
    if not PLAYWRIGHT_AVAILABLE:
        return False
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    profile_dir = os.path.join(base_dir, "hedra_profile")
    if os.path.exists(profile_dir) and len(os.listdir(profile_dir)) > 3:
        return True
    return False

def _clean_zombie_chrome(profile_dir: str):
    """Dọn dẹp các lock file của Chrome bị treo để tránh xung đột Singleton"""
    lock_files = ["lockfile", "SingletonLock", "SingletonCookie", "SingletonSocket"]
    for lf in lock_files:
        fpath = os.path.join(profile_dir, lf)
        if os.path.exists(fpath):
            try:
                os.remove(fpath)
            except Exception:
                pass

def reset_hedra_profile():
    """Xóa profile cũ để người dùng đăng nhập tài khoản Google mới lấy credits"""
    import shutil
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    profile_dir = os.path.join(base_dir, "hedra_profile")
    if os.path.exists(profile_dir):
        try:
            shutil.rmtree(profile_dir, ignore_errors=True)
            return True
        except Exception:
            return False
    return True

def generate_video_from_hedra_web(
    image_path: str,
    audio_path: str,
    output_path: str = None,
    timeout_seconds: int = 300,
    progress_callback = None
) -> str:
    """
    Tự động hóa 100% quy trình tạo video KOC khớp khẩu hình trên web Hedra.com:
    1. Mở Hedra Studio tại https://www.hedra.com/app/video với profile hedra_profile.
    2. Đóng các popup chào mừng / chọn model mặc định.
    3. Chọn tab 'Avatar' (Hedra Avatar).
    4. Chuyển tỉ lệ khung hình sang 9:16 (Dọc TikTok/Reels).
    5. Tải file âm thanh (voice.mp3) qua nút 'Add speech' -> 'Upload'.
    6. Tải ảnh KOC qua nút 'Start frame' -> 'Upload'.
    7. Tự động đồng ý 'Biometrics Data Consent' nếu xuất hiện.
    8. Bấm nút 'Generate' (Generate ✪ 25).
    9. Kiểm tra xem tài khoản có còn credits hay không (báo lỗi nâng cấp nếu hết credits).
    10. Chờ render hoàn tất và tải file MP4 về.
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    profile_dir = os.path.join(base_dir, "hedra_profile")
    chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

    if not output_path:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(DIRS["temp"], f"hedra_web_{timestamp}.mp4")

    if not os.path.exists(image_path):
        raise FileNotFoundError(f"Không tìm thấy file ảnh KOC: {image_path}")
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Không tìm thấy file âm thanh: {audio_path}")

    abs_image = os.path.abspath(image_path)
    abs_audio = os.path.abspath(audio_path)

    print(f"\n[Hedra Web Bot] Bắt đầu tự động tạo video khớp khẩu hình trên Hedra Web:")
    print(f"  + Ảnh KOC: {abs_image}")
    print(f"  + Giọng đọc: {abs_audio}")

    if not is_hedra_logged_in():
        raise RuntimeError(
            "⚠️ Bạn chưa đăng nhập tài khoản Hedra.com!\n"
            "👉 Vui lòng mở thư mục dự án và bấm đúp vào file 'login_hedra.bat' để đăng nhập tài khoản Google trên Hedra 1 lần duy nhất nhé."
        )

    _clean_zombie_chrome(profile_dir)

    with sync_playwright() as p:
        browser = None
        context = None
        is_cdp = False

        # 1. Thử kết nối qua cổng CDP 9223 nếu Chrome đang mở sẵn
        try:
            browser = p.chromium.connect_over_cdp("http://localhost:9223")
            context = browser.contexts[0] if browser.contexts else browser.new_context()
            is_cdp = True
            print("[Hedra Web Bot] Đã kết nối tự động vào Chrome đang mở qua cổng 9223.")
        except Exception:
            pass

        # 2. Nếu chưa mở, khởi động Chrome với hedra_profile
        if not context:
            launch_args = {
                "user_data_dir": profile_dir,
                "headless": True,
                "args": [
                    "--no-sandbox",
                    "--disable-blink-features=AutomationControlled"
                ]
            }
            if os.path.exists(chrome_exe):
                launch_args["executable_path"] = chrome_exe

            try:
                context = p.chromium.launch_persistent_context(**launch_args)
                print("[Hedra Web Bot] Đã khởi động Chrome với hedra_profile.")
            except Exception as e:
                raise RuntimeError(
                    f"Không thể khởi động Chrome: {e}.\n"
                    "👉 Vui lòng đóng tất cả cửa sổ Chrome mở bằng 'login_hedra.bat' trước khi bấm Tạo Video nhé."
                )

        try:
            page = context.pages[0] if context.pages else context.new_page()

            if progress_callback:
                progress_callback("Đang mở Hedra Studio...", 0.1)

            # Điều hướng chính xác tới https://www.hedra.com/app/video
            page.goto("https://www.hedra.com/app/video", wait_until="domcontentloaded", timeout=45000)
            time.sleep(3)

            # Kiểm tra trạng thái đăng nhập
            if "login" in page.url.lower():
                raise RuntimeError(
                    "⚠️ Phiên đăng nhập Hedra đã hết hạn!\n"
                    "👉 Hãy bấm vào file 'login_hedra.bat' để đăng nhập lại tài khoản Google trên Hedra nhé."
                )

            # Bước 1: Đóng modal chọn model mặc định (nếu có)
            for b in page.locator("button").all():
                t = (b.inner_text() or "").strip().lower()
                if any(w in t for w in ["save default", "got it", "continue", "close"]):
                    try:
                        if b.is_visible():
                            b.click()
                            time.sleep(0.5)
                    except Exception:
                        pass

            # Bước 2: Chọn tab Avatar (Hedra Avatar)
            for b in page.locator("button").all():
                if (b.inner_text() or "").strip() == "Avatar":
                    try:
                        b.click()
                        time.sleep(1)
                    except Exception:
                        pass
                    break

            # Bước 3: Chuyển tỉ lệ khung hình sang 9:16 (dọc cho TikTok/Reels)
            try:
                for b in page.locator("button").all():
                    txt = (b.inner_text() or "").strip()
                    if "16:9" in txt:
                        b.click()
                        time.sleep(0.5)
                        opt_916 = page.locator("text='9:16'").first
                        if opt_916.is_visible():
                            opt_916.click()
                            time.sleep(0.5)
                        break
            except Exception as e:
                print(f"[Hedra Web Bot] Chuyển tỉ lệ 9:16: {e}")

            if progress_callback:
                progress_callback("Đang nạp file giọng đọc voice.mp3 lên Hedra...", 0.2)

            # Bước 4: Tải file âm thanh (voice.mp3)
            as_btn = page.locator("text=Add speech").first
            if as_btn.is_visible():
                as_btn.click()
                time.sleep(0.5)
                up_btn_a = page.locator("text=Upload").first
                with page.expect_file_chooser(timeout=10000) as fc_info_a:
                    up_btn_a.click()
                fc_info_a.value.set_files(abs_audio)
                print("[Hedra Web Bot] Đã tải file âm thanh voice.mp3 lên.")
                time.sleep(2)
            else:
                for finput in page.locator('input[type="file"]').all():
                    try:
                        finput.set_input_files(abs_audio)
                        print("[Hedra Web Bot] Đã tải âm thanh qua input file.")
                        break
                    except Exception:
                        pass

            if progress_callback:
                progress_callback("Đang nạp ảnh chân dung KOC lên Hedra...", 0.3)

            # Bước 5: Tải ảnh KOC (Start frame)
            sf = page.locator("text=Start frame").first
            if sf.is_visible():
                sf.click()
                time.sleep(0.5)
                up_btn_i = page.locator("text=Upload").first
                with page.expect_file_chooser(timeout=10000) as fc_info_i:
                    up_btn_i.click()
                fc_info_i.value.set_files(abs_image)
                print("[Hedra Web Bot] Đã tải ảnh nhân vật KOC lên.")
                time.sleep(2)

            # Bước 6: Xử lý modal Biometrics Data Consent (nếu xuất hiện)
            time.sleep(1)
            consent = page.locator("button:has-text('I consent')").first
            if consent.is_visible():
                consent.click()
                print("[Hedra Web Bot] Đã chấp thuận Biometrics Data Consent.")
                time.sleep(1)

            if progress_callback:
                progress_callback("Đang kích hoạt tạo video khẩu hình...", 0.4)

            # Bước 7: Bấm nút Generate
            gen_btn = page.locator("button:has-text('Generate')").last
            if not gen_btn.is_visible() or not gen_btn.is_enabled():
                time.sleep(2)
                gen_btn = page.locator("button:has-text('Generate')").last

            if gen_btn.is_visible() and gen_btn.is_enabled():
                gen_btn.click()
                print("[Hedra Web Bot] Đã click nút Generate.")
                time.sleep(3)
            else:
                page.screenshot(path=os.path.join(DIRS["temp"], "hedra_gen_not_found.png"))
                raise RuntimeError("Không tìm thấy nút 'Generate' khả dụng trên giao diện Hedra. Vui lòng kiểm tra lại ảnh KOC và file âm thanh.")

            # Bước 8: Kiểm tra popup hết credits / upgrade
            time.sleep(1)
            upgrade_modal = page.locator("text=/upgrade to continue creating|Thanks for trying Hedra/i").first
            if upgrade_modal.is_visible():
                page.screenshot(path=os.path.join(DIRS["temp"], "hedra_zero_credits.png"))
                raise RuntimeError(
                    "⚠️ Tài khoản Hedra Web của bạn đã HẾT CREDITS MIỄN PHÍ (0 credits)!\n\n"
                    "👉 Để tiếp tục tạo video nhép miệng KOC, bạn có 2 cách rất dễ:\n"
                    "1. NẠP VÍ API ($2 - $5 khoảng 50k - 100k VNĐ tạo được 20 - 50 video): Vào https://www.hedra.com/develop/billing?add_funds=true nạp là API key của bạn sẽ tự động chạy mượt mà ngay trên app!\n"
                    "2. DÙNG TÀI KHOẢN GOOGLE MỚI: Mở file login_hedra.bat, đăng xuất tài khoản cũ và đăng nhập bằng 1 Gmail mới để nhận credits miễn phí!"
                )

            # Bước 9: Chờ Hedra hoàn tất video và tải về
            start_wait = time.time()
            video_saved = False

            while time.time() - start_wait < timeout_seconds:
                elapsed = int(time.time() - start_wait)
                frac = min(0.45 + (elapsed / timeout_seconds) * 0.45, 0.90)
                if progress_callback:
                    progress_callback(f"Hedra đang tạo video khẩu hình ({elapsed}s)...", frac)

                time.sleep(4)

                # Kiểm tra nút Download video
                dl_btn = page.locator('button:has-text("Download"), a:has-text("Download"), [aria-label*="Download"]').first
                if dl_btn.is_visible():
                    try:
                        with page.expect_download(timeout=10000) as download_info:
                            dl_btn.click()
                        download = download_info.value
                        download.save_as(output_path)
                        print(f"[Hedra Web Bot] Đã tải video thành công: {output_path}")
                        video_saved = True
                        break
                    except Exception:
                        pass

                # Kiểm tra thẻ video nếu có link src
                videos = page.locator("video").all()
                for v in videos:
                    src = v.get_attribute("src") or ""
                    if src and src.startswith("http") and not src.startswith("blob:"):
                        try:
                            with requests.get(src, stream=True, timeout=60) as r:
                                r.raise_for_status()
                                with open(output_path, "wb") as f_out:
                                    for chunk in r.iter_content(chunk_size=8192):
                                        f_out.write(chunk)
                            video_saved = True
                            print(f"[Hedra Web Bot] Đã tải video từ URL: {output_path}")
                            break
                        except Exception:
                            pass
                if video_saved:
                    break

            if not video_saved or not os.path.exists(output_path):
                page.screenshot(path=os.path.join(DIRS["temp"], "hedra_render_timeout.png"))
                raise TimeoutError(f"Hết thời gian chờ Hedra hoàn thành video ({timeout_seconds}s).")

            return output_path

        finally:
            if not is_cdp and context:
                try:
                    context.close()
                except Exception:
                    pass
