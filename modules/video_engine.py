import os
import sys
import subprocess
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import FFMPEG_PATH, VIDEO_CONFIG, DIRS

def get_audio_duration(audio_path: str) -> float:
    """Lấy thời lượng chính xác của file âm thanh bằng FFmpeg"""
    cmd = [
        FFMPEG_PATH,
        "-i", audio_path,
        "-hide_banner"
    ]
    res = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="ignore")
    # Tìm kiếm chuỗi "Duration: 00:00:15.34"
    for line in res.stderr.splitlines():
        if "Duration:" in line:
            parts = line.split("Duration:")[1].split(",")[0].strip().split(":")
            hours = float(parts[0])
            minutes = float(parts[1])
            seconds = float(parts[2])
            return hours * 3600 + minutes * 60 + seconds
    return 15.0 # Mặc định nếu không đọc được

def render_vertical_video(
    image_paths: list[str],
    audio_path: str,
    subtitle_path: str = None,
    output_video_path: str = "",
    bgm_path: str = None
) -> str:
    """
    Dựng video dọc 9:16 (1080x1920) chuẩn TikTok/Facebook Reels bằng FFmpeg:
    - Ghép chuỗi hình ảnh sản phẩm với tỷ lệ chuẩn dọc.
    - Lồng giọng đọc thuyết minh tiếng Việt.
    - Lồng nhạc nền nhẹ nhàng (nếu có).
    - Khắc phụ đề tự động (Subtitles) nổi bật (nếu subtitle_path được cung cấp).
    """
    duration = get_audio_duration(audio_path)
    num_images = len(image_paths)
    if num_images == 0:
        raise ValueError("Cần ít nhất 1 hình ảnh sản phẩm để dựng video!")
        
    duration_per_image = duration / num_images
    width = VIDEO_CONFIG["width"]
    height = VIDEO_CONFIG["height"]
    fps = VIDEO_CONFIG["fps"]

    # Tạo file danh sách ảnh đầu vào cho FFmpeg concat
    concat_list_path = os.path.join(DIRS["temp"], "inputs.txt")
    with open(concat_list_path, "w", encoding="utf-8") as f:
        for img in image_paths:
            # Luôn dùng đường dẫn tuyệt đối chuẩn hóa cho FFmpeg concat
            escaped_img = os.path.abspath(img).replace("\\", "/")
            f.write(f"file '{escaped_img}'\n")
            f.write(f"duration {duration_per_image:.2f}\n")
        # Dòng cuối cùng lặp lại ảnh cuối để FFmpeg không bị ngắt sớm
        escaped_last = os.path.abspath(image_paths[-1]).replace("\\", "/")
        f.write(f"file '{escaped_last}'\n")

    # Bộ lọc video: Scale ảnh cho vừa tỷ lệ 1080x1920 có padding đen
    filter_elements = [
        f"scale={width}:{height}:force_original_aspect_ratio=decrease",
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black",
        "format=yuv420p"
    ]
    
    # Chỉ chèn phụ đề nếu subtitle_path hợp lệ và file tồn tại
    if subtitle_path and os.path.exists(subtitle_path):
        clean_sub_path = subtitle_path.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        sub_style = (
            "force_style='Fontname=Arial,FontSize=15,"
            "PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=3,Outline=2,"
            "Alignment=2,MarginV=140'"
        )
        filter_elements.append(f"subtitles='{clean_sub_path}':{sub_style}")

    video_filter = ",".join(filter_elements)

    # Lệnh FFmpeg
    cmd = [
        FFMPEG_PATH, "-y",
        "-f", "concat", "-safe", "0", "-i", concat_list_path,
        "-i", audio_path
    ]

    if bgm_path and os.path.exists(bgm_path):
        # Trộn giọng đọc thuyết minh nổi bật (volume 1.35) và nhạc nền êm dịu (volume 0.08)
        # Chuẩn hóa Stereo 44.1kHz cho cả 2 luồng trước khi amix để tránh lỗi lệch sample rate trên TikTok / YouTube
        cmd.extend([
            "-i", bgm_path,
            "-filter_complex",
            f"[0:v]{video_filter}[v];[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.35[a1];[2:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.08[a2];[a1][a2]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[a]",
            "-map", "[v]",
            "-map", "[a]"
        ])
    else:
        # Xuất giọng đọc AI Stereo 44.1kHz trong trẻo, không nhạc nền để tự do ghép nhạc trend TikTok/YouTube
        cmd.extend([
            "-filter_complex",
            f"[0:v]{video_filter}[v];[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.35[a]",
            "-map", "[v]",
            "-map", "[a]"
        ])

    cmd.extend([
        "-c:v", "libx264",
        "-preset", "fast",
        "-pix_fmt", "yuv420p",
        "-r", str(fps),
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "44100",
        "-ac", "2",
        "-movflags", "+faststart",
        "-t", f"{duration:.2f}",
        output_video_path
    ])

    print(f"[VideoEngine] Đang dựng video {width}x{height} với FFmpeg...")
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    if result.returncode != 0:
        print(f"[VideoEngine] Lỗi FFmpeg chi tiết:\n{result.stderr}")
        raise RuntimeError(f"Lỗi khi render video: {result.stderr[-500:]}")

    print(f"[VideoEngine] Video đã xuất thành công: {output_video_path}")
    return output_video_path
