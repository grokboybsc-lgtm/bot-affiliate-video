import os
import sys
import time
import subprocess

from modules.tunnel_manager import (
    APP_PORT,
    get_lan_ip,
    is_port_in_use,
    start_online_tunnel,
    stop_online_tunnel
)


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

    # 2. Tải cloudflared.exe nếu chưa có
    cloudflared_exe = os.path.join(base_dir, "cloudflared.exe")
    if not os.path.exists(cloudflared_exe):
        print("⏳ Đang tải công cụ Cloudflare Tunnel bảo mật...")
        try:
            import urllib.request
            cf_url = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
            urllib.request.urlretrieve(cf_url, cloudflared_exe)
            print("✅ Đã tải xong Cloudflare Tunnel!")
        except Exception:
            print("⚠️ Không tải được cloudflared.exe, sẽ dùng đường hầm dự phòng SSH.")

    # 3. Khởi động đường hầm online (Tự động chuyển sang SSH localhost.run nếu Cloudflare 429)
    print("🚀 Đang thiết lập đường hầm bảo mật (Cloudflare / SSH dự phòng)...")
    tunnel_url, provider_name, tunnel_proc = start_online_tunnel(base_dir, port=APP_PORT, detached=False)

    if not tunnel_url or tunnel_proc is None:
        print("❌ Không thể lấy đường link online. Vui lòng kiểm tra kết nối internet.")
        return

    copy_to_clipboard(tunnel_url)
    local_ip = get_lan_ip()
    wifi_url = f"http://{local_ip}:{APP_PORT}"
    qr_img_path = os.path.join(base_dir, "qr_code_online.png")
    if os.path.exists(qr_img_path) and os.name == 'nt':
        try:
            os.startfile(qr_img_path)
        except Exception:
            pass

    os.system('cls' if os.name == 'nt' else 'clear')
    print("=" * 72)
    print("      🎉 KẾT NỐI ONLINE THÀNH CÔNG! BẠN CÓ THỂ ĐIỀU KHIỂN TỪ ĐIỆN THOẠI")
    print("=" * 72)
    print(f"\n1️⃣ 👉 LINK DÙNG 4G / NGOÀI ĐƯỜNG ({provider_name} - ĐÃ COPY):")
    print(f"   \033[1;32m{tunnel_url}\033[0m")
    print("\n   📷 ĐÃ TỰ ĐỘNG BẬT ẢNH MÃ QR TRÊN MÀN HÌNH MÁY TÍNH (qr_code_online.png).")
    print("   👉 Bạn chỉ cần đưa camera điện thoại hoặc Zalo lên quét ảnh là mở ngay!")

    print(f"\n2️⃣ 📶 NẾU BẠN Ở NHÀ VÀ DÙNG CHUNG WI-FI (KHUYÊN DÙNG - CỰC NHANH, KHÔNG BAO GIỜ RỚT):")
    print(f"   \033[1;36m{wifi_url}\033[0m")
    print("   👉 Tải video nhanh gấp 10 lần 4G!")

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
    print("⚠️  LƯU Ý: HÃY GIỮ CỬA SỔ NÀY MỞ KHI DÙNG ĐIỆN THOẠI.")
    print("   (Nhấn Ctrl + C trên bàn phím nếu muốn tắt kết nối online)")
    print("=" * 72)

    try:
        tunnel_proc.wait()
    except KeyboardInterrupt:
        print("\n🛑 Đang đóng kết nối online...")
    finally:
        stop_online_tunnel(base_dir)
        print("✅ Đã tắt đường hầm online.")


if __name__ == "__main__":
    main()
