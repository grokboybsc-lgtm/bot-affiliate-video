import os
import shutil
import imageio_ffmpeg

# Đường dẫn thư mục gốc dự án
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Đường dẫn thực thi FFmpeg (tự động tương thích cả Windows và Linux / Streamlit Cloud)
sys_ffmpeg = shutil.which("ffmpeg")
if sys_ffmpeg:
    FFMPEG_PATH = sys_ffmpeg
else:
    try:
        FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        FFMPEG_PATH = "ffmpeg"

# Cấu hình video chuẩn TikTok / Facebook Reels (Dọc 9:16)
VIDEO_CONFIG = {
    "width": 1080,
    "height": 1920,
    "fps": 30,
    "font_name": "Arial",  # Font có sẵn trên Windows, hỗ trợ tiếng Việt
    "font_size": 18,
    "primary_color": "&H00FFFFFF",  # Trắng
    "outline_color": "&H00000000",  # Đen
    "highlight_color": "&H0000FFFF" # Vàng nổi bật
}

# Cấu hình giọng đọc Edge-TTS tiếng Việt (Miễn phí)
VOICES = {
    "nu_hoaimy": "vi-VN-HoaiMyNeural",   # Nữ - tự nhiên, cuốn hút
    "nam_namminh": "vi-VN-NamMinhNeural" # Nam - chắc chắn, đáng tin cậy
}

DEFAULT_VOICE = VOICES["nu_hoaimy"]

# Thư mục lưu trữ
DIRS = {
    "output": os.path.join(BASE_DIR, "output"),
    "assets": os.path.join(BASE_DIR, "assets"),
    "characters": os.path.join(BASE_DIR, "assets", "characters"),
    "music": os.path.join(BASE_DIR, "assets", "music"),
    "temp": os.path.join(BASE_DIR, "temp")
}

for d in DIRS.values():
    os.makedirs(d, exist_ok=True)
