import io
import os
import re
import time
import socket
import subprocess

APP_PORT = 8505


def get_lan_ip() -> str:
    """Lấy địa chỉ IP Wi-Fi nội bộ thực tế của máy tính."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def is_port_in_use(port: int = APP_PORT) -> bool:
    """Kiểm tra cổng cục bộ đã có dịch vụ đang chạy chưa."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1.0)
        return s.connect_ex(("127.0.0.1", port)) == 0


def generate_qr_png_bytes(url: str) -> bytes:
    """Tạo ảnh PNG mã QR trong bộ nhớ (tránh cache file cũ trên UI)."""
    if not url:
        return b""
    try:
        import qrcode
        img = qrcode.make(url.strip())
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return b""


def _get_pid_process_name(pid: int) -> str:
    """Trả về tên tiến trình (lowercase) theo PID trên Windows, hoặc '' nếu không tồn tại."""
    if not pid or pid <= 0:
        return ""
    try:
        if os.name == "nt":
            res = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"],
                capture_output=True, text=True, timeout=3
            )
            line = (res.stdout or "").strip().splitlines()
            if not line:
                return ""
            first = line[0].strip()
            if str(pid) not in first or first.startswith("INFO:"):
                return ""
            parts = [p.strip('"') for p in first.split(",")]
            return parts[0].lower() if parts else ""
        os.kill(pid, 0)
        return "alive"
    except Exception:
        return ""


def _is_pid_alive(pid: int, expected_names: tuple[str, ...] = ()) -> bool:
    """Kiểm tra tiến trình theo PID có đang còn chạy (và đúng tên nếu có) không."""
    proc_name = _get_pid_process_name(pid)
    if not proc_name:
        return False
    if os.name == "nt" and expected_names:
        return proc_name in tuple(n.lower() for n in expected_names)
    return True


def _clean_stale_tunnel_files(base_dir: str):
    """Xóa các file trạng thái tunnel đã chết để tránh hiển thị link/QR hỏng."""
    for fname in ("current_online_url.txt", "tunnel_pid.txt", "tunnel_provider.txt", "qr_code_online.png"):
        fpath = os.path.join(base_dir, fname)
        if os.path.exists(fpath):
            try:
                os.remove(fpath)
            except Exception:
                pass


def is_tunnel_running(base_dir: str) -> bool:
    """Kiểm tra xem đường hầm 4G hiện tại có đang thực sự hoạt động hay không."""
    pid_file = os.path.join(base_dir, "tunnel_pid.txt")
    if os.path.exists(pid_file):
        try:
            with open(pid_file, "r", encoding="utf-8") as f:
                pid = int(f.read().strip())
            if _is_pid_alive(pid, expected_names=("cloudflared.exe", "ssh.exe")):
                return True
        except Exception:
            pass
    # Fallback kiểm tra cloudflared.exe nếu được chạy từ bên ngoài
    try:
        if os.name == "nt":
            res = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq cloudflared.exe", "/NH"],
                capture_output=True, text=True, timeout=3
            )
            return "cloudflared.exe" in (res.stdout or "").lower()
    except Exception:
        pass
    return False


