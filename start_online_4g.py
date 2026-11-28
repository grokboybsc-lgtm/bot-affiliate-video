import os
import sys
import time
import re
import socket
import subprocess

def is_port_in_use(port: int = 8501) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('127.0.0.1', port)) == 0

def copy_to_clipboard(text: str):
    try:
        subprocess.run(['clip'], input=text.encode('utf-8'), check=True)
    except Exception:
        pass

def main():
    os.system('cls' if os.name == 'nt' else 'clear')
    base_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(base_dir)

    print("=" * 72)
    print("      🌐 KHỞI ĐỘNG HỆ THỐNG TRUY CẬP TỪ XA CHO BOT (DÙNG 4G / WI-FI NGOÀI)")
    print("=" * 72)

    # 1. Kiểm tra Streamlit server
    if not is_port_in_use(8501):
        print("⏳ Đang khởi động Streamlit server trên cổng 8501...")
        subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", "app.py", "--server.port", "8501", "--server.headless", "true"],
            cwd=base_dir,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0
        )
        for _ in range(15):
            time.sleep(1)
            if is_port_in_use(8501):
                break
        print("✅ Streamlit server đã sẵn sàng!")
    else:
        print("✅ Streamlit server đang chạy sẵn sàng trên cổng 8501.")

    # 2. Kiểm tra file cloudflared.exe
    cloudflared_exe = os.path.join(base_dir, "cloudflared.exe")
    if not os.path.exists(cloudflared_exe):
        print("⏳ Đang tải công cụ Cloudflare Tunnel bảo mật...")
        import urllib.request
        cf_url = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
        urllib.request.urlretrieve(cf_url, cloudflared_exe)
        print("✅ Đã tải xong Cloudflare Tunnel!")

    # 3. Khởi động Cloudflare Tunnel
    print("🚀 Đang thiết lập đường hầm bảo mật toàn cầu Cloudflare...")
    cf_proc = subprocess.Popen(
        [cloudflared_exe, "tunnel", "--url", "http://localhost:8501"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding='utf-8',
        errors='ignore'
    )

    tunnel_url = None
    start_t = time.time()
    while time.time() - start_t < 25:
        line = cf_proc.stdout.readline()
        if not line:
            time.sleep(0.1)
            continue
        m = re.search(r'(https://[a-zA-Z0-9\-]+\.trycloudflare\.com)', line)
        if m:
            tunnel_url = m.group(1)
            break

    if not tunnel_url:
        print("❌ Không thể lấy đường link online. Vui lòng kiểm tra kết nối internet.")
        return

    # Tự động copy link vào Clipboard của máy tính
    copy_to_clipboard(tunnel_url)

    # 4. Hiển thị thông tin và mã QR
    os.system('cls' if os.name == 'nt' else 'clear')
    print("=" * 72)
    print("      🎉 ĐÃ BẬT LINK ONLINE THÀNH CÔNG! BẠN CÓ THỂ DÙNG 4G Ở BẤT CỨ ĐÂU")
    print("=" * 72)
    print(f"\n👉 LINK TRUY CẬP (ĐÃ TỰ ĐỘNG COPY VÀO BỘ NHỚ TẠM CỦA BẠN):")
    print(f"   \033[1;32m{tunnel_url}\033[0m")
    print("\n💡 Bạn có thể dán link này vào Zalo / Messenger gửi sang điện thoại.")
    print("📷 HOẶC MỞ CAMERA ĐIỆN THOẠI QUÉT TRỰC TIẾP MÃ QR NÀY ĐỂ MỞ BOT:")
    print("-" * 72)

    try:
        import qrcode
        qr = qrcode.QRCode(border=1)
        qr.add_data(tunnel_url)
        qr.print_ascii(invert=True)
    except Exception:
        pass

    print("-" * 72)
    print("✨ TẤT CẢ CÁC TÍNH NĂNG HOẠT ĐỘNG HOÀN TOÀN:")
    print("   • Bấm 'Tạo video Muse.ai' trên điện thoại -> Máy tính ở nhà tự mở Chrome tạo video.")
    print("   • Đăng Reels lên Facebook, đăng video lên TikTok trực tiếp từ điện thoại.")
    print("=" * 72)
    print("⚠️  LƯU Ý: HÃY GIỮ CỬA SỔ NÀY MỞ KHI BẠN RA NGOÀI ĐỂ ĐIỀU KHIỂN BOT TỪ XA.")
    print("   (Nhấn Ctrl + C trên bàn phím nếu muốn tắt kết nối online)")
    print("=" * 72)

    # Giữ tiến trình chạy
    try:
        cf_proc.wait()
    except KeyboardInterrupt:
        print("\n🛑 Đang đóng kết nối online...")
        cf_proc.terminate()
        print("✅ Đã tắt đường hầm online.")

if __name__ == "__main__":
    main()
