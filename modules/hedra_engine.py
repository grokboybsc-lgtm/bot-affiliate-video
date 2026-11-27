import os
import sys
import time
import json
import requests
from config import DIRS

HEDRA_CONFIG_PATH = os.path.join(DIRS["assets"], "hedra_config.json")
DEFAULT_HEDRA_KEY = "k_live_K0kKJYD6O5tfwMmc:sk_gO858ZIQl4HbSpM_kojqHeXo1ElrdPBKzSbdKeHnHcg"

def get_hedra_api_key() -> str:
    """Lấy API Key của Hedra từ file cấu hình hoặc biến môi trường"""
    env_key = os.environ.get("HEDRA_API_KEY", "").strip()
    if env_key:
        return env_key
    if os.path.exists(HEDRA_CONFIG_PATH):
        try:
            with open(HEDRA_CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                saved_key = data.get("api_key", "").strip()
                if saved_key:
                    return saved_key
        except Exception:
            pass
    return DEFAULT_HEDRA_KEY

def save_hedra_api_key(api_key: str):
    """Lưu API Key Hedra vào file cấu hình"""
    os.makedirs(os.path.dirname(HEDRA_CONFIG_PATH), exist_ok=True)
    with open(HEDRA_CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump({"api_key": api_key.strip()}, f, ensure_ascii=False, indent=2)

def test_hedra_connection(api_key: str = None) -> tuple[bool, str, float]:
    """
    Kiểm tra tính hợp lệ của API Key Hedra và số dư ví API
    Trả về: (is_ok, message, balance)
    """
    key = (api_key or get_hedra_api_key()).strip()
    if not key:
        return False, "Chưa cung cấp Hedra API Key.", 0.0

    headers = {"Authorization": f"Key {key}"}
    try:
        res = requests.get("https://api.hedra.com/v3/balance", headers=headers, timeout=12)
        if res.status_code == 200:
            data = res.json()
            balance = float(data.get("balance", 0.0))
            return True, f"Kết nối thành công! Số dư ví API: ${balance:.2f} USD", balance
        elif res.status_code == 401 or res.status_code == 403:
            return False, "API Key không chính xác hoặc đã bị vô hiệu hóa.", 0.0
        else:
            return False, f"Lỗi phản hồi từ Hedra ({res.status_code}): {res.text[:120]}", 0.0
    except Exception as e:
        return False, f"Không thể kết nối đến máy chủ Hedra: {str(e)}", 0.0

def upload_file_to_hedra(file_path: str, api_key: str = None) -> str:
    """
    Tải file (ảnh hoặc âm thanh) lên Hedra ephemeral storage (POST /v3/files)
    Trả về: URL presigned của file trên máy chủ Hedra
    """
    key = (api_key or get_hedra_api_key()).strip()
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Không tìm thấy file để tải lên: {file_path}")

    headers = {"Authorization": f"Key {key}"}
    ext = os.path.splitext(file_path)[1].lower()
    
    if ext in [".png"]:
        mime = "image/png"
    elif ext in [".jpg", ".jpeg"]:
        mime = "image/jpeg"
    elif ext in [".webp"]:
        mime = "image/webp"
    elif ext in [".mp3"]:
        mime = "audio/mpeg"
    elif ext in [".wav"]:
        mime = "audio/wav"
    else:
        mime = "application/octet-stream"

    filename = os.path.basename(file_path)
    with open(file_path, "rb") as f:
        files = {"file": (filename, f, mime)}
        res = requests.post("https://api.hedra.com/v3/files", headers=headers, files=files, timeout=60)

    if res.status_code in [200, 201]:
        data = res.json()
        upload_url = data.get("url")
        if not upload_url:
            raise ValueError(f"Hedra không trả về URL upload: {res.text}")
        return upload_url
    else:
        raise RuntimeError(f"Lỗi tải file lên Hedra ({res.status_code}): {res.text}")

def _generate_via_api(
    image_path: str,
    audio_path: str,
    output_path: str,
    prompt: str = "Friendly Vietnamese KOC talking directly to camera with natural expressions",
    resolution: str = "720p",
    aspect_ratio: str = "9:16",
    progress_callback = None
) -> str:
    """Tạo video trực tiếp qua API khi ví có số dư"""
    key = get_hedra_api_key()
    headers = {
        "Authorization": f"Key {key}",
        "Content-Type": "application/json"
    }

    if progress_callback:
        progress_callback("Đang tải ảnh nhân vật KOC lên Hedra API...", 0.1)
    img_url = upload_file_to_hedra(image_path, key)

    if progress_callback:
        progress_callback("Đang tải file giọng đọc tiếng Việt lên Hedra API...", 0.25)
    aud_url = upload_file_to_hedra(audio_path, key)

    if progress_callback:
        progress_callback("Đang gửi yêu cầu khởi tạo video Lip-Sync sang Hedra API...", 0.4)

    payload = {
        "input": {
            "prompt": prompt,
            "start_image": {"source": "url", "url": img_url},
            "audio": {"source": "url", "url": aud_url},
            "aspect_ratio": aspect_ratio,
            "resolution": resolution
        }
    }

    res = requests.post("https://api.hedra.com/v3/models/hedra-avatar", headers=headers, json=payload, timeout=30)
    
    if res.status_code == 402 or "INSUFFICIENT_BALANCE" in res.text:
        raise ValueError("INSUFFICIENT_BALANCE: Ví API hiện có $0.00")

    if res.status_code not in [200, 201, 202]:
        raise RuntimeError(f"Lỗi khi gửi yêu cầu tới Hedra ({res.status_code}): {res.text}")

    job_data = res.json()
    job_id = job_data.get("job_id")
    if not job_id:
        raise ValueError(f"Không nhận được mã job_id từ Hedra: {job_data}")

    start_time = time.time()
    max_wait = 300
    poll_interval = 4

    while time.time() - start_time < max_wait:
        time.sleep(poll_interval)
        try:
            status_res = requests.get(f"https://api.hedra.com/v3/jobs/{job_id}/status", headers={"Authorization": f"Key {key}"}, timeout=15)
            if status_res.status_code == 200:
                s_data = status_res.json()
                current_status = s_data.get("status", "IN_PROGRESS")
                progress_val = float(s_data.get("progress", 0.0) or 0.0)
                
                mapped_progress = 0.4 + (progress_val * 0.5)
                if progress_callback:
                    progress_callback(f"Hedra AI đang render video khẩu hình... ({int(progress_val*100)}%)", mapped_progress)

                if current_status == "COMPLETED":
                    break
                elif current_status in ["FAILED", "EXPIRED", "CANCELLED"]:
                    raise RuntimeError(f"Job Hedra thất bại với trạng thái: {current_status}")
        except Exception as e:
            if "thất bại" in str(e):
                raise

    job_detail_res = requests.get(f"https://api.hedra.com/v3/jobs/{job_id}", headers={"Authorization": f"Key {key}"}, timeout=20)
    if job_detail_res.status_code != 200:
        raise RuntimeError(f"Không thể lấy kết quả job hoàn thành ({job_detail_res.status_code}): {job_detail_res.text}")

    detail_data = job_detail_res.json()
    outputs = detail_data.get("outputs", [])
    if not outputs or not outputs[0].get("url"):
        raise ValueError("Hedra báo hoàn thành nhưng không tìm thấy link tải video kết quả!")

    download_url = outputs[0]["url"]

    if progress_callback:
        progress_callback("Đang tải video thành phẩm về máy tính...", 0.95)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with requests.get(download_url, stream=True, timeout=60) as r_stream:
        r_stream.raise_for_status()
        with open(output_path, "wb") as f_out:
            for chunk in r_stream.iter_content(chunk_size=8192):
                f_out.write(chunk)

    return output_path

def generate_hedra_talking_video(
    image_path: str,
    audio_path: str,
    output_path: str,
    prompt: str = "Friendly Vietnamese KOC talking directly to camera with natural expressions",
    resolution: str = "720p",
    aspect_ratio: str = "9:16",
    progress_callback = None,
    force_web: bool = False
) -> str:
    """
    Tự động hóa 100% quy trình tạo video nhân vật KOC khớp khẩu hình (Lip-Sync):
    - Nếu ví API có số dư (> 0) và không chọn force_web: Dùng API tự động siêu tốc.
    - Nếu ví API có $0.00 hoặc người dùng muốn miễn phí: TỰ ĐỘNG CHUYỂN SANG WEB HEDRA MIỄN PHÍ!
    """
    from modules.hedra_automation import generate_video_from_hedra_web

    key = get_hedra_api_key()
    can_use_api = False
    
    if key and not force_web:
        try:
            ok, msg, bal = test_hedra_connection(key)
            if ok and bal > 0.05:
                can_use_api = True
        except Exception:
            pass

    if can_use_api:
        try:
            return _generate_via_api(image_path, audio_path, output_path, prompt, resolution, aspect_ratio, progress_callback)
        except Exception as e:
            if "INSUFFICIENT_BALANCE" not in str(e):
                raise
            print("[Hedra] Ví API hết số dư, tự động chuyển sang Web Automation...")

    # Chạy tự động qua Web Hedra.com miễn phí
    if progress_callback:
        progress_callback("🤖 Đang kích hoạt Chrome ngầm tạo video miễn phí trên Web Hedra.com...", 0.05)
    return generate_video_from_hedra_web(image_path, audio_path, output_path, progress_callback=progress_callback)