def stop_online_tunnel(base_dir: str):
    """Tắt mọi đường hầm 4G đang chạy và dọn sạch file link/QR cũ."""
    pid_file = os.path.join(base_dir, "tunnel_pid.txt")
    if os.path.exists(pid_file):
        try:
            with open(pid_file, "r", encoding="utf-8") as f:
                pid = int(f.read().strip())
            if os.name == "nt":
                if _is_pid_alive(pid, expected_names=("cloudflared.exe", "ssh.exe")):
                    subprocess.run(["taskkill", "/F", "/PID", str(pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                os.kill(pid, 15)
        except Exception:
            pass

    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/IM", "cloudflared.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

    _clean_stale_tunnel_files(base_dir)


def _save_tunnel_artifacts(base_dir: str, url: str, pid: int, provider: str = ""):
    """Lưu URL, PID, provider và ảnh mã QR cho đường hầm 4G đang chạy."""
    clean_url = url.strip()
    with open(os.path.join(base_dir, "current_online_url.txt"), "w", encoding="utf-8") as wf:
        wf.write(clean_url)
    if pid and pid > 0:
        with open(os.path.join(base_dir, "tunnel_pid.txt"), "w", encoding="utf-8") as pf:
            pf.write(str(pid))
    if provider:
        with open(os.path.join(base_dir, "tunnel_provider.txt"), "w", encoding="utf-8") as prf:
            prf.write(provider.strip())
    qr_bytes = generate_qr_png_bytes(clean_url)
    if qr_bytes:
        try:
            with open(os.path.join(base_dir, "qr_code_online.png"), "wb") as qf:
                qf.write(qr_bytes)
        except Exception:
            pass


def _sync_rotated_ssh_url(base_dir: str, current_url: str) -> str:
    """Nếu đang dùng localhost.run và log có domain xoay vòng mới, tự động cập nhật URL & QR."""
    if ".lhr.life" not in (current_url or ""):
        return current_url
    ssh_log = os.path.join(base_dir, "tunnel_ssh.log")
    if not os.path.exists(ssh_log):
        return current_url
    try:
        with open(ssh_log, "r", encoding="utf-8", errors="ignore") as rf:
            txt = rf.read()
        matches = re.findall(r"(https://[a-zA-Z0-9\-\.]+\.lhr\.life)", txt)
        if matches:
            latest_url = matches[-1].strip()
            if latest_url and latest_url != current_url.strip():
                pid = 0
                pid_file = os.path.join(base_dir, "tunnel_pid.txt")
                if os.path.exists(pid_file):
                    try:
                        with open(pid_file, "r", encoding="utf-8") as pf:
                            pid = int(pf.read().strip())
                    except Exception:
                        pid = 0
                _save_tunnel_artifacts(base_dir, latest_url, pid, "Localhost.run Tunnel")
                return latest_url
    except Exception:
        pass
    return current_url


def _get_ssl_context():
    """Tạo SSL context dùng certifi nếu có (Python 3.15 trên Windows có thể thiếu root CA mặc định)."""
    import ssl
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _resolve_via_doh_or_public(hostname: str) -> str:
    """Phân giải hostname qua Cloudflare DoH (requests) để tránh làm router Wi-Fi cache NXDOMAIN quá sớm."""
    if not hostname:
        return ""
    try:
        import requests
        r = requests.get(
            "https://cloudflare-dns.com/dns-query",
            params={"name": hostname, "type": "A"},
            headers={"Accept": "application/dns-json"},
            timeout=4,
        )
        if r.status_code == 200:
            data = r.json()
            for ans in data.get("Answer", []):
                if ans.get("type") == 1 and ans.get("data"):
                    return ans["data"].strip()
    except Exception:
        pass
    try:
        out = subprocess.run(
            ["nslookup", hostname, "1.1.1.1"],
            capture_output=True, text=True, timeout=4
        ).stdout or ""
        ips = re.findall(r"Address:\s*([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)", out)
        ips = [ip for ip in ips if ip != "1.1.1.1"]
        if ips:
            return ips[-1]
    except Exception:
        pass
    return ""


def _wait_tunnel_reachable(url: str, max_wait_sec: float = 18.0, initial_delay: float = 3.0) -> bool:
    """Chờ DNS đường hầm lan truyền và xác nhận phản hồi HTTP thật (qua 1.1.1.1 trước để tránh NXDOMAIN cache)."""
    import http.client
    import urllib.parse

    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or ""
    if initial_delay > 0:
        time.sleep(initial_delay)

    ctx = _get_ssl_context()
    deadline = time.time() + max_wait_sec
    while time.time() < deadline:
        ip = _resolve_via_doh_or_public(host) if host else ""
        if ip and host:
            conn = None
            try:
                raw_sock = socket.create_connection((ip, 443), timeout=4)
                tls_sock = ctx.wrap_socket(raw_sock, server_hostname=host)
                conn = http.client.HTTPSConnection(host, timeout=4)
                conn.sock = tls_sock
                conn.request("GET", "/", headers={"Host": host, "User-Agent": "Mozilla/5.0"})
                resp = conn.getresponse()
                if 200 <= resp.status < 500:
                    return True
            except Exception:
                pass
            finally:
                if conn:
                    try:
                        conn.close()
                    except Exception:
                        pass
        else:
            try:
                import requests
                r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=4)
                if 200 <= r.status_code < 500:
                    return True
            except Exception:
                pass
        time.sleep(1.5)
    return False


def get_live_tunnel_url(base_dir: str) -> str:
    """Lấy đường link 4G đang sống (tự đồng bộ nếu localhost.run xoay domain); tự dọn nếu đã tắt."""
    url_file = os.path.join(base_dir, "current_online_url.txt")
    if not is_tunnel_running(base_dir):
        _clean_stale_tunnel_files(base_dir)
        return ""
    if os.path.exists(url_file):
        try:
            with open(url_file, "r", encoding="utf-8") as f:
                saved_url = f.read().strip()
            return _sync_rotated_ssh_url(base_dir, saved_url)
        except Exception:
            return ""
    return ""


def get_live_tunnel_provider(base_dir: str) -> str:
    """Đọc tên nhà cung cấp đường hầm đang chạy."""
    prov_file = os.path.join(base_dir, "tunnel_provider.txt")
    if os.path.exists(prov_file):
        try:
            with open(prov_file, "r", encoding="utf-8") as f:
                return f.read().strip()
        except Exception:
            pass
    return ""


def _ensure_cloudflared(base_dir: str) -> str:
    """Đảm bảo có cloudflared.exe; tự tải nếu chưa tồn tại."""
    cf_exe = os.path.join(base_dir, "cloudflared.exe")
    if os.path.exists(cf_exe):
        return cf_exe
    try:
        import urllib.request
        cf_url = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
        urllib.request.urlretrieve(cf_url, cf_exe)
        if os.path.exists(cf_exe) and os.path.getsize(cf_exe) > 1_000_000:
            return cf_exe
    except Exception:
        pass
    return cf_exe if os.path.exists(cf_exe) else ""


def start_online_tunnel(
    base_dir: str,
    port: int = APP_PORT,
    detached: bool = True
) -> tuple[str, str, object]:
    """
    Khởi động đường hầm 4G với cơ chế dự phòng 2 tầng:
    - Tầng 1: Cloudflare Quick Tunnel (trycloudflare.com)
    - Tầng 2 (Dự phòng tự động khi Cloudflare lỗi / 429): SSH Tunnel qua localhost.run (lhr.life)
    Trả về: (tunnel_url, provider_name, subprocess.Popen)
    """
    stop_online_tunnel(base_dir)
    creation_flags = (
        (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS)
        if (os.name == "nt" and detached)
        else (subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
    )

    # Tầng 1: Cloudflare Tunnel (Thử tối đa 2 lần, chờ 5s nếu gặp giới hạn 429 tạm thời)
    cf_exe = _ensure_cloudflared(base_dir)
    if cf_exe and os.path.exists(cf_exe):
        cf_log = os.path.join(base_dir, "cloudflared.log")
        for attempt in range(2):
            if attempt > 0:
                time.sleep(5)
            log_f = open(cf_log, "w", encoding="utf-8", errors="ignore")
            cf_proc = subprocess.Popen(
                [cf_exe, "tunnel", "--protocol", "http2", "--url", f"http://127.0.0.1:{port}"],
                stdout=log_f,
                stderr=subprocess.STDOUT,
                cwd=base_dir,
                creationflags=creation_flags
            )
            log_f.close()

            rate_limited = False
            found_url = ""
            for _ in range(36):
                time.sleep(0.5)
                if cf_proc.poll() is not None:
                    break
                try:
                    with open(cf_log, "r", encoding="utf-8", errors="ignore") as rf:
                        txt = rf.read()
                    if not found_url:
                        m = re.search(r"(https://[a-zA-Z0-9\-]+\.trycloudflare\.com)", txt)
                        if m:
                            found_url = m.group(1)
                    if found_url and "Registered tunnel connection" in txt:
                        _wait_tunnel_reachable(found_url, max_wait_sec=18.0, initial_delay=3.5)
                        if cf_proc.poll() is None:
                            _save_tunnel_artifacts(base_dir, found_url, cf_proc.pid, "Cloudflare Tunnel")
                            return found_url, "Cloudflare Tunnel", cf_proc
                    if "status 429" in txt or "Tunnelstore request failed" in txt:
                        rate_limited = True
                        break
                except Exception:
                    pass
            if found_url and not rate_limited and cf_proc.poll() is None:
                _wait_tunnel_reachable(found_url, max_wait_sec=14.0, initial_delay=3.0)
                if cf_proc.poll() is None:
                    _save_tunnel_artifacts(base_dir, found_url, cf_proc.pid, "Cloudflare Tunnel")
                    return found_url, "Cloudflare Tunnel", cf_proc
            try:
                cf_proc.terminate()
            except Exception:
                pass
            if not rate_limited:
                break

    # Tầng 2: SSH Tunnel dự phòng qua localhost.run (dùng OpenSSH có sẵn của Windows)
    ssh_log = os.path.join(base_dir, "tunnel_ssh.log")
    ssh_f = open(ssh_log, "w", encoding="utf-8", errors="ignore")
    ssh_proc = subprocess.Popen(
        [
            "ssh", "-T",
            "-o", "StrictHostKeyChecking=no",
            "-o", "ConnectTimeout=10",
            "-o", "ServerAliveInterval=30",
            "-R", f"80:127.0.0.1:{port}",
            "nokey@localhost.run"
        ],
        stdin=subprocess.DEVNULL,
        stdout=ssh_f,
        stderr=subprocess.STDOUT,
        cwd=base_dir,
        creationflags=creation_flags
    )
    ssh_f.close()

    for _ in range(30):
        time.sleep(0.5)
        if ssh_proc.poll() is not None:
            break
        try:
            with open(ssh_log, "r", encoding="utf-8", errors="ignore") as rf:
                txt = rf.read()
            matches = re.findall(r"(https://[a-zA-Z0-9\-\.]+\.lhr\.life)", txt)
            if matches:
                url = matches[-1].strip()
                _wait_tunnel_reachable(url, max_wait_sec=10.0, initial_delay=2.0)
                if ssh_proc.poll() is None:
                    # Kiểm tra lại lần cuối xem localhost.run có vừa xoay sang domain mới không
                    with open(ssh_log, "r", encoding="utf-8", errors="ignore") as rf2:
                        latest_matches = re.findall(r"(https://[a-zA-Z0-9\-\.]+\.lhr\.life)", rf2.read())
                    if latest_matches:
                        url = latest_matches[-1].strip()
                    _save_tunnel_artifacts(base_dir, url, ssh_proc.pid, "Localhost.run Tunnel")
                    return url, "Localhost.run Tunnel", ssh_proc
        except Exception:
            pass

    try:
        ssh_proc.terminate()
    except Exception:
        pass
    return "", "", None
