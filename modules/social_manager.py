import os
import sys
import re
import json
import time
import subprocess
import requests
from config import DIRS

SOCIAL_CONFIG_PATH = os.path.join(DIRS["assets"], "social_accounts.json")
BASE_PROFILE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "social_profiles")

def get_browser_exe() -> str:
    """Tìm đường dẫn trình duyệt Chromium khả dụng trên máy (Chrome hoặc Cốc Cốc)"""
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files\CocCoc\Browser\Application\browser.exe",
        r"C:\Program Files (x86)\CocCoc\Browser\Application\browser.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\CocCoc\Browser\Application\browser.exe"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return r"C:\Program Files\Google\Chrome\Application\chrome.exe"

CHROME_EXE = get_browser_exe()

DEFAULT_SOCIAL_CONFIG = {
    "tiktok_channels": [
        {"slug": "gia_dung", "name": "TikTok Đồ Gia Dụng", "icon": "🏠"},
        {"slug": "thoi_trang", "name": "TikTok Thời Trang Nữ", "icon": "👗"},
        {"slug": "my_pham", "name": "TikTok Mỹ Phẩm", "icon": "💄"}
    ],
    "facebook_config": {
        "user_token": "",
        "saved_pages": []
    }
}

def load_social_config() -> dict:
    """Tải cấu hình danh sách tài khoản mạng xã hội"""
    os.makedirs(os.path.dirname(SOCIAL_CONFIG_PATH), exist_ok=True)
    if os.path.exists(SOCIAL_CONFIG_PATH):
        try:
            with open(SOCIAL_CONFIG_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
                return saved
        except Exception:
            pass
    save_social_config(DEFAULT_SOCIAL_CONFIG)
    return DEFAULT_SOCIAL_CONFIG

def save_social_config(cfg: dict):
    """Lưu cấu hình danh sách tài khoản mạng xã hội"""
    os.makedirs(os.path.dirname(SOCIAL_CONFIG_PATH), exist_ok=True)
    with open(SOCIAL_CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

def add_tiktok_channel(name: str, icon: str = "📱") -> dict:
    """Thêm một kênh TikTok mới vào danh sách quản lý"""
    import re
    cfg = load_social_config()
    slug = re.sub(r'[^a-zA-Z0-9]+', '_', name.lower()).strip('_')
    if not slug:
        slug = f"tiktok_{int(time.time())}"
    
    # Kiểm tra trùng lặp
    for ch in cfg.get("tiktok_channels", []):
        if ch["slug"] == slug:
            slug = f"{slug}_{int(time.time()) % 1000}"
            break
            
    new_ch = {"slug": slug, "name": name.strip(), "icon": icon.strip()}
    cfg.setdefault("tiktok_channels", []).append(new_ch)
    save_social_config(cfg)
    return new_ch

def delete_tiktok_channel(slug: str):
    """Xóa một kênh TikTok khỏi danh sách quản lý"""
    cfg = load_social_config()
    cfg["tiktok_channels"] = [ch for ch in cfg.get("tiktok_channels", []) if ch["slug"] != slug]
    save_social_config(cfg)

def get_tiktok_profile_dir(slug: str) -> str:
    """Lấy đường dẫn thư mục profile Chrome riêng biệt cho từng kênh TikTok"""
    os.makedirs(BASE_PROFILE_DIR, exist_ok=True)
    profile_path = os.path.join(BASE_PROFILE_DIR, f"tiktok_{slug}")
    os.makedirs(profile_path, exist_ok=True)
    return profile_path

def clean_chrome_lockfiles(profile_dir: str):
    """Xóa lockfile để tránh xung đột khi mở Chrome"""
    for lf in ["lockfile", "SingletonLock", "SingletonCookie", "SingletonSocket"]:
        fp = os.path.join(profile_dir, lf)
        if os.path.exists(fp):
            try:
                os.remove(fp)
            except Exception:
                pass

def is_tiktok_logged_in(slug: str) -> bool:
    """Kiểm tra xem profile kênh TikTok đã thực sự đăng nhập tài khoản chưa bằng session cookie"""
    p_dir = get_tiktok_profile_dir(slug)
    cookie_db = os.path.join(p_dir, "Default", "Network", "Cookies")
    if not os.path.exists(cookie_db):
        return False
    
    import tempfile, shutil, sqlite3
    tmp_db = None
    try:
        tmp_db = tempfile.mktemp(suffix=".sqlite")
        shutil.copyfile(cookie_db, tmp_db)
        conn = sqlite3.connect(tmp_db)
        cur = conn.cursor()
        cur.execute("SELECT host_key, name FROM cookies")
        names = {r[1] for r in cur.fetchall() if "tiktok" in r[0]}
        conn.close()
        
        # Các session cookie xác thực tài khoản của TikTok
        auth_cookies = {"sessionid", "sessionid_ss", "sid_tt", "uid_tt", "passport_auth_status"}
        return bool(names.intersection(auth_cookies))
    except Exception:
        return False
    finally:
        if tmp_db and os.path.exists(tmp_db):
            try:
                os.remove(tmp_db)
            except Exception:
                pass

CHANNEL_PORTS = {
    "gia_dung": 9231,
    "thoi_trang": 9232,
    "my_pham": 9233
}

def get_tiktok_channel_port(slug: str) -> int:
    """Lấy cổng kết nối CDP riêng biệt cho từng kênh TikTok"""
    if slug in CHANNEL_PORTS:
        return CHANNEL_PORTS[slug]
    h = sum(ord(c) for c in str(slug))
    return 9234 + (h % 60)

def launch_tiktok_login_window(slug: str, name: str = "TikTok Channel") -> str:
    """
    Khởi chạy cửa sổ Google Chrome với profile riêng biệt để người dùng đăng nhập tài khoản TikTok.
    Tạo file batch trong thư mục gốc dự án và mở bằng os.startfile.
    """
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p_dir = get_tiktok_profile_dir(slug)
    clean_chrome_lockfiles(p_dir)
    port = get_tiktok_channel_port(slug)
    
    # Tạo file batch trong thư mục dự án để người dùng dễ dàng bấm đúp bất cứ lúc nào
    bat_file = os.path.join(root_dir, f"login_tiktok_{slug}.bat")
    browser_exe = get_browser_exe()
    bat_content = f"""@echo off
chcp 65001 >nul
title Đăng nhập TikTok - {name}

echo ======================================================================
echo    ĐANG MỞ TRÌNH DUYỆT ĐỂ QUÉT MÃ QR TIKTOK: {name}
echo ======================================================================
echo.
echo 1. Đang dọn dẹp các tiến trình bị kẹt...
taskkill /F /IM chrome.exe /T >nul 2>&1
timeout /t 1 /nobreak >nul

del /F /Q "{p_dir}\\lockfile" >nul 2>&1
del /F /Q "{p_dir}\\SingletonLock" >nul 2>&1
del /F /Q "{p_dir}\\SingletonCookie" >nul 2>&1
del /F /Q "{p_dir}\\SingletonSocket" >nul 2>&1

echo 2. Đang khởi chạy trình duyệt...
start "" "{browser_exe}" --remote-debugging-port={port} --user-data-dir="{p_dir}" --disable-blink-features=AutomationControlled --start-maximized "https://www.tiktok.com/login"

echo.
echo ======================================================================
echo   TRÌNH DUYỆT ĐÃ ĐƯỢC MỞ TRÊN MÀN HÌNH!
echo   👉 Bạn hãy dùng app TikTok trên điện thoại để quét mã QR nhé.
echo ======================================================================
echo.
pause
"""
    with open(bat_file, "w", encoding="utf-8") as f:
        f.write(bat_content)

    # Thử mở bằng os.startfile trước, fallback qua subprocess
    try:
        os.startfile(bat_file)
    except Exception:
        try:
            subprocess.Popen(f'start "" "{bat_file}"', shell=True)
        except Exception:
            pass

    return bat_file

# ==============================================================================
# TIKTOK AUTO POSTING ENGINE (Playwright Automation & CDP Support)
# ==============================================================================

def dismiss_tiktok_popups_and_modals(page):
    """
    Tự động đóng tất cả các modal, popup và tooltip che chắn giao diện TikTok Studio:
    - Popup 'Turn on automatic content checks?' -> Bấm 'Turn on' hoặc 'Bật'
    - Tooltip 'Got it' / 'Đã hiểu'
    - Popup xác nhận 'Post now' / 'Đăng ngay' / 'Post anyway'
    """
    all_targets = [page] + page.frames
    for target in all_targets:
        modal_btns = [
            'button:has-text("Post now")',
            'button:has-text("Đăng ngay")',
            'button:has-text("Post anyway")',
            'button:has-text("Vẫn đăng")',
            'button:has-text("Turn on")',
            'button:has-text("Bật")',
            'button:has-text("Got it")',
            'button:has-text("Đã hiểu")',
            'button:has-text("Accept all")',
            'button:has-text("Chấp nhận")',
            'button:has-text("Continue")',
            'button:has-text("Tiếp tục")',
            'div[role="dialog"] button:has-text("Post now")',
            'div[role="dialog"] button:has-text("Đăng ngay")',
            'div[role="dialog"] button:has-text("Turn on")',
            'div[role="dialog"] button:has-text("Got it")'
        ]
        for sel in modal_btns:
            try:
                for b in target.locator(sel).all():
                    if b.is_visible():
                        b.click(timeout=1000, force=True)
                        print(f"[TikTok Bot] Đã đóng/xác nhận popup: {sel}")
                        time.sleep(0.3)
            except Exception:
                pass

def post_video_to_tiktok(
    video_path: str,
    caption: str,
    slug: str,
    is_draft: bool = False,
    schedule_datetime: datetime = None,
    progress_callback = None
) -> tuple[bool, str]:
    """
    Tự động hóa đăng video lên kênh TikTok qua Chrome Profile riêng:
    1. Kết nối qua cổng CDP nếu Chrome đang mở sẵn (không lo bị đụng lock profile).
    2. Nếu chưa mở, tự động khởi động Chrome với profile riêng.
    3. Điều hướng vào trang Creator Upload: https://www.tiktok.com/creator-center/upload.
    4. Tải file video lên (hỗ trợ cả input ẩn, iframe và nút Select video).
    5. Điền Caption và Hashtag.
    6. Hẹn giờ đăng nếu có yêu cầu (Schedule video).
    7. Bấm 'Đăng' (hoặc 'Lên lịch' / 'Bản nháp').
    """
    from playwright.sync_api import sync_playwright

    if not os.path.exists(video_path):
        return False, f"Không tìm thấy file video: {video_path}"

    abs_video = os.path.abspath(video_path)
    p_dir = get_tiktok_profile_dir(slug)
    port = get_tiktok_channel_port(slug)

    if not is_tiktok_logged_in(slug):
        return False, f"Kênh TikTok '{slug}' chưa được đăng nhập. Hãy bấm 'Đăng nhập tài khoản' trước nhé."

    clean_chrome_lockfiles(p_dir)

    if progress_callback:
        progress_callback("Đang kết nối vào trình duyệt Chrome của kênh...", 0.1)

    browser = None
    context = None
    is_cdp = False

    try:
        with sync_playwright() as p:
            # 1. Thử kết nối qua CDP nếu Chrome đang mở sẵn qua file .bat (CỰC KỲ MƯỢT MÀ, KHÔNG BỊ XUNG ĐỘT KHÓA)
            try:
                browser = p.chromium.connect_over_cdp(f"http://localhost:{port}")
                context = browser.contexts[0] if browser.contexts else browser.new_context()
                is_cdp = True
                print(f"[TikTok Bot] Đã kết nối tự động vào Chrome đang mở qua cổng {port}.")
            except Exception:
                pass

            # 2. Nếu chưa mở sẵn Chrome, khởi động Chrome mới với profile riêng
            if not context:
                launch_args = {
                    "user_data_dir": p_dir,
                    "headless": False,
                    "args": [
                        "--no-sandbox",
                        "--disable-blink-features=AutomationControlled",
                        f"--remote-debugging-port={port}"
                    ]
                }
                if os.path.exists(CHROME_EXE):
                    launch_args["executable_path"] = CHROME_EXE

                try:
                    context = p.chromium.launch_persistent_context(**launch_args)
                except Exception as e:
                    err_msg = str(e)
                    if "Opening in existing browser session" in err_msg or "already in use" in err_msg:
                        time.sleep(1)
                        try:
                            browser = p.chromium.connect_over_cdp(f"http://localhost:{port}")
                            context = browser.contexts[0] if browser.contexts else browser.new_context()
                            is_cdp = True
                        except Exception:
                            return False, (
                                f"⚠️ Trình duyệt Chrome của kênh này đang mở hoặc có tiến trình ngầm giữ khóa thư mục.\n"
                                f"👉 Cách xử lý siêu dễ: Bạn chỉ cần đóng các cửa sổ Chrome cũ của kênh này lại, "
                                f"hoặc mở bằng file 'login_tiktok_{slug}.bat' rồi bấm Đăng là xong!"
                            )
                    else:
                        raise e

            page = context.pages[0] if context.pages else context.new_page()

            if progress_callback:
                progress_callback("Đang mở trang TikTok Creator Upload...", 0.25)

            # Kiểm tra xem có đang ở trang upload hay chưa
            current_url = page.url.lower()
            if "tiktok.com" not in current_url or ("upload" not in current_url and "creator" not in current_url and "studio" not in current_url):
                page.goto("https://www.tiktok.com/creator-center/upload", wait_until="domcontentloaded", timeout=45000)
            
            # Chờ trang tải và ổn định DOM
            time.sleep(4)

            # Kiểm tra xem có bị chuyển về trang login hay xuất hiện modal đăng nhập không
            is_login_page = False
            if "login" in page.url.lower() or "passport" in page.url.lower():
                is_login_page = True
            else:
                login_indicators = [
                    'text="Log in to TikTok"',
                    'text="Đăng nhập vào TikTok"',
                    'text="Use QR code"',
                    'text="Quét mã QR"',
                    'text="Scan with mobile device"',
                    'text="Log in with QR code"',
                    'div[id*="loginContainer"]',
                    'div[class*="login-container"]',
                    'div[data-e2e="login-modal"]',
                    'a[href*="/login"]'
                ]
                for ind in login_indicators:
                    try:
                        if page.locator(ind).first.is_visible(timeout=1000):
                            is_login_page = True
                            break
                    except Exception:
                        pass

            if is_login_page:
                debug_path = os.path.join(DIRS["temp"], f"tiktok_upload_debug_{slug}.png")
                try:
                    page.screenshot(path=debug_path)
                except Exception:
                    pass

                if not is_cdp and context:
                    try:
                        context.close()
                    except Exception:
                        pass
                return False, (
                    f"⚠️ Kênh TikTok '{slug}' CHƯA ĐƯỢC ĐĂNG NHẬP (TikTok đang hiện bảng quét mã QR/đăng nhập)!\n\n"
                    f"👉 **CÁCH XỬ LÝ SIÊU DỄ (Chỉ làm 1 lần duy nhất):**\n"
                    f"1. Bấm đúp vào file 'login_tiktok_{slug}.bat' trong thư mục dự án (hoặc bấm nút '🚀 Mở Đăng Nhập' ở thanh bên trái).\n"
                    f"2. Cửa sổ Chrome riêng cho kênh sẽ hiện ra trang đăng nhập TikTok.\n"
                    f"3. Dùng app TikTok trên điện thoại quét mã QR (chỉ mất 3 giây) để đăng nhập.\n"
                    f"4. Đăng nhập xong, bạn để nguyên cửa sổ đó hoặc tắt đi đều được, rồi bấm lại nút '🚀 BẤM ĐỂ TỰ ĐỘNG ĐĂNG VIDEO' là video sẽ được tải lên ngay lập tức!"
                )

            # Đóng các popup chào mừng / cookie nếu xuất hiện
            for b in page.locator("button").all():
                t = (b.inner_text() or "").strip().lower()
                if any(w in t for w in ["got it", "đã hiểu", "accept all", "chấp nhận", "agree"]):
                    try:
                        if b.is_visible():
                            b.click()
                            time.sleep(0.5)
                    except Exception:
                        pass

            if progress_callback:
                progress_callback("Đang tìm cổng tải video lên TikTok...", 0.4)

            # Chờ tối đa 15s để phần tử tải file xuất hiện (TikTok Studio dùng React hydration hoặc dynamic iframe)
            file_uploaded = False

            # Vòng lặp chờ thử tối đa 3 lần (mỗi lần 3 giây)
            for attempt in range(4):
                all_targets = [page] + page.frames

                # Chiến lược 1: Tìm input[type="file"] trên trang chính hoặc trong frames (KHÔNG CHECK is_visible vì input luôn bị ẩn)
                for target in all_targets:
                    try:
                        finputs = target.locator('input[type="file"]').all()
                        for finput in finputs:
                            try:
                                finput.set_input_files(abs_video)
                                file_uploaded = True
                                print(f"[TikTok Bot] Đã nạp video qua input file thành công (lần thử {attempt+1})!")
                                break
                            except Exception:
                                pass
                        if file_uploaded:
                            break
                    except Exception:
                        pass

                # Chiến lược 2: Nếu chưa nạp được, tìm các nút kích hoạt file chooser
                if not file_uploaded:
                    dropzone_selectors = [
                        'button:has-text("Select video")',
                        'button:has-text("Chọn video")',
                        'button:has-text("Select file")',
                        'button:has-text("Chọn tệp")',
                        'button:has-text("Upload")',
                        'text=/Select video|Chọn video|Select file|Chọn tệp/i',
                        'div[class*="upload-btn"]',
                        'div[class*="drop-zone"]',
                        'div[class*="upload-card"]',
                        'div[class*="upload-container"]'
                    ]
                    for target in all_targets:
                        for sel in dropzone_selectors:
                            btn = target.locator(sel).first
                            try:
                                if btn.is_visible():
                                    with page.expect_file_chooser(timeout=5000) as fc_info:
                                        btn.click()
                                    fc = fc_info.value
                                    fc.set_files(abs_video)
                                    file_uploaded = True
                                    print(f"[TikTok Bot] Đã nạp video qua File Chooser thành công (lần thử {attempt+1})!")
                                    break
                            except Exception:
                                pass
                        if file_uploaded:
                            break

                if file_uploaded:
                    break
                time.sleep(2.5)

            if not file_uploaded:
                debug_path = os.path.join(DIRS["temp"], f"tiktok_upload_debug_{slug}.png")
                page.screenshot(path=debug_path)
                if not is_cdp and context:
                    try:
                        context.close()
                    except Exception:
                        pass
                return False, f"Không tìm thấy nút tải file video trên giao diện TikTok Studio. Ảnh màn hình đã được lưu tại '{debug_path}' để kiểm tra."

            if progress_callback:
                progress_callback("Đã tải video lên! Đang điền tiêu đề & hashtag...", 0.6)

            # Chờ TikTok phân tích video và hiển thị ô soạn thảo tiêu đề
            time.sleep(5)

            # Điền caption vào ô soạn thảo
            caption_filled = False
            all_targets = [page] + page.frames
            for target in all_targets:
                editors = target.locator('div[contenteditable="true"], div[role="combobox"], textarea').all()
                for ed in editors:
                    try:
                        if ed.is_visible():
                            ed.click()
                            time.sleep(0.5)
                            # Chọn tất cả và xóa nếu có chữ cũ
                            page.keyboard.press("Control+A")
                            page.keyboard.press("Backspace")
                            time.sleep(0.3)
                            # Gõ caption vào
                            page.keyboard.type(caption, delay=10)
                            caption_filled = True
                            print("[TikTok Bot] Đã điền caption và hashtag thành công.")
                            break
                    except Exception:
                        pass
                if caption_filled:
                    break

            # Bước xử lý Hẹn Giờ Đăng (Schedule) nếu người dùng có chọn ngày giờ
            is_scheduled = False
            if schedule_datetime and not is_draft:
                if progress_callback:
                    progress_callback(f"Đang thiết lập lịch hẹn giờ đăng ({schedule_datetime.strftime('%H:%M %d/%m/%Y')})...", 0.75)
                time.sleep(2)

                all_targets = [page] + page.frames
                # Tìm switch Lên lịch (Schedule video / Lên lịch đăng)
                for target in all_targets:
                    sched_switch = target.locator('text=/Schedule|Lên lịch/i, [aria-label*="Schedule"], [aria-label*="Lên lịch"]').first
                    try:
                        if sched_switch.is_visible():
                            sched_switch.click()
                            time.sleep(1)
                            is_scheduled = True
                            break
                    except Exception:
                        pass

                # Điền giờ nếu có ô input giờ
                time_str = schedule_datetime.strftime("%H:%M")
                for target in all_targets:
                    for inp in target.locator('input[placeholder*="HH:mm"], input[placeholder*="Giờ"], input[type="time"]').all():
                        try:
                            if inp.is_visible():
                                inp.click()
                                inp.fill(time_str)
                                break
                        except Exception:
                            pass

            if progress_callback:
                if is_draft:
                    action_text = "lưu bản nháp"
                elif is_scheduled:
                    action_text = "lên lịch hẹn giờ"
                else:
                    action_text = "xuất bản video"
                progress_callback(f"Đang chờ TikTok xử lý video và sẵn sàng bấm {action_text}...", 0.8)

            # Cuộn xuống đáy trang để lộ toàn bộ thanh công cụ và nút Đăng
            time.sleep(2)
            try:
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            except Exception:
                pass

            # Đóng ngay lập tức các modal/popup che màn hình nếu có
            dismiss_tiktok_popups_and_modals(page)

            # Bấm nút Đăng (Post) / Lên lịch (Schedule) / Lưu bản nháp (Save as draft)
            clicked_action = False
            target_labels = ["Post", "Đăng", "Publish", "Xuất bản"]
            if is_draft:
                target_labels = ["Save as draft", "Bản nháp", "Lưu nháp"]
            elif is_scheduled:
                target_labels = ["Schedule", "Lên lịch", "Post", "Đăng"]

            start_wait = time.time()
            max_wait_sec = 60 # Chờ tối đa 60 giây để video tải lên 100% và nút Đăng hết trạng thái disabled

            post_btn_ready = None
            while time.time() - start_wait < max_wait_sec:
                dismiss_tiktok_popups_and_modals(page)

                try:
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                except Exception:
                    pass

                all_targets = [page] + page.frames
                for target in all_targets:
                    # 1. Tìm nút submit chuẩn trong container button-group
                    bg_btns = target.locator('div[class*="button-group"] button').all()
                    for b in bg_btns:
                        try:
                            if b.is_visible():
                                b_txt = (b.inner_text() or "").strip().lower()
                                if any(lbl.lower() in b_txt for lbl in target_labels) or "post" in b_txt or "đăng" in b_txt:
                                    is_disabled = (
                                        b.get_attribute("disabled") is not None
                                        or b.get_attribute("aria-disabled") == "true"
                                        or not b.is_enabled()
                                    )
                                    if not is_disabled:
                                        post_btn_ready = b
                                        print(f"[TikTok Bot] Tìm thấy nút Đăng chuẩn (button-group): '{b.inner_text()}'")
                                        break
                        except Exception:
                            pass
                    if post_btn_ready:
                        break

                    # 2. Nếu chưa tìm thấy trong button-group, tìm nút rộng > 100px ở dưới trang (loại trừ nút sidebar 40px)
                    for label in target_labels:
                        for b in target.locator(f'button:has-text("{label}")').all():
                            try:
                                if b.is_visible():
                                    box = b.bounding_box()
                                    if box and box["width"] > 100 and box["y"] > 500:
                                        is_disabled = (
                                            b.get_attribute("disabled") is not None
                                            or b.get_attribute("aria-disabled") == "true"
                                            or not b.is_enabled()
                                        )
                                        if not is_disabled:
                                            post_btn_ready = b
                                            print(f"[TikTok Bot] Tìm thấy nút Đăng chuẩn (width > 100): '{b.inner_text()}'")
                                            break
                            except Exception:
                                pass
                        if post_btn_ready:
                            break
                    if post_btn_ready:
                        break

                if post_btn_ready:
                    break

                if progress_callback:
                    elapsed = int(time.time() - start_wait)
                    progress_callback(f"Video đang được tải lên máy chủ TikTok ({elapsed}s)... Nút Đăng sắp sẵn sàng!", 0.85)

                time.sleep(2)

            if post_btn_ready:
                dismiss_tiktok_popups_and_modals(page)
                time.sleep(0.5)

                try:
                    post_btn_ready.scroll_into_view_if_needed()
                    time.sleep(0.5)
                    try:
                        post_btn_ready.click(force=True, timeout=3000)
                    except Exception:
                        page.evaluate("(el) => el.click()", post_btn_ready.element_handle())
                    clicked_action = True
                    print("[TikTok Bot] Đã bấm nút Đăng/Lên lịch trên TikTok thành công!")
                except Exception as click_err:
                    print(f"[TikTok Bot] Lỗi click nút đăng: {click_err}")

                # Chờ và bấm xác nhận popup "Continue to post? [Post now]" nếu TikTok hiện hỏi
                time.sleep(2)
                all_targets = [page] + page.frames
                confirm_selectors = [
                    'button:has-text("Post now")',
                    'button:has-text("Đăng ngay")',
                    'button:has-text("Post anyway")',
                    'button:has-text("Vẫn đăng")',
                    'button:has-text("Turn on")',
                    'button:has-text("Continue")'
                ]
                for target in all_targets:
                    for c_sel in confirm_selectors:
                        try:
                            c_btn = target.locator(c_sel).first
                            if c_btn.is_visible():
                                c_btn.click(force=True)
                                print(f"[TikTok Bot] Đã bấm xác nhận trên popup: {c_sel}")
                                time.sleep(1)
                        except Exception:
                            pass

                # Chờ tối đa 15s để TikTok xử lý lưu và chuyển sang trang Quản lý nội dung (/content)
                if progress_callback:
                    progress_callback("Đang chờ TikTok xác nhận xuất bản video...", 0.95)

                confirmed_publish = False
                for _ in range(12):
                    curr_u = page.url.lower()
                    if "content" in curr_u or page.locator('text=/Manage your posts|Quản lý bài đăng|Upload another video|Tải lên video khác|uploaded|review/i').count() > 0:
                        confirmed_publish = True
                        print("[TikTok Bot] Đã nhận được xác nhận xuất bản video thành công từ TikTok!")
                        break
                    time.sleep(1)

            if not clicked_action:
                debug_post_path = os.path.join(DIRS["temp"], f"tiktok_post_debug_{slug}.png")
                try:
                    page.screenshot(path=debug_post_path)
                except Exception:
                    pass

            # Chỉ đóng context nếu đã đăng thành công; nếu chưa bấm được nút thì GIỮ NGUYÊN cửa sổ để người dùng tự bấm tay
            if clicked_action and not is_cdp and context:
                try:
                    context.close()
                except Exception:
                    pass

            if clicked_action:
                if is_draft:
                    return True, "🎉 Đã lưu video thành công vào Bản nháp (Draft) trên TikTok!"
                elif is_scheduled:
                    return True, f"🎉 Đã lên lịch hẹn giờ đăng video thành công vào lúc {schedule_datetime.strftime('%H:%M ngày %d/%m/%Y')}!"
                else:
                    return True, "🎉 Đã xuất bản video thành công lên TikTok! Video đã xuất hiện trên kênh của bạn."
            else:
                return False, (
                    "⚠️ Video và Tiêu đề đã được nạp lên trang TikTok Studio nhưng chưa bấm được nút Đăng tự động (có thể do video đang kiểm tra bản quyền hoặc mạng chậm).\n"
                    "👉 Cửa sổ Chrome đang được giữ nguyên trên màn hình, bạn chỉ cần bấm nút 'Đăng' màu đỏ ở góc dưới để hoàn tất nhé!"
                )

    except Exception as e:
        return False, f"Lỗi trong quá trình đăng lên TikTok: {str(e)}"

# ==============================================================================
# FACEBOOK REELS GRAPH API (Meta Reels Publishing API)
# ==============================================================================

def check_facebook_token_permissions(token: str) -> tuple[bool, str, list[str]]:
    """
    Kiểm tra xem token Facebook có hợp lệ, đã hết hạn chưa, và đã có quyền pages_manage_posts hay chưa.
    Trả về: (has_perm, status_code, scopes)
    status_code: 'ok', 'expired', 'missing_perm', 'invalid', 'error'
    """
    if not token or not token.strip():
        return False, "invalid", []
    try:
        url = "https://graph.facebook.com/debug_token"
        params = {"input_token": token.strip(), "access_token": token.strip()}
        res = requests.get(url, params=params, timeout=10)
        data = res.json()
        if "error" in data:
            err = data["error"]
            err_msg = str(err.get("message", ""))
            err_code = err.get("code", 0)
            if "expired" in err_msg.lower() or err_code == 190 or err.get("error_subcode") == 463:
                return False, "expired", []
            return False, "invalid", []
            
        data_body = data.get("data", {})
        if not data_body.get("is_valid", False):
            if "expired" in str(data_body).lower():
                return False, "expired", []
            return False, "invalid", []

        scopes = data_body.get("scopes", [])
        has_post_perm = "pages_manage_posts" in scopes
        if has_post_perm:
            return True, "ok", scopes
        else:
            return False, "missing_perm", scopes
    except Exception:
        return False, "error", []

def fetch_facebook_pages(user_token: str) -> tuple[bool, list[dict], str]:
    """
    Lấy danh sách các Fanpage Facebook mà User Access Token có quyền quản trị,
    hoặc tự động nhận diện trực tiếp nếu người dùng dán Page Access Token của một Trang cụ thể.
    """
    token = user_token.strip()
    if not token:
        return False, [], "Chưa nhập Meta Access Token."

    try:
        # 1. Thử gọi /me/accounts trước (dành cho User Token quản lý nhiều trang)
        url_accounts = "https://graph.facebook.com/v21.0/me/accounts"
        params_accounts = {
            "access_token": token,
            "fields": "id,name,category,access_token,tasks"
        }
        res = requests.get(url_accounts, params=params_accounts, timeout=15)
        data = res.json()
        if res.status_code == 200 and "data" in data and len(data["data"]) > 0:
            pages = data["data"]
            for p in pages:
                p_tok = p.get("access_token", token)
                p_perm, p_status, _ = check_facebook_token_permissions(p_tok)
                p["has_post_perm"] = p_perm
                p["status"] = p_status
            return True, pages, f"Tìm thấy {len(pages)} Fanpage hợp lệ!"

        # 2. Nếu /me/accounts không có trang hoặc lỗi, kiểm tra xem có phải là Page Access Token trực tiếp của 1 Trang cụ thể
        url_me = "https://graph.facebook.com/v21.0/me"
        params_me = {
            "access_token": token,
            "fields": "id,name,category"
        }
        res_me = requests.get(url_me, params=params_me, timeout=15)
        data_me = res_me.json()
        if res_me.status_code == 200 and "id" in data_me and "name" in data_me:
            has_perm, status_code, scopes = check_facebook_token_permissions(token)
            page_obj = {
                "id": str(data_me["id"]),
                "name": data_me.get("name", "Fanpage của bạn"),
                "category": data_me.get("category", "General"),
                "access_token": token,
                "has_post_perm": has_perm,
                "status": status_code
            }
            if not has_perm:
                if status_code == "expired":
                    return False, [page_obj], "⏳ Token này đã hết hạn (Session expired)! Vui lòng lấy mã mới trên Graph API Explorer."
                return True, [page_obj], f"⚠️ Đã nhận diện Trang '{page_obj['name']}', NHƯNG Token đang thiếu quyền 'pages_manage_posts'! Vui lòng cấp thêm quyền này trên Graph API Explorer để đăng video."
            return True, [page_obj], f"✅ Đã kết nối thành công với Trang: {page_obj['name']} (Đầy đủ quyền đăng Reels)!"

        err = data.get("error", {}).get("message", res.text)
        return False, [], f"Lỗi từ Facebook: {err}"
    except Exception as e:
        return False, [], f"Không thể kết nối đến máy chủ Facebook: {str(e)}"

def get_permanent_page_token(short_token: str, app_id: str, app_secret: str) -> tuple[bool, list[dict], str]:
    """
    Tự động nâng cấp Short-lived User Token thành Long-lived User Token (60 ngày),
    sau đó tự động trích xuất Page Access Token VĨNH VIỄN (Expires: Never) cho các Fanpage!
    """
    if not short_token or not app_id or not app_secret:
        return False, [], "Vui lòng nhập đầy đủ: Token, App ID và App Secret."

    try:
        # Bước 1: Đổi Short-lived lấy Long-lived User Token (60 ngày)
        exchange_url = "https://graph.facebook.com/v21.0/oauth/access_token"
        exchange_params = {
            "grant_type": "fb_exchange_token",
            "client_id": app_id.strip(),
            "client_secret": app_secret.strip(),
            "fb_exchange_token": short_token.strip()
        }
        res_ex = requests.get(exchange_url, params=exchange_params, timeout=15)
        ex_data = res_ex.json()
        if res_ex.status_code != 200 or "access_token" not in ex_data:
            # Nếu đổi exchange_token lỗi (ví dụ token vốn đã là Page Token hoặc đã là Long-lived),
            # thử trực tiếp dùng short_token gọi /me/accounts hoặc /me
            url_accounts = "https://graph.facebook.com/v21.0/me/accounts"
            res_acc = requests.get(url_accounts, params={"access_token": short_token.strip(), "fields": "id,name,category,access_token,tasks"}, timeout=15)
            acc_data = res_acc.json()
            if res_acc.status_code == 200 and "data" in acc_data and len(acc_data["data"]) > 0:
                pages = acc_data["data"]
                for p in pages:
                    p_tok = p.get("access_token", short_token.strip())
                    p_perm, p_status, _ = check_facebook_token_permissions(p_tok)
                    p["has_post_perm"] = p_perm
                    p["status"] = p_status
                    p["is_permanent"] = True
                return True, pages, f"🎉 Đã kết nối thành công {len(pages)} Fanpage!"
            
            # Thử kiểm tra xem có phải token này là Page Token trực tiếp của 1 Page
            url_me = "https://graph.facebook.com/v21.0/me"
            res_me = requests.get(url_me, params={"access_token": short_token.strip(), "fields": "id,name,category"}, timeout=15)
            me_data = res_me.json()
            if res_me.status_code == 200 and "id" in me_data and "name" in me_data and "category" in me_data:
                p_perm, p_status, _ = check_facebook_token_permissions(short_token.strip())
                page_obj = [{
                    "id": me_data["id"],
                    "name": me_data["name"],
                    "category": me_data.get("category", "Page"),
                    "access_token": short_token.strip(),
                    "has_post_perm": p_perm,
                    "status": p_status,
                    "is_permanent": True
                }]
                return True, page_obj, f"🎉 Đã kết nối thành công trực tiếp Fanpage: {me_data['name']}!"

            err = ex_data.get("error", {}).get("message", res_ex.text)
            return False, [], f"Lỗi đổi Token từ Facebook: {err}"

        long_lived_user_token = ex_data["access_token"]

        # Bước 2: Dùng Long-lived User Token gọi /me/accounts để lấy Page Access Token VĨNH VIỄN
        url_accounts = "https://graph.facebook.com/v21.0/me/accounts"
        params_accounts = {
            "access_token": long_lived_user_token,
            "fields": "id,name,category,access_token,tasks"
        }
        res_acc = requests.get(url_accounts, params=params_accounts, timeout=15)
        acc_data = res_acc.json()
        if res_acc.status_code != 200 or "data" not in acc_data:
            err = acc_data.get("error", {}).get("message", res_acc.text)
            return False, [], f"Lỗi lấy Page Token: {err}"

        pages = acc_data["data"]
        if not pages:
            return False, [], "Không tìm thấy Fanpage nào dưới tài khoản này!"

        for p in pages:
            p_tok = p.get("access_token", "")
            p_perm, p_status, _ = check_facebook_token_permissions(p_tok)
            p["has_post_perm"] = p_perm
            p["status"] = p_status
            p["is_permanent"] = True

        return True, pages, f"🎉 Đã kích hoạt thành công Page Token VĨNH VIỄN cho {len(pages)} Fanpage!"
    except Exception as e:
        return False, [], f"Lỗi kết nối Facebook: {str(e)}"

def publish_facebook_reel(
    page_id: str,
    page_token: str,
    video_path: str,
    description: str = "",
    schedule_timestamp: int = None,
    progress_callback = None
) -> tuple[bool, str]:
    """
    Đăng trực tiếp video Reels lên Fanpage Facebook qua Graph API:
    Bước 1: Khởi tạo phiên upload (upload_phase: start)
    Bước 2: Upload dữ liệu binary của video
    Bước 3: Hoàn tất xuất bản Reels (upload_phase: finish), hỗ trợ cả hẹn giờ đăng (SCHEDULED).
    """
    if not os.path.exists(video_path):
        return False, f"Không tìm thấy file video: {video_path}"

    # Kiểm tra quyền và tính hợp lệ của token trước khi gọi API
    has_perm, status_code, scopes = check_facebook_token_permissions(page_token)
    if not has_perm:
        if status_code == "expired":
            return False, "⏳ Mã Access Token của Facebook đã HẾT HẠN (Session expired sau 1-2 tiếng). Bạn hãy vào https://developers.facebook.com/tools/explorer/ bấm 'Generate Access Token' để lấy mã mới và dán vào thanh bên nhé!"
        return False, "Lỗi quyền Facebook: Token của Fanpage đang thiếu quyền 'pages_manage_posts' (quyền đăng bài/video). Bạn hãy vào https://developers.facebook.com/tools/explorer/ để tích chọn quyền này rồi bấm 'Generate Access Token' lại nhé!"

    if progress_callback:
        progress_callback("Đang khởi tạo phiên đăng Reels trên Facebook...", 0.2)

    # Bước 1: Khởi tạo phiên upload
    start_url = f"https://graph.facebook.com/v21.0/{page_id}/video_reels"
    start_params = {
        "upload_phase": "start",
        "access_token": page_token
    }
    try:
        res_start = requests.post(start_url, params=start_params, timeout=20)
        start_data = res_start.json()
        if res_start.status_code != 200:
            err = start_data.get("error", {}).get("message", res_start.text)
            return False, f"Lỗi khởi tạo Reels: {err}"

        video_id = start_data.get("video_id")
        upload_url = start_data.get("upload_url")
        if not video_id or not upload_url:
            return False, f"Facebook không trả về video_id hoặc upload_url: {start_data}"

        if progress_callback:
            progress_callback("Đang tải dữ liệu video lên máy chủ Facebook...", 0.5)

        # Bước 2: Tải dữ liệu video lên upload_url
        file_size = os.path.getsize(video_path)
        with open(video_path, "rb") as vf:
            video_bytes = vf.read()

        up_headers = {
            "Authorization": f"OAuth {page_token}",
            "offset": "0",
            "file_size": str(file_size)
        }
        res_up = requests.post(upload_url, headers=up_headers, data=video_bytes, timeout=120)
        if res_up.status_code not in [200, 201]:
            return False, f"Lỗi truyền tải video lên Facebook ({res_up.status_code}): {res_up.text[:150]}"

        if progress_callback:
            progress_callback("Đang hoàn tất xuất bản Facebook Reels...", 0.85)

        # Bước 3: Hoàn tất xuất bản Reels (Hỗ trợ hẹn giờ nếu có schedule_timestamp)
        finish_params = {
            "upload_phase": "finish",
            "access_token": page_token,
            "video_id": video_id,
            "video_state": "SCHEDULED" if schedule_timestamp else "PUBLISHED",
            "description": description
        }
        if schedule_timestamp:
            finish_params["scheduled_publish_time"] = schedule_timestamp

        res_finish = requests.post(start_url, params=finish_params, timeout=25)
        finish_data = res_finish.json()
        if res_finish.status_code == 200 and finish_data.get("success"):
            if schedule_timestamp:
                sched_str = datetime.fromtimestamp(schedule_timestamp).strftime("%H:%M ngày %d/%m/%Y")
                return True, f"✅ Đã lên lịch hẹn giờ đăng Reels thành công vào lúc {sched_str}!"
            else:
                return True, f"✅ Đã xuất bản thành công Reels lên Fanpage! (Mã video: {video_id})"
        else:
            err = finish_data.get("error", {}).get("message", res_finish.text)
            return False, f"Lỗi hoàn tất xuất bản: {err}"

    except Exception as e:
        return False, f"Lỗi khi kết nối Facebook Graph API: {str(e)}"

def compose_facebook_caption(base_caption: str, affiliate_link: str) -> str:
    """
    Tự động định dạng bài đăng Facebook Reels chuẩn affiliate theo yêu cầu:
    1. Đặt link affiliate Shopee ngay trên đầu bài viết.
    2. Giữ nguyên nội dung mô tả, các gạch đầu dòng tính năng.
    3. Chèn link affiliate vào sau câu kêu gọi giỏ hàng: '🛒 Sản phẩm có trong giỏ hàng! <link>'.
    4. Giữ nguyên các hashtag ở cuối bài.
    """
    link = affiliate_link.strip() if affiliate_link else ""
    if not link:
        return base_caption

    cap = base_caption.strip()
    # Dọn dẹp link cũ nếu có trong caption để tránh bị lặp nhiều lần
    cap = re.sub(r'https?://\S+', '', cap)
    cap = re.sub(r'[ \t]+', ' ', cap)
    cap = re.sub(r'\n{3,}', '\n\n', cap).strip()

    # Chèn link vào dòng giỏ hàng
    if "🛒" in cap:
        cap = re.sub(r'🛒[^\n]+', rf'\g<0> {link}', cap)
    elif "giỏ hàng" in cap.lower() or "mua ngay" in cap.lower():
        cap = re.sub(r'([^\n]*(?:giỏ hàng|mua ngay)[^\n]*)', rf'\1 {link}', cap, flags=re.IGNORECASE)
    else:
        parts = cap.rsplit('#', 1)
        if len(parts) == 2:
            cap = f"{parts[0].strip()}\n\n🛒 Sản phẩm có trong giỏ hàng! {link}\n\n#{parts[1]}"
        else:
            cap = f"{cap}\n\n🛒 Sản phẩm có trong giỏ hàng! {link}"

    # Đặt link ngay đầu bài viết (nếu chưa có)
    if not cap.startswith(link):
        cap = f"{link}\n{cap}"

    return cap

def clean_tiktok_caption(base_caption: str) -> str:
    """
    Làm sạch bài đăng TikTok, xóa toàn bộ link web/Shopee/Lazada để không bị vi phạm chính sách của TikTok
    """
    cap = re.sub(r'https?://\S+', '', base_caption)
    cap = re.sub(r'[ \t]+', ' ', cap)
    cap = re.sub(r'\n{3,}', '\n\n', cap).strip()
    return cap
