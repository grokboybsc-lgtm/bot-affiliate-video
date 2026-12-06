import os
import sys
import re
import subprocess
import yt_dlp

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import FFMPEG_PATH, VIDEO_CONFIG, DIRS

def get_video_duration(video_path: str) -> float:
    """Lấy thời lượng thực tế của file video bằng FFmpeg"""
    try:
        cmd = [FFMPEG_PATH, "-i", video_path]
        res = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True, errors="ignore")
        match = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", res.stderr)
        if match:
            h, m, s = match.groups()
            return int(h) * 3600 + int(m) * 60 + float(s)
    except Exception:
        pass
    return 5.0

def create_seamless_extended_video(video_path: str, target_duration: float, output_path: str) -> str:
    """
    Kéo dài video ngắn để khớp với thời lượng âm thanh một cách trơn tru, mượt mà:
    - Kỹ thuật Ping-Pong Boomerang: Chạy tới -> lùi êm ái -> chạy tới.
    - Triệt tiêu 100% hiện tượng nhảy giật khung hình (jump cut) khi lặp lại video.
    """
    vid_dur = get_video_duration(video_path)
    if vid_dur >= target_duration - 0.3:
        return video_path
        
    loop_count = int(target_duration / max(vid_dur * 2, 1.0)) + 2
    cmd = [
        FFMPEG_PATH, "-y",
        "-i", video_path,
        "-filter_complex",
        f"[0:v]split[fwd][rev_in];[rev_in]reverse[rev];[fwd][rev]concat=n=2:v=1:a=0,loop=loop={loop_count}:size=3000:start=0[v]",
        "-map", "[v]",
        "-c:v", "libx264",
        "-preset", "fast",
        "-t", f"{target_duration:.2f}",
        output_path
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, errors="ignore")
    if res.returncode == 0 and os.path.exists(output_path):
        return output_path
    return video_path

def download_video_from_url(url: str, output_path: str) -> str:
    """
    Tải video sạch không logo từ Douyin, TikTok, Facebook Reels, YouTube Shorts
    bằng thư viện yt-dlp.
    """
    ydl_opts = {
        'outtmpl': output_path,
        'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
        'quiet': True,
        'no_warnings': True,
        'merge_output_format': 'mp4'
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])
        
    if not os.path.exists(output_path):
        raise FileNotFoundError(f"Không thể tải video từ URL: {url}")
        
    print(f"[B-Roll] Đã tải video thành công: {output_path}")
    return output_path

def _video_has_audio(video_path: str) -> bool:
    """Kiểm tra file video đầu vào có luồng âm thanh hay không."""
    try:
        res = subprocess.run(
            [FFMPEG_PATH, "-i", video_path],
            stderr=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            text=True,
            errors="ignore",
        )
        return "Audio:" in (res.stderr or "")
    except Exception:
        return False


