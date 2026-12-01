import os
import sys
import time
import re
import socket
import threading
import subprocess

APP_PORT = 8505

def is_port_in_use(port: int = APP_PORT) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1.0)
        return s.connect_ex(('127.0.0.1', port)) == 0

def get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def copy_to_clipboard(text: str):
    try:
        subprocess.run(['clip'], input=text.encode('utf-8'), check=True)
    except Exception:
        pass

def drain_cloudflared_stdout(proc, log_file_path):
    """Liên tục đọc stdout/stderr của cloudflared để tránh tràn buffer pipe trên Windows"""
    try:
        with open(log_file_path, "a", encoding="utf-8") as f:
            for line in iter(proc.stdout.readline, ''):
                if not line:
                    break
                f.write(line)
                f.flush()
    except Exception:
        pass

def main():
    os.system('cls' if os.name == 'nt' else 'clear')
    base_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(base_dir)

    print("=" * 72)
    print("      🌐 KHỞI ĐỘNG HỆ THỐNG TRUY CẬP TỪ XA CHO BOT (DÙNG 4G / WI-FI)")
    print("=" * 72)

    # 1. Kiểm tra và khởi động Streamlit server nếu chưa chạy
    if not is_port_in_use(APP_PORT):
        print(f"⏳ Đang khởi động Streamlit server trên cổng {APP_PORT}...")
        subprocess.Popen(
            [
                sys.executable, "-m", "streamlit", "run", "app.py",
                "--server.port", str(APP_PORT),
                "--server.headless", "true",
                "--server.enableCORS", "false",
                "--server.enableXsrfProtection", "false",
                "--server.address", "0.0.0.0",
                "--server.websocketPingInterval", "10"
            ],
            cwd=base_dir,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0
        )
        for _ in range(15):
            time.sleep(1)
            if is_port_in_use(APP_PORT):
                break
        print("✅ Streamlit server đã sẵn sàng!")
    else:
        print(f"✅ Streamlit server đang chạy sẵn sàng trên cổng {APP_PORT}.")

    # 2. Kiểm tra file cloudflared.exe
    cloudflared_exe = os.path.join(base_dir, "cloudflared.exe")
    if not os.path.exists(cloudflared_exe):
        print("⏳ Đang tải công cụ Cloudflare Tunnel bảo mật...")
        import urllib.request
        cf_url = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
        urllib.request.urlretrieve(cf_url, cloudflared_exe)
        print("✅ Đã tải xong Cloudflare Tunnel!")

    # 3. Khởi động Cloudflare Tunnel
    # Tắt các tiến trình cloudflared cũ nếu có để tránh kẹt cổng hoặc treo pipe
    if os.name == 'nt':
        try:
            subprocess.run(["taskkill", "/F", "/IM", "cloudflared.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    print("🚀 Đang thiết lập đường hầm bảo mật Cloudflare...")
    cf_proc = subprocess.Popen(
        [cloudflared_exe, "tunnel", "--url", f"http://127.0.0.1:{APP_PORT}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding='utf-8',
        errors='ignore'
    )

    tunnel_url = None
    start_t = time.time()
    initial_lines = []
    while time.time() - start_t < 30:
        line = cf_proc.stdout.readline()
        if not line:
            time.sleep(0.1)
            continue
        initial_lines.append(line)
        m = re.search(r'(https://[a-zA-Z0-9\-]+\.trycloudflare\.com)', line)
        if m:
            tunnel_url = m.group(1)
            break

    if not tunnel_url:
        print("❌ Không thể lấy đường link online. Vui lòng kiểm tra kết nối internet.")
        return

    # Khởi chạy luồng đọc liên tục stdout của cloudflared để CHỐNG TREO PIPE BUFFER TRÊN WINDOWS
    log_file_path = os.path.join(base_dir, "cloudflared.log")
    with open(log_file_path, "w", encoding="utf-8") as f:
        f.writelines(initial_lines)
    drain_thread = threading.Thread(target=drain_cloudflared_stdout, args=(cf_proc, log_file_path), daemon=True)
    drain_thread.start()

    # Lưu URL vào file để Studio nhận diện trạng thái online
    url_file_path = os.path.join(base_dir, "current_online_url.txt")
    try:
        with open(url_file_path, "w", encoding="utf-8") as f:
            f.write(tunnel_url.strip())
    except Exception:
        pass

    # Tự động copy link vào Clipboard của máy tính
    copy_to_clipboard(tunnel_url)

    # 4. Tạo file ảnh QR Code chất lượng cao và tự động mở lên màn hình
    local_ip = get_local_ip()
    wifi_url = f"http://{local_ip}:{APP_PORT}"
    qr_img_path = os.path.join(base_dir, "qr_code_online.png")

    try:
        import qrcode
        qr_img = qrcode.make(tunnel_url)
        qr_img.save(qr_img_path)
        # Mở ảnh QR trực tiếp để người dùng quét camera siêu nhạy, không sợ font CMD bị méo
        if os.name == 'nt':
            try:
                os.startfile(qr_img_path)
            except Exception:
                pass
    except Exception:
        pass

    # 5. Hiển thị thông tin
    os.system('cls' if os.name == 'nt' else 'clear')
    print("=" * 72)
    print("      🎉 KẾT NỐI ONLINE THÀNH CÔNG! BẠN CÓ THỂ ĐIỀU KHIỂN TỪ ĐIỆN THOẠI")
    print("=" * 72)
    print(f"\n1️⃣ 👉 LINK DÙNG 4G / NGOÀI ĐƯỜNG (MỚI TẠO CHO PHIÊN NÀY):")
    print(f"   \033[1;32m{tunnel_url}\033[0m")
    print("\n   ⚠️  LƯU Ý: Không dùng lại link của ngày hôm qua vì link 4G Cloudflare")
    print("      tự động cấp mới mỗi lần khởi động để đảm bảo an toàn bảo mật!")
    print("\n   📷 ĐÃ TỰ ĐỘNG BẬT ẢNH MÃ QR TRÊN MÀN HÌNH MÁY TÍNH (qr_code_online.png).")
    print("   👉 Bạn chỉ cần đưa camera điện thoại hoặc Zalo lên quét ảnh là mở ngay!")

    print(f"\n2️⃣ 📶 NẾU BẠN Ở NHÀ VÀ DÙNG CHUNG WI-FI (KHUYÊN DÙNG - CỰC NHANH, KHÔNG BAO GIỜ RỚT):")
    print(f"   \033[1;36m{wifi_url}\033[0m")
    print("   👉 Link Wi-Fi này CỐ ĐỊNH VĨNH VIỄN, tải video nhanh gấp 10 lần 4G!")

    print("\n" + "-" * 72)
    print("📷 MÃ QR DỰ PHÒNG TRONG TERMINAL:")
    try:
        import qrcode
        qr = qrcode.QRCode(border=1)
        qr.add_data(tunnel_url)
        qr.print_ascii(invert=True)
    except Exception:
        pass

    print("-" * 72)
    print("✨ TÍNH NĂNG HOẠT ĐỘNG HOÀN TOÀN:")
    print("   • Dán link Shopee / TikTok Shop trên điện thoại -> Tự lấy tên & bộ 4-5 ảnh.")
    print("   • Bấm 'Tạo video Muse.ai' trên điện thoại -> Máy tính tự động mở Chrome tạo video.")
    print("   • Đăng Reels lên Facebook, đăng video lên TikTok trực tiếp từ điện thoại.")
    print("=" * 72)
    print("⚠️  LƯU Ý: HÃY GIỮ CỬA SỔ NÀY MỞ KHI DÙNG ĐIỆN THOẠI.")
    print("   (Nhấn Ctrl + C trên bàn phím nếu muốn tắt kết nối online)")
    print("=" * 72)

    # Giữ tiến trình chạy
    try:
        cf_proc.wait()
    except KeyboardInterrupt:
        print("\n🛑 Đang đóng kết nối online...")
        cf_proc.terminate()
        try:
            if os.path.exists(url_file_path):
                os.remove(url_file_path)
        except Exception:
            pass
        print("✅ Đã tắt đường hầm online.")

if __name__ == "__main__":
    main()
