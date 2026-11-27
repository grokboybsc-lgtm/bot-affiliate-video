import os
import sys
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import VIDEO_CONFIG, DIRS, FFMPEG_PATH
import subprocess

def create_product_slide(title: str, subtitle: str, highlight: str, badge: str, output_path: str, color_scheme: str = "blue"):
    """Tạo slide ảnh dọc 1080x1920 bắt mắt cho đồ gia dụng bằng Pillow"""
    width = VIDEO_CONFIG["width"]
    height = VIDEO_CONFIG["height"]
    
    # Tạo nền chuyển sắc hoặc màu tối sang trọng
    img = Image.new("RGB", (width, height), (20, 24, 33))
    draw = ImageDraw.Draw(img)
    
    # Vẽ các dải trang trí hiện đại
    if color_scheme == "blue":
        primary_color = (0, 168, 255)
        accent_color = (255, 204, 0)
    elif color_scheme == "orange":
        primary_color = (255, 107, 107)
        accent_color = (255, 230, 0)
    else:
        primary_color = (46, 213, 115)
        accent_color = (255, 255, 255)

    # Khung viền và khối trang trí
    draw.rectangle([40, 40, width - 40, height - 40], outline=(40, 50, 70), width=4)
    draw.rectangle([60, 60, width - 60, 180], fill=(28, 36, 52))
    
    # Font chữ (tự động tương thích cả Windows và Linux / Streamlit Cloud)
    def get_font(size: int):
        candidates = ["arial.ttf", "Arial.ttf", "DejaVuSans.ttf", "FreeSans.ttf", "LiberationSans-Regular.ttf"]
        for c in candidates:
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                continue
        return ImageFont.load_default()

    font_large = get_font(64)
    font_title = get_font(52)
    font_sub = get_font(38)
    font_badge = get_font(36)

    # Huy hiệu trên cùng
    draw.rounded_rectangle([width//2 - 220, 90, width//2 + 220, 150], radius=25, fill=primary_color)
    draw.text((width//2, 120), badge, fill=(255, 255, 255), font=font_badge, anchor="mm")
    
    # Khối nội dung trung tâm
    draw.rounded_rectangle([80, 280, width - 80, height - 350], radius=30, fill=(30, 38, 54), outline=primary_color, width=3)
    
    # Tiêu đề chính
    draw.text((width//2, 380), title, fill=(255, 255, 255), font=font_large, anchor="mm")
    
    # Điểm nhấn nổi bật
    draw.rounded_rectangle([120, 500, width - 120, 850], radius=20, fill=(20, 26, 38))
    draw.text((width//2, 600), highlight, fill=accent_color, font=font_title, anchor="mm")
    draw.text((width//2, 720), "GỌN NHẸ - TIỆN LỢI - HIỆN ĐẠI", fill=(180, 195, 210), font=font_sub, anchor="mm")
    
    # Nội dung mô tả / lợi ích
    draw.text((width//2, 1050), subtitle, fill=(240, 240, 240), font=font_sub, anchor="mm")
    
    # Khối CTA ở đáy
    draw.rounded_rectangle([100, height - 260, width - 100, height - 120], radius=35, fill=accent_color)
    draw.text((width//2, height - 190), "👉 XEM NGAY TẠI GIỎ HÀNG / BIO 👈", fill=(10, 10, 10), font=font_title, anchor="mm")
    
    img.save(output_path, quality=95)
    print(f"[Assets] Đã tạo slide: {output_path}")
    return output_path

def create_clean_background_slide(output_path: str, color_scheme: str = "blue") -> str:
    """Tạo phông nền dọc 1080x1920 hiện đại, tối giản, KHÔNG CHÈN BẤT KỲ CHỮ NÀO"""
    width = VIDEO_CONFIG["width"]
    height = VIDEO_CONFIG["height"]
    
    # Tạo nền màu tối sang trọng phong cách studio sản phẩm
    if color_scheme == "blue":
        bg_color = (18, 24, 38)
        border_color = (0, 168, 255)
    elif color_scheme == "orange":
        bg_color = (32, 22, 24)
        border_color = (255, 107, 107)
    else:
        bg_color = (20, 30, 24)
        border_color = (46, 213, 115)
        
    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)
    
    # Viền mềm thẩm mỹ không chứa bất kỳ văn bản nào
    draw.rectangle([30, 30, width - 30, height - 30], outline=border_color, width=2)
    draw.rectangle([50, 50, width - 50, height - 50], outline=(40, 50, 70), width=1)
    
    img.save(output_path, quality=95)
    return output_path

def generate_upbeat_bgm(output_bgm_path: str, duration: int = 40):
    """Tạo âm thanh nền thư giãn, êm dịu, không bản quyền (Royalty-free) Stereo 44.1kHz"""
    cmd = [
        FFMPEG_PATH, "-y",
        "-f", "lavfi",
        "-i", f"aevalsrc=0.015*sin(2*PI*261.63*t)+0.015*sin(2*PI*329.63*t)+0.015*sin(2*PI*392.00*t)+0.01*sin(2*PI*523.25*t):s=44100:d={duration}",
        "-af", "lowpass=f=500,volume=0.15",
        "-c:a", "libmp3lame",
        "-ar", "44100",
        "-ac", "2",
        "-b:a", "192k",
        output_bgm_path
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"[Assets] Đã chuẩn bị âm thanh nền: {output_bgm_path}")
    return output_bgm_path

if __name__ == "__main__":
    asset_dir = os.path.join(DIRS["assets"], "giadung_sample")
    os.makedirs(asset_dir, exist_ok=True)
    
    s1 = create_product_slide(
        title="ĐỪNG MUA MÁY ĐẮT TIỀN!",
        subtitle="Nếu Bạn Chưa Biết Đến Em Này",
        highlight="MÁY HÚT BỤI MINI\nKHÔNG DÂY THÔNG MINH",
        badge="GIA DỤNG HOT TREND",
        output_path=os.path.join(asset_dir, "slide_1.png"),
        color_scheme="orange"
    )
    
    s2 = create_product_slide(
        title="LỰC HÚT LỐC XOÁY",
        subtitle="Hút sạch bụi mịn, tóc rụng trong 30s\nPin trâu dùng liên tục nhiều ngày",
        highlight="CÔNG SUẤT 9000PA\nNHỎ GỌN TRONG LÒNG BÀN TAY",
        badge="TÍNH NĂNG ĐỘT PHÁ",
        output_path=os.path.join(asset_dir, "slide_2.png"),
        color_scheme="blue"
    )

    s3 = create_product_slide(
        title="DỌN DẸP NHÀN TÊNH",
        subtitle="Chỉ bằng vài cốc trà sữa\nBảo hành chính hãng 1 đổi 1",
        highlight="SĂN MÃ GIẢM GIÁ 50%\nDUY NHẤT HÔM NAY",
        badge="ƯU ĐÃI CÓ HẠN",
        output_path=os.path.join(asset_dir, "slide_3.png"),
        color_scheme="green"
    )

    bgm_path = os.path.join(DIRS["music"], "bgm_sample.mp3")
    generate_upbeat_bgm(bgm_path)
