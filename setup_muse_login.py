import os
import sys
import time
from playwright.sync_api import sync_playwright

def main():
    profile_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "muse_profile"))
    os.makedirs(profile_dir, exist_ok=True)
    chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    
    print("=" * 65)
    print("   THIẾT LẬP ĐĂNG NHẬP TỰ ĐỘNG MUSE.AI CHO BOT")
    print("=" * 65)
    print(f"📁 Thư mục lưu phiên đăng nhập: {profile_dir}")
    print("🚀 Đang mở trình duyệt Google Chrome...")
    print("👉 Hãy đăng nhập tài khoản Muse.ai của bạn trên cửa sổ Chrome vừa mở.")
    print("👉 Sau khi đăng nhập thành công vào trang thư viện, bạn hãy ĐÓNG Chrome lại.")
    print("=" * 65)

    with sync_playwright() as p:
        launch_args = {
            "user_data_dir": profile_dir,
            "headless": False,
            "args": [
                "--disable-blink-features=AutomationControlled",
                "--start-maximized"
            ]
        }
        if os.path.exists(chrome_exe):
            launch_args["executable_path"] = chrome_exe
        else:
            launch_args["channel"] = "chrome"

        context = p.chromium.launch_persistent_context(**launch_args)
        page = context.pages[0] if context.pages else context.new_page()
        
        try:
            page.goto("https://muse.ai/library/media?view=video", wait_until="commit", timeout=60000)
        except Exception as e:
            print(f"Đang kết nối đến trang: {e}")

        print("\n⏳ Trình duyệt đã mở. Đang chờ bạn đăng nhập...")
        print("💡 Khi bạn đăng nhập xong, bạn chỉ cần đóng cửa sổ trình duyệt Chrome lại là hoàn tất!\n")
        
        try:
            while True:
                time.sleep(1)
                # Khi người dùng đóng hết các tab hoặc cửa sổ Chrome
                if len(context.pages) == 0:
                    break
        except KeyboardInterrupt:
            pass
        except Exception:
            pass
        finally:
            try:
                context.close()
            except Exception:
                pass
            # Đảm bảo giải phóng hoàn toàn tiến trình Chrome để không bị khóa file lock
            try:
                import subprocess
                subprocess.run(["taskkill", "/F", "/IM", "chrome.exe", "/T"], capture_output=True, timeout=5)
            except Exception:
                pass
            
    print("=" * 65)
    print("🎉 TUYỆT VỜI! Phiên đăng nhập Muse.ai đã được lưu an toàn.")
    print("Bây giờ bạn có thể dùng Web Studio để tự động tạo video rồi!")
    print("=" * 65)

if __name__ == "__main__":
    main()
