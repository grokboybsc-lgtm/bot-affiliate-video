import os
import sys
import json
import time
import base64
import subprocess
from datetime import datetime
from urllib.parse import urlparse

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except (ImportError, ModuleNotFoundError):
    sync_playwright = None
    PLAYWRIGHT_AVAILABLE = False

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DIRS

MUSE_CONFIG_PATH = os.path.join(DIRS["assets"], "muse_settings.json")
URBAN_VPN_EXT_ID = "eppiocemhmnlbhjplcgkofciiegomcon"
URBAN_VPN_STORE_URL = f"https://chromewebstore.google.com/detail/urban-vpn-proxy/{URBAN_VPN_EXT_ID}"
BUILTIN_CHROME_EXT_IDS = {
    "ghbmnnjooekpmoecnnnilnnbdlolhkhi",  # Google Docs Offline
    "nmmhkkegccagdldgiimedpiccmgmieda",  # Chrome Web Store Payments
}


def load_muse_network_config() -> dict:
    """Tải cấu hình mạng riêng (Proxy / Urban VPN / Tài khoản Muse.ai)."""
    default_cfg = {
        "proxy": "",
        "use_visible_browser": True,
        "require_urban_vpn": True,
        "login_email": "",
        "inbox_url": "",
    }
    if os.path.exists(MUSE_CONFIG_PATH):
        try:
            with open(MUSE_CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {
                    "proxy": str(data.get("proxy", "") or "").strip(),
                    "use_visible_browser": bool(data.get("use_visible_browser", True)),
                    "require_urban_vpn": bool(data.get("require_urban_vpn", True)),
                    "login_email": str(data.get("login_email", "") or "").strip(),
                    "inbox_url": str(data.get("inbox_url", "") or "").strip(),
                }
        except Exception:
            pass
    return default_cfg


def save_muse_network_config(
    proxy: str = "",
    use_visible_browser: bool = True,
    require_urban_vpn: bool = True,
    login_email: str | None = None,
    inbox_url: str | None = None
):
    """Lưu cấu hình Proxy / Urban VPN và thông tin hộp thư OTP riêng cho Muse.ai."""
    existing = load_muse_network_config()
    os.makedirs(os.path.dirname(MUSE_CONFIG_PATH), exist_ok=True)
    with open(MUSE_CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(
            {
                "proxy": (proxy or "").strip(),
                "use_visible_browser": bool(use_visible_browser),
                "require_urban_vpn": bool(require_urban_vpn),
                "login_email": existing.get("login_email", "") if login_email is None else login_email.strip(),
                "inbox_url": existing.get("inbox_url", "") if inbox_url is None else inbox_url.strip(),
            },
            f,
            ensure_ascii=False,
            indent=2
        )


def _parse_playwright_proxy(proxy_str: str) -> dict | None:
    """Chuẩn hóa chuỗi proxy (http/socks5, có hoặc không có user:pass) cho Playwright."""
    raw = (proxy_str or "").strip()
    if not raw:
        return None
    if "://" not in raw:
        raw = f"http://{raw}"
    parsed = urlparse(raw)
    if not parsed.hostname:
        return None
    server = f"{parsed.scheme}://{parsed.hostname}"
    if parsed.port:
        server += f":{parsed.port}"
    cfg = {"server": server}
    if parsed.username:
        cfg["username"] = parsed.username
    if parsed.password:
        cfg["password"] = parsed.password
    return cfg


def is_urban_vpn_installed() -> bool:
    """Kiểm tra Urban VPN Extension (eppiocemhmnlbhjplcgkofciiegomcon) đã cài trong muse_profile chưa."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ext_root = os.path.join(base_dir, "muse_profile", "Default", "Extensions", URBAN_VPN_EXT_ID)
    if not os.path.exists(ext_root):
        return False
    for entry in os.listdir(ext_root):
        manifest_path = os.path.join(ext_root, entry, "manifest.json")
        if os.path.exists(manifest_path):
            return True
    return False


def _get_urban_vpn_popup_url() -> str:
    """Lấy đường dẫn trang popup của Urban VPN từ manifest.json."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ext_root = os.path.join(base_dir, "muse_profile", "Default", "Extensions", URBAN_VPN_EXT_ID)
    if os.path.exists(ext_root):
        for entry in sorted(os.listdir(ext_root), reverse=True):
            manifest_path = os.path.join(ext_root, entry, "manifest.json")
            if os.path.exists(manifest_path):
                try:
                    with open(manifest_path, "r", encoding="utf-8") as f:
                        mf = json.load(f)
                    popup = (
                        mf.get("action", {}).get("default_popup")
                        or mf.get("browser_action", {}).get("default_popup")
                        or "popup/index.html"
                    ).lstrip("/")
                    return f"chrome-extension://{URBAN_VPN_EXT_ID}/{popup}"
                except Exception:
                    pass
    return f"chrome-extension://{URBAN_VPN_EXT_ID}/popup/index.html"


def has_muse_extensions() -> bool:
    """Kiểm tra xem profile Muse.ai đã cài Extension bên ngoài (như Urban VPN) hay chưa."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ext_dir = os.path.join(base_dir, "muse_profile", "Default", "Extensions")
    if not os.path.exists(ext_dir):
        return False
    return any(
        not name.startswith("Temp") and name not in BUILTIN_CHROME_EXT_IDS
        for name in os.listdir(ext_dir)
    )


def _find_chrome_exe() -> str:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return ""


def _bring_chrome_window_to_front() -> int:
    """Đẩy cửa sổ Chrome riêng của Muse (Urban VPN / Chrome Web Store) lên trên cùng màn hình Windows."""
    if os.name != "nt":
        return 0
    try:
        import ctypes
        user32 = ctypes.windll.user32
        EnumWindows = user32.EnumWindows
        EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        GetWindowTextW = user32.GetWindowTextW
        GetWindowTextLengthW = user32.GetWindowTextLengthW
        IsWindowVisible = user32.IsWindowVisible
        ShowWindow = user32.ShowWindow
        SetForegroundWindow = user32.SetForegroundWindow

        targets = []
        def foreach_window(hwnd, _lparam):
            if IsWindowVisible(hwnd):
                length = GetWindowTextLengthW(hwnd)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    GetWindowTextW(hwnd, buf, length + 1)
                    title = buf.value.lower()
                    if ("urban vpn" in title or "chrome web store" in title or "muse.ai" in title) and "studio" not in title:
                        targets.append(hwnd)
            return True

        EnumWindows(EnumWindowsProc(foreach_window), 0)
        for hwnd in targets:
            ShowWindow(hwnd, 9)  # SW_RESTORE
            SetForegroundWindow(hwnd)
        return len(targets)
    except Exception:
        return 0


def _kill_orphan_cdp_9222():
    """Chỉ tắt tiến trình Chrome đang chiếm cổng 9222 nếu bị ẩn (không ảnh hưởng Chrome cá nhân)."""
    if os.name != "nt":
        return
    try:
        out = subprocess.check_output(["netstat", "-ano"], text=True, errors="ignore")
        for line in out.splitlines():
            if ":9222 " in line and "LISTENING" in line:
                parts = line.split()
                if parts:
                    pid = parts[-1]
                    if pid.isdigit() and int(pid) > 0:
                        subprocess.run(["taskkill", "/F", "/PID", pid, "/T"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def _launch_chrome_via_explorer(base_dir: str, profile_dir: str, chrome_exe: str, target_url: str, proxy_server: str = ""):
    """Khởi chạy Chrome bằng ShellExecuteW (SW_SHOWMAXIMIZED=3) để cửa sổ hiện rõ 100%, không bị ẩn."""
    import ctypes
    proxy_flag = f' "--proxy-server={proxy_server}"' if proxy_server else ""
    args = (
        f'--remote-debugging-port=9222 "--user-data-dir={profile_dir}" '
        f'--disable-blink-features=AutomationControlled --no-first-run --no-default-browser-check '
        f'--new-window --start-maximized{proxy_flag} "{target_url}"'
    )
    ctypes.windll.shell32.ShellExecuteW(None, "open", chrome_exe, args, base_dir, 3)


def launch_muse_chrome_window(open_vpn_store: bool = True) -> bool:
    """
    Mở cửa sổ Chrome riêng của Muse.ai (cổng 9222):
    - Nếu chưa cài Urban VPN: chỉ mở trang cài Urban VPN (KHÔNG vào muse.ai trước để tránh ban).
    - Nếu đã cài Urban VPN: mở popup Urban VPN để kiểm tra/bật rồi mới mở Muse.ai.
    - Luôn đảm bảo có cửa sổ hiển thị thật trên màn hình người dùng.
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    profile_dir = os.path.join(base_dir, "muse_profile")
    chrome_exe = _find_chrome_exe()
    if not chrome_exe:
        return False

    net_cfg = load_muse_network_config()
    if not is_urban_vpn_installed() and open_vpn_store:
        target_url = URBAN_VPN_STORE_URL
    elif is_urban_vpn_installed() and net_cfg.get("require_urban_vpn", True):
        target_url = _get_urban_vpn_popup_url()
    else:
        target_url = "https://muse.ai/library/media?view=video"

    # Nếu Chrome cổng 9222 đang mở sẵn: kiểm tra xem có cửa sổ hiển thị thật không
    if PLAYWRIGHT_AVAILABLE and sync_playwright is not None:
        try:
            with sync_playwright() as p:
                b = p.chromium.connect_over_cdp("http://localhost:9222", timeout=2000)
                ctx = b.contexts[0] if b.contexts else None
                if ctx:
                    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
                    if target_url not in pg.url:
                        pg.goto(target_url, wait_until="domcontentloaded", timeout=15000)
                    pg.bring_to_front()
                    if _bring_chrome_window_to_front() > 0:
                        return True
                    # Nếu đang bị kẹt tiến trình ngầm không có cửa sổ -> tắt riêng PID 9222 để mở lại cửa sổ thật
                    _kill_orphan_cdp_9222()
                    time.sleep(1.0)
        except Exception:
            pass

    proxy_server = ""
    if net_cfg.get("proxy"):
        proxy_cfg = _parse_playwright_proxy(net_cfg["proxy"])
        if proxy_cfg:
            proxy_server = proxy_cfg["server"]

    if os.name == "nt":
        _launch_chrome_via_explorer(base_dir, profile_dir, chrome_exe, target_url, proxy_server=proxy_server)
    else:
        cmd = [
            chrome_exe,
            "--remote-debugging-port=9222",
            f"--user-data-dir={profile_dir}",
            "--disable-blink-features=AutomationControlled",
            "--new-window",
            "--start-maximized",
        ]
        if proxy_server:
            cmd.append(f"--proxy-server={proxy_server}")
        cmd.append(target_url)
        subprocess.Popen(cmd, creationflags=0)

    time.sleep(2.0)
    _bring_chrome_window_to_front()
    return True

def is_muse_logged_in() -> bool:
    """Kiểm tra xem thư mục profile của Muse đã tồn tại hay chưa"""
    if not PLAYWRIGHT_AVAILABLE:
        return False
    profile_dir = os.path.abspath(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "muse_profile"))
    if os.path.exists(profile_dir) and len(os.listdir(profile_dir)) > 3:
        return True
    return False

def _clean_zombie_chrome(profile_dir: str):
    """Dọn dẹp các tiến trình Chrome chạy ngầm bị treo để tránh lỗi ProcessSingleton"""
    lock_files = ["lockfile", "SingletonLock", "SingletonCookie", "SingletonSocket"]
    for lf in lock_files:
        fpath = os.path.join(profile_dir, lf)
        if os.path.exists(fpath):
            try:
                os.remove(fpath)
            except Exception:
                pass

def _check_browser_ip_country(context) -> tuple[str, str]:
    """Kiểm tra IP và mã quốc gia thực tế bên trong trình duyệt (ví dụ 'US', 'SG', 'VN')."""
    chk_page = None
    try:
        chk_page = context.new_page()
        for endpoint in ["https://api.country.is/", "https://ipwho.is/"]:
            try:
                chk_page.goto(endpoint, wait_until="domcontentloaded", timeout=12000)
                body = chk_page.inner_text("body")
                data = json.loads(body)
                country = str(data.get("country") or data.get("country_code") or "").strip().upper()
                ip = str(data.get("ip") or "").strip()
                if country:
                    return country, ip
            except Exception:
                continue
    except Exception:
        pass
    finally:
        if chk_page:
            try:
                chk_page.close()
            except Exception:
                pass
    return "", ""


def _ensure_urban_vpn_connected(context) -> tuple[bool, str]:
    """
    Kiểm tra IP trình duyệt trước khi vào Muse.ai:
    - Nếu đang là IP Việt Nam (hoặc chưa bật Urban VPN), tự mở popup Urban VPN để bấm kết nối.
    - Xác minh lại IP đã đổi sang nước ngoài mới cho phép tiếp tục (chống ban 100%).
    """
    country, ip = _check_browser_ip_country(context)
    if country and country != "VN":
        print(f"[Muse Anti-Ban] ✅ Urban VPN đang BẬT ({country} - {ip}). An toàn để vào Muse.ai!")
        return True, f"{country} ({ip})"

    print(f"[Muse Anti-Ban] ⚠️ Phát hiện IP hiện tại là '{country or 'Unknown'}' ({ip}). Đang tự động mở & bật Urban VPN...")
    popup_url = _get_urban_vpn_popup_url()
    vpn_page = None
    try:
        vpn_page = context.new_page()
        vpn_page.goto(popup_url, wait_until="domcontentloaded", timeout=15000)
        time.sleep(2.5)

        # Tự bấm nút đồng ý điều khoản nếu là lần mở đầu
        for agree_sel in [
            'button:has-text("Agree")',
            'button:has-text("Accept")',
            'button:has-text("Continue")',
            'button:has-text("Got it")',
        ]:
            try:
                btn = vpn_page.locator(agree_sel).first
                if btn.is_visible(timeout=800):
                    btn.click()
                    time.sleep(1.5)
            except Exception:
                pass

        # Tự bấm nút nguồn / Play để bật Urban VPN
        clicked_connect = False
        for play_sel in [
            '.play-button',
            '[class*="play-button"]',
            '[class*="PlayButton"]',
            'button[class*="connect"]',
            '[class*="power"]',
            'button',
        ]:
            try:
                el = vpn_page.locator(play_sel).first
                if el.is_visible(timeout=1000):
                    el.click()
                    clicked_connect = True
                    break
            except Exception:
                pass

        if clicked_connect:
            for _ in range(5):
                time.sleep(2.0)
                country, ip = _check_browser_ip_country(context)
                if country and country != "VN":
                    print(f"[Muse Anti-Ban] 🎉 Đã tự bật Urban VPN thành công ({country} - {ip})!")
                    return True, f"{country} ({ip})"
    except Exception as e:
        print(f"[Muse Anti-Ban] Lỗi khi thao tác popup Urban VPN: {e}")
    finally:
        if vpn_page:
            try:
                vpn_page.close()
            except Exception:
                pass

    return False, f"{country or 'Không rõ'} ({ip or 'N/A'})"


def generate_video_from_muse(prompt: str, image_path: str = None, output_path: str = None, timeout_seconds: int = 180) -> str:
    """
    Tự động hóa hoàn toàn 100% việc tạo video từ Muse.ai:
    1. Mở Muse.ai tự động với phiên đăng nhập của người dùng.
    2. Đính kèm ảnh sản phẩm thực tế vào chat Muse.ai.
    3. Gửi prompt chuẩn chuyên biệt để Muse.ai bám sát ảnh gốc (không đổi sang đồ khác).
    4. Chờ Muse.ai khởi tạo và render xong video MỚI NHẤT (chống tải nhầm video cũ).
    5. Mở video vừa tạo trong thư viện và trích xuất file MP4 gốc chất lượng cao về máy.
    """
    if not PLAYWRIGHT_AVAILABLE or sync_playwright is None:
        raise RuntimeError("Tính năng mở trình duyệt tự động Muse.ai chỉ hoạt động trên máy tính cá nhân. Khi dùng trên Cloud / điện thoại, bạn hãy dán link video trực tiếp hoặc chọn chế độ Slide ảnh tĩnh nhé!")

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    profile_dir = os.path.join(base_dir, "muse_profile")
    chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    
    if not output_path:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(DIRS["temp"], f"muse_gen_{timestamp}.mp4")

    print(f"\n[Muse Bot] Bắt đầu tự động tạo video với prompt: '{prompt[:100]}...'")
    
    # Chuẩn hóa danh sách đường dẫn ảnh hợp lệ (hỗ trợ cả 1 ảnh hoặc nhiều ảnh)
    valid_images = []
    if isinstance(image_path, (list, tuple)):
        for p in image_path:
            if p and os.path.exists(p):
                valid_images.append(os.path.abspath(p))
    elif isinstance(image_path, str) and os.path.exists(image_path):
        valid_images.append(os.path.abspath(image_path))

    if valid_images:
        print(f"[Muse Bot] Đính kèm {len(valid_images)} ảnh sản phẩm vào Muse.ai:")
        for idx, img in enumerate(valid_images):
            print(f"  + Ảnh {idx+1}: {img}")

    downloaded_video_path = None

    with sync_playwright() as p:
        browser = None
        context = None
        is_cdp = False

        # 1. Kết nối qua cổng CDP 9222 nếu Chrome đang mở sẵn
        net_cfg = load_muse_network_config()
        require_urban = bool(net_cfg.get("require_urban_vpn", True)) and not bool(net_cfg.get("proxy"))
        use_visible = bool(net_cfg.get("use_visible_browser", True)) or require_urban
        proxy_cfg = _parse_playwright_proxy(net_cfg.get("proxy", ""))

        if require_urban and not is_urban_vpn_installed():
            raise RuntimeError(
                "🛡️ [CHỐNG BAN MUSE.AI] Chưa cài tiện ích Urban VPN trong Chrome Muse.ai! "
                "Bot đã chặn không cho vào Muse.ai để bảo vệ tài khoản của bạn. "
                "Hãy bấm nút '🚀 Mở Chrome Muse.ai (Để bật VPN)' cài Urban VPN xong rồi bật lên nhé!"
            )

        try:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            context = browser.contexts[0] if browser.contexts else browser.new_context()
            is_cdp = True
            print("[Muse Bot] Đã kết nối tự động vào Chrome đang mở qua cổng 9222.")
        except Exception:
            pass

        # 2. Nếu chưa có kết nối:
        #    - Khi yêu cầu Urban VPN hoặc hiện Chrome: mở Google Chrome thật (giúp Extension chạy ổn định 100%) rồi nối CDP 9222.
        #    - Nếu dùng Proxy hoặc chạy ngầm không Extension: khởi động Playwright persistent context.
        if not context:
            _clean_zombie_chrome(profile_dir)
            if use_visible and os.path.exists(chrome_exe):
                if os.name == "nt":
                    _launch_chrome_via_explorer(
                        base_dir,
                        profile_dir,
                        chrome_exe,
                        "about:blank",
                        proxy_server=(proxy_cfg["server"] if proxy_cfg else ""),
                    )
                else:
                    cmd = [
                        chrome_exe,
                        "--remote-debugging-port=9222",
                        f"--user-data-dir={profile_dir}",
                        "--disable-blink-features=AutomationControlled",
                        "--no-first-run",
                        "--no-default-browser-check",
                        "about:blank",
                    ]
                    if proxy_cfg:
                        cmd.append(f"--proxy-server={proxy_cfg['server']}")
                    subprocess.Popen(cmd, creationflags=0)
                for _ in range(16):
                    time.sleep(0.5)
                    try:
                        browser = p.chromium.connect_over_cdp("http://localhost:9222")
                        context = browser.contexts[0] if browser.contexts else browser.new_context()
                        is_cdp = True
                        print("[Muse Bot] Đã khởi động Chrome thật (hỗ trợ Urban VPN) qua cổng 9222.")
                        break
                    except Exception:
                        pass

            if not context:
                launch_args = {
                    "user_data_dir": profile_dir,
                    "headless": not use_visible,
                    "ignore_default_args": ["--disable-extensions"] if use_visible else None,
                    "args": [
                        "--no-sandbox",
                        "--disable-gpu",
                        "--disable-blink-features=AutomationControlled",
                        "--remote-debugging-port=9222"
                    ]
                }
                if launch_args["ignore_default_args"] is None:
                    del launch_args["ignore_default_args"]
                if proxy_cfg:
                    launch_args["proxy"] = proxy_cfg
                if os.path.exists(chrome_exe):
                    launch_args["executable_path"] = chrome_exe

                try:
                    context = p.chromium.launch_persistent_context(**launch_args)
                    print(f"[Muse Bot] Đã khởi động Chrome ({'hiển thị VPN' if use_visible else 'ngầm'}) với profile người dùng.")
                except Exception as launch_err:
                    print(f"[Muse Bot] Thử giải phóng tiến trình cũ: {launch_err}")
                    if "Executable doesn't exist" in str(launch_err) or "playwright install" in str(launch_err):
                        print(f"[Muse Bot] Trình duyệt Playwright chưa được cài đặt trên môi trường này.")
                        return None
                    try:
                        subprocess.run(["taskkill", "/F", "/IM", "chrome.exe", "/T"], capture_output=True, timeout=3)
                        time.sleep(1.5)
                    except Exception:
                        pass
                    _clean_zombie_chrome(profile_dir)
                    try:
                        context = p.chromium.launch_persistent_context(**launch_args)
                    except Exception as final_err:
                        print(f"[Muse Bot] Không thể khởi động Chrome: {final_err}")
                        return None

        # 2.5 KIỂM TRA & BẬT URBAN VPN TRƯỚC KHI ĐƯỢC PHÉP VÀO MUSE.AI (CHỐNG BAN 100%)
        if require_urban:
            vpn_ok, vpn_info = _ensure_urban_vpn_connected(context)
            if not vpn_ok:
                raise RuntimeError(
                    f"🛡️ [CHỐNG BAN MUSE.AI] Đã DỪNG truy cập Muse.ai vì Urban VPN chưa bật (IP hiện tại: {vpn_info}). "
                    f"Hãy bấm bật Urban VPN (chọn US / Singapore) trong cửa sổ Chrome Muse.ai rồi bấm tạo video lại nhé!"
                )

        # 3. Mở trang quản lý media của Muse.ai
        page = None
        for p_tab in context.pages:
            if "muse.ai" in p_tab.url:
                page = p_tab
                break

        if not page:
            page = context.pages[0] if context.pages else context.new_page()
            try:
                page.goto("https://muse.ai/library/media?view=video", wait_until="domcontentloaded", timeout=30000)
            except Exception as nav_e:
                print(f"[Muse Bot] Tải trang Muse: {nav_e}")
            time.sleep(4)
        else:
            try:
                page.goto("https://muse.ai/library/media?view=video", wait_until="domcontentloaded", timeout=30000)
                time.sleep(3)
            except Exception:
                pass

        try:
            # Chờ danh sách video hiện tại tải xong
            try:
                page.wait_for_selector("button.group.squircle-16 img", timeout=12000)
            except Exception:
                pass

            # 4. MỞ HỘP THOẠI CHAT TRƯỚC TIÊN (để nạp đầy đủ video cũ vào DOM)
            ta = page.locator('textarea[placeholder*="Message" i], textarea').first
            if not ta.is_visible(timeout=3000):
                create_btn = page.locator('button:has-text("Create a video"), button:has-text("Create")').first
                if create_btn.is_visible(timeout=3000):
                    print("[Muse Bot] Bấm nút '+ Create a video' để mở hộp chat...")
                    create_btn.click()
                    time.sleep(3)
                ta = page.locator('textarea[placeholder*="Message" i], textarea').first

            time.sleep(2) # Chờ hộp chat và lịch sử tin nhắn render hoàn tất

            # 5. GHI NHẬN DANH SÁCH VIDEO CŨ KHI HỘP CHAT ĐÃ MỞ
            # (Đảm bảo video N-1 của phiên trước đã nằm trong initial_srcs, không bao giờ bị nhận nhầm là video mới!)
            initial_srcs = page.evaluate("""() => {
                return Array.from(document.querySelectorAll('video'))
                    .filter(v => v.getAttribute('data-hatch-media-owner') !== 'avatar-layer')
                    .map(v => v.src)
                    .filter(s => s && s.length > 0);
            }""")
            initial_count = page.evaluate("() => document.querySelectorAll('button.group.squircle-16').length")
            print(f"[Muse Bot] Đã ghi nhận {len(initial_srcs)} video cũ trong chat, {initial_count} video trong thư viện.")

            # 6. Tải TOÀN BỘ ảnh sản phẩm lên khung chat (input[type='file'])
            if valid_images:
                file_inputs = page.locator('input[type="file"]')
                if file_inputs.count() > 0:
                    target_input = file_inputs.nth(1) if file_inputs.count() > 1 else file_inputs.first
                    try:
                        # Bật thuộc tính multiple nếu thẻ input chưa có
                        target_input.evaluate("el => el.setAttribute('multiple', 'multiple')")
                    except Exception:
                        pass
                    
                    try:
                        print(f"[Muse Bot] Đang tải đồng thời {len(valid_images)} ảnh lên Muse.ai...")
                        target_input.set_input_files(valid_images)
                        print(f"[Muse Bot] ✅ Đã nạp thành công toàn bộ {len(valid_images)} ảnh vào khung chat!")
                    except Exception as upload_err:
                        print(f"[Muse Bot] Tải cả cụm ảnh gặp lỗi ({upload_err}), chuyển sang nạp tuần tự từng ảnh...")
                        for single_p in valid_images:
                            try:
                                target_input.set_input_files(single_p)
                                time.sleep(1.2)
                            except Exception as single_err:
                                print(f"[Muse Bot] Lỗi khi nạp ảnh {single_p}: {single_err}")
                time.sleep(3)

            # 7. Nhập câu lệnh prompt vào ô chat
            if ta.is_visible(timeout=3000):
                print(f"[Muse Bot] Đang điền prompt: '{prompt[:80]}...'")
                ta.click()
                ta.fill(prompt)
                time.sleep(1)

                # 8. Bấm nút gửi (Send)
                send_btn = page.locator('button[aria-label="Send"], button[type="submit"]').first
                if send_btn.is_visible(timeout=2000):
                    print("[Muse Bot] Bấm nút Send...")
                    send_btn.click()
                else:
                    print("[Muse Bot] Nhấn phím Enter để gửi...")
                    ta.press("Enter")

                print(f"[Muse Bot] Đã gửi lệnh tạo thành công! Bắt đầu chu trình tạo video...")
                
                # Chờ tối thiểu 15 giây để Muse.ai tiếp nhận lệnh và bắt đầu chu trình vẽ (bắt buộc)
                print("[Muse Bot] Đang chờ Muse.ai khởi tạo tiến trình dựng video...")
                time.sleep(15)

                # 9. Vòng lặp theo dõi video MỚI render hoàn tất
                # (Chỉ chấp nhận video có src HOÀN TOÀN MỚI, tuyệt đối không lấy video N-1)
                real_video_ready = False
                start_wait = time.time()
                while time.time() - start_wait < timeout_seconds:
                    time.sleep(4)
                    elapsed = int(time.time() - start_wait) + 15

                    status = page.evaluate("""(initSrcs) => {
                        const nonAvatarVids = Array.from(document.querySelectorAll('video')).filter(v => 
                            v.getAttribute('data-hatch-media-owner') !== 'avatar-layer'
                        );
                        // Chỉ lọc các video có src hoàn toàn mới (chưa từng có trong initial_srcs)
                        const newVids = nonAvatarVids.filter(v => !initSrcs.includes(v.src));
                        const isChatWorking = document.body.innerText.includes('Muse is working');
                        const isSpinner = document.querySelector('[data-visualcompletion="loading-state"], [aria-label="Loading"]') !== null;
                        
                        // ĐIỀU KIỆN CHÍNH XÁC: Phải có ít nhất 1 video MỚI, kích thước thực tế, và Muse đã xong việc
                        const ready = newVids.length > 0 && newVids.every(v => v.videoWidth > 0 && v.duration > 0) && !isChatWorking && !isSpinner;
                        return {
                            ready: ready,
                            isChatWorking: isChatWorking,
                            isSpinner: isSpinner,
                            newCount: newVids.length,
                            totalCount: nonAvatarVids.length
                        };
                    }""", initial_srcs)

                    if status.get("ready") and elapsed >= 25:
                        print(f"[Muse Bot] 🎉 Đã phát hiện video MỚI ({status.get('newCount')} video mới) tạo hoàn tất trong chat ({elapsed}s)!")
                        real_video_ready = True
                        time.sleep(2)
                        break
                    else:
                        working_desc = "AI đang dựng chuyển động" if status.get("isChatWorking") else "chờ khởi tạo khung hình"
                        print(f"[Muse Bot] Muse.ai đang render ({elapsed}s)... [{working_desc}] (video mới: {status.get('newCount')})")

                # 10. Trích xuất CHÍNH XÁC file MP4 của video MỚI (chống hoàn toàn việc lấy nhầm video cũ N-1)
                extract_newest_js = """async (initSrcs) => {
                    const nonAvatarVids = Array.from(document.querySelectorAll('video')).filter(v => 
                        v.getAttribute('data-hatch-media-owner') !== 'avatar-layer'
                    );
                    // BẮT BUỘC: Chỉ lấy video có src MỚI, tuyệt đối không lấy video cũ trong initSrcs
                    const newVids = nonAvatarVids.filter(v => !initSrcs.includes(v.src));
                    if (newVids.length === 0) return null;
                    
                    const target = newVids[newVids.length - 1]; // Lấy video ở tin nhắn mới nhất
                    if (!target || !target.src) return null;
                    
                    const resp = await fetch(target.src);
                    const blob = await resp.blob();
                    return new Promise((resolve, reject) => {
                        const reader = new FileReader();
                        reader.onloadend = () => resolve({
                            size: blob.size,
                            src: target.src,
                            dur: target.duration,
                            w: target.videoWidth,
                            h: target.videoHeight,
                            b64: reader.result.split(',')[1]
                        });
                        reader.onerror = reject;
                        reader.readAsDataURL(blob);
                    });
                }"""

                res = page.evaluate(extract_newest_js, initial_srcs)
                if res and res.get("b64") and len(res["b64"]) > 50000:
                    raw_bytes = base64.b64decode(res["b64"])
                    with open(output_path, "wb") as f:
                        f.write(raw_bytes)
                    downloaded_video_path = output_path
                    print(f"[Muse Bot] ✅ Đã trích xuất thành công video MỚI TẠO từ chat: {output_path} ({len(raw_bytes):,} bytes, {res.get('dur')}s)")
                else:
                    # Phương án dự phòng 2: Mở thẻ đầu tiên trong Thư viện (Gallery Card 0)
                    print("[Muse Bot] Thử trích xuất dự phòng từ Thư viện (Gallery)...")
                    try:
                        page.keyboard.press("Escape")
                        time.sleep(2)
                        
                        # Kiểm tra xem số lượng thẻ trong thư viện đã tăng lên chưa
                        current_count = page.evaluate("() => document.querySelectorAll('button.group.squircle-16').length")
                        if current_count > initial_count:
                            print(f"[Muse Bot] Thư viện đã có thẻ mới ({current_count} > {initial_count}). Đang mở Card 0...")
                            first_card_btn = page.locator("button.group.squircle-16").first
                            first_card_btn.click()
                            time.sleep(3)
                            
                            extract_modal_js = """async () => {
                                const dialog = document.querySelector('[role="dialog"]');
                                const v = dialog ? dialog.querySelector('video') : null;
                                if (!v || !v.src) return null;
                                const resp = await fetch(v.src);
                                const blob = await resp.blob();
                                return new Promise((resolve, reject) => {
                                    const reader = new FileReader();
                                    reader.onloadend = () => resolve({
                                        size: blob.size,
                                        b64: reader.result.split(',')[1]
                                    });
                                    reader.onerror = reject;
                                    reader.readAsDataURL(blob);
                                });
                            }"""
                            res_modal = page.evaluate(extract_modal_js)
                            if res_modal and res_modal.get("b64"):
                                raw_bytes = base64.b64decode(res_modal["b64"])
                                with open(output_path, "wb") as f:
                                    f.write(raw_bytes)
                                downloaded_video_path = output_path
                                print(f"[Muse Bot] ✅ Đã trích xuất thành công video MỚI từ Gallery modal: {output_path} ({len(raw_bytes):,} bytes)")
                        else:
                            print(f"[Muse Bot] ⚠️ Thư viện chưa xuất hiện thẻ mới ({current_count} <= {initial_count}).")
                    except Exception as fallback_e:
                        print(f"[Muse Bot] Lỗi trích xuất dự phòng: {fallback_e}")

                if not downloaded_video_path:
                    debug_screen = os.path.join(DIRS["temp"], "muse_current_page.png")
                    page.screenshot(path=debug_screen)
                    print(f"[Muse Bot] ⚠️ Không thể tải video ({timeout_seconds}s). Đã lưu ảnh trạng thái: {debug_screen}")

        except Exception as flow_err:
            print(f"[Muse Bot] Lỗi trong quá trình tạo video: {flow_err}")
            debug_screen = os.path.join(DIRS["temp"], "muse_current_page.png")
            try:
                page.screenshot(path=debug_screen)
            except Exception:
                pass
        finally:
            if not is_cdp:
                try:
                    context.close()
                except Exception:
                    pass

    return downloaded_video_path

if __name__ == "__main__":
    print(f"Kiểm tra đăng nhập Muse: {is_muse_logged_in()}")