def render_broll_video(
    video_path: str,
    audio_path: str,
    subtitle_path: str,
    output_video_path: str,
    bgm_path: str = None,
    flip_horizontal: bool = False,
    framing_mode: str = "fit_black",
    keep_original_duration_and_audio: bool = False,
    allow_boomerang: bool = True,
) -> str:
    """
    Chuẩn hóa video gốc thành video Affiliate chuẩn TikTok (1080x1920):
    - Bảo toàn 100% khung hình gốc không bị cắt xén 2 bên (Framing mode: 'blur', 'fit_black' hoặc 'crop').
    - Nếu keep_original_duration_and_audio=True và video có sẵn âm thanh: giữ nguyên đúng thời lượng gốc (vd 15s) & tiếng nói khớp khẩu hình.
    - Ngược lại: thay bằng giọng đọc thuyết minh AI (chỉ dùng Ping-Pong Boomerang khi allow_boomerang=True).
    """
    from modules.video_engine import get_audio_duration

    use_native_audio = bool(keep_original_duration_and_audio and _video_has_audio(video_path))
    if use_native_audio or not audio_path or not os.path.exists(audio_path):
        duration = get_video_duration(video_path)
    else:
        duration = get_audio_duration(audio_path)
    width = VIDEO_CONFIG["width"]
    height = VIDEO_CONFIG["height"]
    fps = VIDEO_CONFIG["fps"]

    # 1. Xử lý phụ đề nếu có
    sub_filter_str = ""
    if subtitle_path and os.path.exists(subtitle_path):
        clean_sub_path = subtitle_path.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        sub_style = (
            "force_style='Fontname=Arial,FontSize=15,"
            "PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=3,Outline=2,"
            "Alignment=2,MarginV=140'"
        )
        sub_filter_str = f",subtitles='{clean_sub_path}':{sub_style}"

    # 2. Xây dựng bộ lọc khung hình theo chế độ người dùng chọn
    v_prefix = ""
    v_source = "[0:v]"
    if flip_horizontal:
        v_prefix = "[0:v]hflip[vflip];"
        v_source = "[vflip]"

    if framing_mode == "crop":
        # Phóng to tràn viền (sẽ xén 2 bên nếu video vuông hoặc ngang)
        video_v_filter = (
            f"{v_prefix}{v_source}scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},eq=saturation=1.12:contrast=1.05{sub_filter_str}[v]"
        )
    elif framing_mode == "fit_black":
        # Viền đen trên dưới, giữ nguyên 100% video gốc ở giữa
        video_v_filter = (
            f"{v_prefix}{v_source}scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black,eq=saturation=1.12:contrast=1.05{sub_filter_str}[v]"
        )
    else:
        # Mặc định: Nền mờ nghệ thuật (Chuẩn TikTok / CapCut - Đẹp nhất, giữ trọn 100% hình ảnh không bị cắt)
        video_v_filter = (
            f"{v_prefix}{v_source}scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},boxblur=25:5,eq=brightness=-0.08[bg];"
            f"{v_source}scale={width}:{height}:force_original_aspect_ratio=decrease[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,eq=saturation=1.12:contrast=1.05{sub_filter_str}[v]"
        )

    # 3. Nếu giữ nguyên thời lượng & tiếng gốc: không lặp, không tua ngược
    seamless_video = video_path
    if not use_native_audio and allow_boomerang:
        temp_seamless = os.path.join(os.path.dirname(output_video_path), f"seamless_{os.path.basename(video_path)}")
        try:
            seamless_video = create_seamless_extended_video(video_path, duration, temp_seamless)
        except Exception as ext_err:
            print(f"[B-Roll Engine] Cảnh báo tối ưu độ mượt video: {ext_err}")

    # 4. Khởi tạo lệnh FFmpeg
    has_bgm = bool(bgm_path and os.path.exists(bgm_path))
    has_tts_audio = bool(audio_path and os.path.exists(audio_path))
    if use_native_audio:
        cmd = [FFMPEG_PATH, "-y", "-i", seamless_video]
        if has_bgm:
            cmd.extend([
                "-i", bgm_path,
                "-filter_complex",
                f"{video_v_filter};[0:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.15[a1];[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.08[a2];[a1][a2]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[a]",
                "-map", "[v]",
                "-map", "[a]",
            ])
        else:
            cmd.extend([
                "-filter_complex",
                f"{video_v_filter};[0:a]aresample=44100,aformat=channel_layouts=stereo[a]",
                "-map", "[v]",
                "-map", "[a]",
            ])
    elif not has_tts_audio:
        cmd = [FFMPEG_PATH, "-y", "-i", seamless_video]
        if has_bgm:
            cmd.extend(["-i", bgm_path, "-filter_complex", f"{video_v_filter}", "-map", "[v]", "-map", "1:a"])
        else:
            cmd.extend(["-filter_complex", f"{video_v_filter}", "-map", "[v]", "-an"])
    else:
        cmd = [
            FFMPEG_PATH, "-y",
            "-stream_loop", "-1",
            "-i", seamless_video,
            "-i", audio_path
        ]
        if has_bgm:
            cmd.extend([
                "-i", bgm_path,
                "-filter_complex",
                f"{video_v_filter};[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.35[a1];[2:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.08[a2];[a1][a2]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[a]",
                "-map", "[v]",
                "-map", "[a]"
            ])
        else:
            cmd.extend([
                "-filter_complex",
                f"{video_v_filter};[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.35[a]",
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

    print(f"[B-Roll Engine] Đang xử lý video (Khung hình: {framing_mode}) và ghép giọng đọc ({duration:.1f}s)...")
    res = subprocess.run(cmd, capture_output=True, text=True, errors="ignore")
    
    # Dọn dẹp file trung gian nếu có
    if seamless_video != video_path and os.path.exists(seamless_video):
        try:
            os.remove(seamless_video)
        except Exception:
            pass

    if res.returncode != 0:
        raise RuntimeError(f"Lỗi khi xử lý video B-roll: {res.stderr[-400:]}")

    print(f"[B-Roll Engine] Xuất video thành công: {output_video_path}")
    return output_video_path
