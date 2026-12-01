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


def _is_pid_alive(pid: int) -> bool:
    """Kiểm tra tiến trình theo PID có đang còn chạy không."""
    if not pid or pid <= 0:
        return False
    try:
        if os.name == "nt":
            res = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                capture_output=True, text=True, timeout=3
            )
            return str(pid) in (res.stdout or "")
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def is_tunnel_running(base_dir: str) -> bool:
    """Kiểm tra xem đường hầm 4G hiện tại có đang thực sự hoạt động hay không."""
    pid_file = os.path.join(base_dir, "tunnel_pid.txt")
    if os.path.exists(pid_file):
        try:
            with open(pid_file, "r", encoding="utf-8") as f:
                pid = int(f.read().strip())
            if _is_pid_alive(pid):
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
    """Tắt mọi đường hầm 4G đang chạy và dọn sạch file link cũ."""
    pid_file = os.path.join(base_dir, "tunnel_pid.txt")
    if os.path.exists(pid_file):
        try:
            with open(pid_file, "r", encoding="utf-8") as f:
                pid = int(f.read().strip())
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/PID", str(pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                os.kill(pid, 15)
        except Exception:
            pass
        try:
            os.remove(pid_file)
        except Exception:
            pass

    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/IM", "cloudflared.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

    url_file = os.path.join(base_dir, "current_online_url.txt")
    if os.path.exists(url_file):
        try:
            os.remove(url_file)
        except Exception:
            pass


def get_live_tunnel_url(base_dir: str) -> str:
    """Lấy đường link 4G đang sống; tự động xóa nếu đường hầm đã tắt."""
    url_file = os.path.join(base_dir, "current_online_url.txt")
    if not is_tunnel_running(base_dir):
        if os.path.exists(url_file):
            try:
                os.remove(url_file)
            except Exception:
                pass
        return ""
    if os.path.exists(url_file):
        try:
            with open(url_file, "r", encoding="utf-8") as f:
                return f.read().strip()
        except Exception:
            return ""
    return ""


def _save_tunnel_artifacts(base_dir: str, url: str, pid: int):
    """Lưu URL, PID và ảnh mã QR cho đường hầm 4G đang chạy."""
    with open(os.path.join(base_dir, "current_online_url.txt"), "w", encoding="utf-8") as wf:
        wf.write(url.strip())
    with open(os.path.join(base_dir, "tunnel_pid.txt"), "w", encoding="utf-8") as pf:
        pf.write(str(pid))
    try:
        import qrcode
        qrcode.make(url.strip()).save(os.path.join(base_dir, "qr_code_online.png"))
    except Exception:
        pass


def start_online_tunnel(
    base_dir: str,
    port: int = APP_PORT,
    detached: bool = True
) -> tuple[str, str, object]:
    """
    Khởi động đường hầm 4G với cơ chế dự phòng 2 tầng:
    - Tầng 1: Cloudflare Quick Tunnel (trycloudflare.com)
    - Tầng 2 (Dự phòng tự động khi Cloudflare báo lỗi 429): SSH Tunnel qua localhost.run (lhr.life)
    Trả về: (tunnel_url, provider_name, subprocess.Popen)
    """
    stop_online_tunnel(base_dir)
    creation_flags = (
        (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS)
        if (os.name == "nt" and detached)
        else (subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
    )

    # Tầng 1: Cloudflare Tunnel (Thử tối đa 2 lần, chờ 4s nếu gặp giới hạn 429 tạm thời)
    cf_exe = os.path.join(base_dir, "cloudflared.exe")
    if os.path.exists(cf_exe):
        cf_log = os.path.join(base_dir, "cloudflared.log")
        for attempt in range(2):
            if attempt > 0:
                time.sleep(4)
            log_f = open(cf_log, "w", encoding="utf-8", errors="ignore")
            cf_proc = subprocess.Popen(
                [cf_exe, "tunnel", "--protocol", "http2", "--url", f"http://127.0.0.1:{port}"],
                stdout=log_f,
                stderr=subprocess.STDOUT,
                cwd=base_dir,
                creationflags=creation_flags
            )
            rate_limited = False
            found_url = ""
            for _ in range(36):
                time.sleep(0.5)
                try:
                    with open(cf_log, "r", encoding="utf-8", errors="ignore") as rf:
                        txt = rf.read()
                    if not found_url:
                        m = re.search(r"(https://[a-zA-Z0-9\-]+\.trycloudflare\.com)", txt)
                        if m:
                            found_url = m.group(1)
                    if found_url and "Registered tunnel connection" in txt:
                        time.sleep(2.0)
                        _save_tunnel_artifacts(base_dir, found_url, cf_proc.pid)
                        return found_url, "Cloudflare Tunnel", cf_proc
                    if "status 429" in txt or "Tunnelstore request failed" in txt:
                        rate_limited = True
                        break
                except Exception:
                    pass
            if found_url and not rate_limited:
                _save_tunnel_artifacts(base_dir, found_url, cf_proc.pid)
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
    for _ in range(30):
        time.sleep(0.5)
        try:
            with open(ssh_log, "r", encoding="utf-8", errors="ignore") as rf:
                txt = rf.read()
            m = re.search(r"(https://[a-zA-Z0-9\-\.]+\.lhr\.life)", txt)
            if m:
                url = m.group(1)
                _save_tunnel_artifacts(base_dir, url, ssh_proc.pid)
                return url, "Localhost.run Tunnel", ssh_proc
        except Exception:
            pass

    try:
        ssh_proc.terminate()
    except Exception:
        pass
    return "", "", None
