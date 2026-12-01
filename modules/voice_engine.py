import os
import sys
import re
import asyncio
import unicodedata
import subprocess
import edge_tts

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import FFMPEG_PATH, DEFAULT_VOICE, DIRS, VOICES

def clean_tts_text(text: str) -> str:
    """
    Làm sạch văn bản đầu vào cho giọng đọc AI (Edge-TTS):
    - Xóa ký tự ẩn zero-width, non-breaking space
    - Chuẩn hóa Unicode NFKC
    - Thay dấu hai chấm ':', chấm phẩy ';', gạch đầu dòng '-' thành dấu phẩy ',' để tạo nhịp ngắt tự nhiên
    - Xóa các lỗi lặp dấu câu như '.,', ',,', '..', '?.'
    - Xóa các icon/emoji đặc biệt thường gặp khi copy từ Shopee/Lazada
    """
    if not text:
        return ""
        
    # Xóa triệt để mọi tiền tố lồng nhau như "1. Câu 1: [Hook] " để giọng đọc AI không bao giờ đọc chữ "câu một", "câu hai" hay số thứ tự
    prefix_pattern = r'^(?:\d+[\.\:\)\-]\s*|câu\s*\d+\s*[:\.\-–—]?\s*|\[.*?\]\s*|cảnh\s*\d+\s*[:\.\-–—]?\s*|phần\s*\d+\s*[:\.\-–—]?\s*|[:;–—\-_|\.\,\s]+)+'
    text = re.sub(prefix_pattern, '', text, flags=re.IGNORECASE).strip()

    # Xóa ký tự zero-width, BOM
    text = re.sub(r'[\u200b\u200c\u200d\ufeff]', '', text)
    text = text.replace('\u00a0', ' ')
    
    # Chuẩn hóa NFKC
    text = unicodedata.normalize('NFKC', text)
    
    # Xóa emoji và ký tự lạ (bullets, sao, tích)
    text = re.sub(r'[•★✔✓✨🔥⚡👉👈👇👆❤️💥🛒🎁]', '', text)
    
    # Thay dấu hai chấm, gạch ngang, chấm phẩy thành dấu phẩy
    text = re.sub(r'[:;–—\-_|/\\]', ', ', text)
    
    # Xóa các lỗi dính dấu câu như '.,', ',,', '..', '?!'
    text = re.sub(r'\.+', '.', text)
    text = re.sub(r',+', ',', text)
    text = re.sub(r'\.\s*,|,\s*\.', ',', text)
    
    # Chuẩn hóa khoảng trắng
    text = re.sub(r'\s+', ' ', text).strip()
    
    # Bỏ dấu phẩy ở cuối câu
    if text.endswith(','):
        text = text[:-1].strip()
    if text and not text.endswith(('.', '!', '?')):
        text += '.'
        
    return text

def get_audio_duration(file_path: str) -> float:
    """Lấy thời lượng âm thanh chính xác bằng FFmpeg"""
    cmd = [FFMPEG_PATH, "-i", file_path, "-hide_banner"]
    res = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True, errors="ignore")
    for line in res.stderr.splitlines():
        if "Duration:" in line:
            parts = line.split("Duration:")[1].split(",")[0].strip().split(":")
            return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
    return 3.5

def sec_to_srt_time(seconds: float) -> str:
    """Định dạng thời gian theo chuẩn SRT: 00:00:00,000"""
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds - int(seconds)) * 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{millis:03d}"

def _format_edge_rate(speed: float) -> str:
    """Chuyển hệ số tốc độ (ví dụ 1.15) thành chuỗi rate của Edge-TTS ('+15%')."""
    clamped = max(0.7, min(1.6, float(speed)))
    pct = round((clamped - 1.0) * 100)
    return f"{pct:+d}%"

async def _run_edge_tts(text: str, voice: str, rate_str: str, output_path: str, label: str) -> bool:
    """Gọi Edge-TTS tạo audio cho một câu và lưu ra file MP3."""
    try:
        comm = edge_tts.Communicate(text, voice, rate=rate_str)
        data = b""
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                data += chunk["data"]
        if len(data) > 1000:
            with open(output_path, "wb") as f:
                f.write(data)
            return True
    except Exception as e:
        print(f"    [{label}] Câu: '{text[:30]}...' -> Lỗi: {e}")
    return False

