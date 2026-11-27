import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import DIRS, DEFAULT_VOICE
from modules.script_generator import get_giadung_script_sentences
from modules.voice_engine import create_voice_and_srt
from modules.video_engine import render_vertical_video

def create_giadung_affiliate_video(product_data: dict, images: list[str]) -> str:
    """
    Quy trình tự động hóa 100% tạo video Affiliate đồ gia dụng:
    1. Sinh kịch bản chuẩn viral (Hook -> Product -> Features -> Benefits -> Price -> CTA)
    2. Tạo giọng đọc truyền cảm tự nhiên (Edge-TTS) và phụ đề chuẩn xác theo từng câu
    3. Dựng video dọc 9:16 (1080x1920) chuẩn TikTok/Facebook Reels với FFmpeg
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    slug = product_data.get("slug", "sp_giadung")
    
    print("\n" + "="*50)
    print(f"🎬 BẮT ĐẦU TỰ ĐỘNG TẠO VIDEO CHO KÊNH GIA DỤNG")
    print(f"📦 Sản phẩm: {product_data['product_name']}")
    print("="*50)
    
    # 1. Kịch bản
    print("\n[1/3] Đang sinh kịch bản...")
    sentences = get_giadung_script_sentences(product_data)
    for idx, s in enumerate(sentences):
        print(f"   {idx+1}. {s}")

    # 2. Giọng đọc & Phụ đề
    print("\n[2/3] Đang tổng hợp giọng đọc AI và phụ đề tự động...")
    audio_path = os.path.join(DIRS["temp"], f"voice_{slug}_{timestamp}.mp3")
    srt_path = os.path.join(DIRS["temp"], f"sub_{slug}_{timestamp}.srt")
    create_voice_and_srt(sentences, audio_path, srt_path, voice=DEFAULT_VOICE)

    # 3. Dựng video 1080x1920
    print("\n[3/3] Đang render video dọc 9:16 chuẩn TikTok / Reels...")
    output_video_path = os.path.join(DIRS["output"], f"video_{slug}_{timestamp}.mp4")
    bgm_path = os.path.join(DIRS["music"], "bgm_sample.mp3")
    if not os.path.exists(bgm_path):
        bgm_path = None

    render_vertical_video(
        image_paths=images,
        audio_path=audio_path,
        subtitle_path=srt_path,
        output_video_path=output_video_path,
        bgm_path=bgm_path
    )

    file_size_mb = os.path.getsize(output_video_path) / (1024 * 1024)
    print("\n" + "="*50)
    print("🎉 CHÚC MỪNG! VIDEO AFFILIATE ĐÃ HOÀN TẤT THÀNH CÔNG!")
    print(f"📁 Đường dẫn file: {output_video_path}")
    print(f"⚖️ Dung lượng: {file_size_mb:.2f} MB")
    print(f"📱 Định dạng: 1080x1920 (Dọc 9:16 chuẩn TikTok/Reels)")
    print("="*50 + "\n")
    return output_video_path

if __name__ == "__main__":
    product = {
        "slug": "may_hut_bui_mini",
        "product_name": "máy hút bụi cầm tay không dây mini",
        "feature": "lực hút lốc xoáy cực khỏe, pin sạc siêu trâu",
        "benefit": "dù người lớn hay trẻ nhỏ đều dùng được dễ dàng"
    }
    
    images = [
        os.path.join(DIRS["assets"], "giadung_sample", "slide_1.png"),
        os.path.join(DIRS["assets"], "giadung_sample", "slide_2.png"),
        os.path.join(DIRS["assets"], "giadung_sample", "slide_3.png")
    ]

    create_giadung_affiliate_video(product, images)