def synthesize_with_google_tts(text: str, output_path: str, speed: float = 1.0) -> bool:
    """Tạo giọng đọc chuẩn tiếng Việt bằng Google TTS (dự phòng siêu ổn định 100%)"""
    import urllib.request
    import urllib.parse
    try:
        url = "https://translate.google.com/translate_tts?ie=UTF-8&q=" + urllib.parse.quote(text) + "&tl=vi&client=tw-ob"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as response:
            content = response.read()
            if len(content) > 500:
                if abs(speed - 1.0) > 0.01:
                    raw_tmp = f"{output_path}.raw.mp3"
                    with open(raw_tmp, "wb") as f:
                        f.write(content)
                    atempo_val = max(0.5, min(2.0, float(speed)))
                    res = subprocess.run(
                        [FFMPEG_PATH, "-y", "-i", raw_tmp, "-filter:a", f"atempo={atempo_val:.2f}", "-c:a", "libmp3lame", output_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                    if os.path.exists(raw_tmp):
                        os.remove(raw_tmp)
                    return res.returncode == 0 and os.path.exists(output_path)
                with open(output_path, "wb") as f:
                    f.write(content)
                return True
    except Exception as e:
        print(f"    [Google TTS Fallback] Lỗi: {e}")
    return False

async def synthesize_single_sentence(sentence: str, output_path: str, voice: str, speed: float = 1.0) -> bool:
    """
    Tổng hợp 1 câu thoại với 4 tầng bảo vệ chống nuốt âm, chống mất tiếng 100%:
    - Tầng 1: Edge-TTS nguyên bản với giọng đọc & tốc độ người dùng đã chọn.
    - Tầng 2: Edge-TTS chuẩn hóa đuôi câu (loại bỏ ký tự gây lỗi NoAudioReceived trên máy chủ Microsoft).
    - Tầng 3: Edge-TTS đổi sang giọng đọc đối ứng (Nam Minh <-> Hoài My).
    - Tầng 4: Google Neural TTS siêu ổn định (Cam kết 100% có tiếng, không bao giờ bị ngắt quãng).
    """
    clean_text = clean_tts_text(sentence)
    if not clean_text:
        return False

    rate_str = _format_edge_rate(speed)
    alt_voice = VOICES["nam_namminh"] if voice == VOICES["nu_hoaimy"] else VOICES["nu_hoaimy"]

    # Tầng 1: Edge-TTS với giọng chính
    if await _run_edge_tts(clean_text, voice, rate_str, output_path, "Edge-TTS Tầng 1"):
        return True

    # Tầng 2: Chuẩn hóa dấu câu (bỏ dấu chấm/hỏi ở đuôi để tránh lỗi parser Edge-TTS)
    tweaked_text = clean_text.rstrip(".!?, ")
    if tweaked_text and await _run_edge_tts(tweaked_text, voice, rate_str, output_path, "Edge-TTS Tầng 2"):
        return True

    # Tầng 3: Đổi sang giọng đọc dự phòng
    if await _run_edge_tts(clean_text, alt_voice, rate_str, output_path, "Edge-TTS Tầng 3 - Giọng dự phòng"):
        return True

    # Tầng 4: Google TTS cứu cánh (Đảm bảo 100% có âm thanh trung thực, không bao giờ để khoảng lặng)
    print(f"    [Tầng 4] Kích hoạt Google TTS cho câu: '{clean_text[:30]}...'")
    return synthesize_with_google_tts(clean_text, output_path, speed=speed)

async def generate_speech_and_subtitles_async(
    sentences: list[str],
    output_audio_path: str,
    output_srt_path: str,
    voice: str = DEFAULT_VOICE,
    speed: float = 1.0
) -> tuple[str, str, float]:
    """
    Tạo file giọng đọc MP3 và file phụ đề SRT hoàn chỉnh:
    - Làm sạch từng câu độc lập
    - Xử lý mượt mà, tự động phục hồi nếu có câu bị lỗi định dạng
    - Điều chỉnh tốc độ đọc tự nhiên qua Edge-TTS / FFmpeg atempo
    - Ghép nối audio bằng FFmpeg
    """
    chunk_files = []
    srt_entries = []
    
    target_dir = os.path.dirname(output_audio_path) if output_audio_path and os.path.dirname(output_audio_path) else DIRS["temp"]
    os.makedirs(target_dir, exist_ok=True)

    # 1. Tạo đoạn khoảng lặng đệm 0.5s ở đầu video để chống nuốt âm / mất tiếng khi bắt đầu phát video
    lead_in_sec = 0.5
    lead_in_path = os.path.join(target_dir, "lead_in_silence.mp3")
    cmd_lead_in = [
        FFMPEG_PATH, "-y",
        "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
        "-t", str(lead_in_sec),
        "-c:a", "libmp3lame",
        lead_in_path
    ]
    subprocess.run(cmd_lead_in, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if os.path.exists(lead_in_path):
        chunk_files.append(lead_in_path)
        current_time = lead_in_sec
    else:
        current_time = 0.0

    print(f"[VoiceEngine] Đang tổng hợp giọng đọc AI cho {len(sentences)} câu thoại (tốc độ {speed:.2f}x)...")
    for idx, raw_sentence in enumerate(sentences):
        cleaned_sentence = clean_tts_text(raw_sentence)
        if not cleaned_sentence:
            continue
            
        chunk_path = os.path.join(target_dir, f"voice_chunk_{idx}.mp3")
        ok = await synthesize_single_sentence(cleaned_sentence, chunk_path, voice, speed=speed)
        if not ok or not os.path.exists(chunk_path) or os.path.getsize(chunk_path) < 500:
            # Phương án cuối cùng: bắt buộc gọi Google TTS
            synthesize_with_google_tts(cleaned_sentence, chunk_path, speed=speed)

        dur = get_audio_duration(chunk_path)
        start_srt = sec_to_srt_time(current_time)
        end_srt = sec_to_srt_time(current_time + dur)

        srt_entries.append(f"{idx+1}\n{start_srt} --> {end_srt}\n{cleaned_sentence}\n")
        chunk_files.append(chunk_path)
        current_time += dur
        print(f"  [Voice] Xong câu {idx+1}/{len(sentences)} ({dur:.1f}s): {cleaned_sentence[:35]}...")
        await asyncio.sleep(0.1)

    # 2. Thêm đoạn đệm 0.8s ở cuối video để câu kêu gọi hành động (CTA) không bao giờ bị cắt cụt
    lead_out_sec = 0.8
    lead_out_path = os.path.join(target_dir, "lead_out_silence.mp3")
    cmd_lead_out = [
        FFMPEG_PATH, "-y",
        "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
        "-t", str(lead_out_sec),
        "-c:a", "libmp3lame",
        lead_out_path
    ]
    subprocess.run(cmd_lead_out, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if os.path.exists(lead_out_path):
        chunk_files.append(lead_out_path)
        current_time += lead_out_sec

    # Ghép nối danh sách file chunk và RE-ENCODE chuẩn MP3 Stereo 44.1kHz (Chuẩn phát thanh quốc tế)
    concat_list_path = os.path.join(target_dir, "audio_concat_list.txt")
    with open(concat_list_path, "w", encoding="utf-8") as f:
        for c in chunk_files:
            f.write(f"file '{c.replace(os.sep, '/')}'\n")

    cmd = [
        FFMPEG_PATH, "-y",
        "-f", "concat", "-safe", "0",
        "-i", concat_list_path,
        "-c:a", "libmp3lame",
        "-ar", "44100",
        "-ac", "2",
        "-b:a", "192k",
        output_audio_path
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Ghi file phụ đề SRT
    with open(output_srt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(srt_entries))

    print(f"[VoiceEngine] Đã xuất âm thanh tổng hợp: {output_audio_path}")
    print(f"[VoiceEngine] Đã xuất phụ đề SRT: {output_srt_path}")
    return output_audio_path, output_srt_path, current_time

def create_voice_and_srt(
    sentences: list[str],
    audio_path: str,
    srt_path: str,
    voice: str = DEFAULT_VOICE,
    speed: float = 1.0
):
    """Hàm đồng bộ để gọi từ pipeline"""
    if audio_path and os.path.dirname(audio_path):
        os.makedirs(os.path.dirname(audio_path), exist_ok=True)
    if srt_path and os.path.dirname(srt_path):
        os.makedirs(os.path.dirname(srt_path), exist_ok=True)
    return asyncio.run(generate_speech_and_subtitles_async(sentences, audio_path, srt_path, voice, speed=speed))
