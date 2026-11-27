import os
import json
import re
from PIL import Image
from config import DIRS

# Cấu hình mặc định cho 3 kênh nhân vật cố định
CHANNEL_CHARACTER_DEFAULTS = {
    "gia_dung": {
        "slug": "gia_dung",
        "channel_label": "🏠 Đồ Gia Dụng",
        "default_name": "Chị Mai Nội Trợ",
        "role": "Smart Homemaker",
        "desc": "Ấm áp, đảm đang, chu đáo, đáng tin cậy trong các mẹo và đồ gia dụng thông minh",
        "voice": "nu_hoaimy"
    },
    "thoi_trang": {
        "slug": "thoi_trang",
        "channel_label": "👗 Thời Trang Nữ",
        "default_name": "Em Linh Lookbook",
        "role": "Gen Z Fashionista & Stylist",
        "desc": "Trẻ trung, hiện đại, nụ cười rạng rỡ, am hiểu phối đồ và thời trang lookbook",
        "voice": "nu_hoaimy"
    },
    "my_pham": {
        "slug": "my_pham",
        "channel_label": "💄 Mỹ Phẩm",
        "default_name": "Vy Beauty Skincare",
        "role": "Beauty & Skincare Creator",
        "desc": "Làn da căng bóng mướt mịn chuẩn Hàn, phong thái chuyên gia mỹ phẩm tinh tế",
        "voice": "nu_hoaimy"
    }
}

def get_channel_slug(channel_name: str) -> str:
    """Chuyển đổi tên kênh thành slug định danh duy nhất"""
    c_lower = str(channel_name).lower()
    if "thời trang" in c_lower or "thoi trang" in c_lower:
        return "thoi_trang"
    elif "gia dụng" in c_lower or "gia dung" in c_lower:
        return "gia_dung"
    elif "mỹ phẩm" in c_lower or "my pham" in c_lower:
        return "my_pham"
    else:
        clean = re.sub(r'[^a-zA-Z0-9]+', '_', c_lower).strip('_')
        return clean or "general_channel"

def get_character_config_path(channel_name: str) -> str:
    slug = get_channel_slug(channel_name)
    os.makedirs(DIRS["characters"], exist_ok=True)
    return os.path.join(DIRS["characters"], f"{slug}.json")

def get_character_image_path(channel_name: str) -> str:
    slug = get_channel_slug(channel_name)
    os.makedirs(DIRS["characters"], exist_ok=True)
    return os.path.join(DIRS["characters"], f"{slug}.png")

def get_character_info(channel_name: str) -> dict:
    """Lấy toàn bộ thông tin nhân vật được khóa của kênh"""
    slug = get_channel_slug(channel_name)
    default_meta = CHANNEL_CHARACTER_DEFAULTS.get(slug, {
        "slug": slug,
        "default_name": "KOC Đại Diện",
        "role": "Content Creator",
        "desc": "Người đại diện xuyên suốt cho kênh"
    })

    img_path = get_character_image_path(channel_name)
    has_img = os.path.exists(img_path)

    meta_path = get_character_config_path(channel_name)
    cfg = {
        "slug": slug,
        "enabled": has_img,
        "name": default_meta.get("default_name", "KOC Đại Diện"),
        "role": default_meta.get("role", "Content Creator"),
        "desc": default_meta.get("desc", ""),
        "channel_label": default_meta.get("channel_label", channel_name),
        "has_image": has_img,
        "image_path": img_path if has_img else None
    }

    if os.path.exists(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                saved = json.load(f)
                cfg.update(saved)
        except Exception:
            pass

    # Cập nhật lại trạng thái có ảnh hay không
    cfg["has_image"] = has_img
    cfg["image_path"] = img_path if has_img else None
    if has_img and "enabled" not in cfg:
        cfg["enabled"] = True
    return cfg

def get_all_channels_info() -> list:
    """Trả về danh sách thông tin của cả 3 kênh nhân vật cố định"""
    return [
        get_character_info("gia_dung"),
        get_character_info("thoi_trang"),
        get_character_info("my_pham")
    ]

def save_character_config(channel_name: str, enabled: bool, name: str) -> dict:
    """Lưu trạng thái bật/tắt và tên của nhân vật đại diện kênh"""
    cfg = get_character_info(channel_name)
    cfg["enabled"] = bool(enabled)
    cfg["name"] = name.strip() if name.strip() else cfg["name"]

    meta_path = get_character_config_path(channel_name)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return cfg

def save_character_image(channel_name: str, img_obj) -> str:
    """Lưu file ảnh chân dung nhân vật đại diện cho kênh"""
    img_path = get_character_image_path(channel_name)
    if isinstance(img_obj, str) and os.path.exists(img_obj):
        pil_img = Image.open(img_obj)
    elif hasattr(img_obj, "convert"):
        pil_img = img_obj
    else:
        pil_img = Image.open(img_obj)

    pil_img.convert("RGB").save(img_path, quality=95)
    
    # Tự động bật chế độ nhân vật nếu đã có ảnh
    cfg = get_character_info(channel_name)
    cfg["enabled"] = True
    save_character_config(channel_name, True, cfg["name"])
    return img_path

def delete_character_image(channel_name: str):
    """Xóa ảnh nhân vật hiện tại của kênh"""
    img_path = get_character_image_path(channel_name)
    if os.path.exists(img_path):
        try:
            os.remove(img_path)
        except Exception:
            pass
    cfg = get_character_info(channel_name)
    cfg["enabled"] = False
    save_character_config(channel_name, False, cfg["name"])

def get_character_prompt_directive(channel_name: str) -> str:
    """Tạo câu lệnh tiếng Anh cho video: 100% Tập trung vào sản phẩm, review không lộ mặt"""
    cfg = get_character_info(channel_name)
    if not cfg.get("enabled") or not cfg.get("has_image"):
        return "[FACELESS PRODUCT HERO: 100% PRODUCT FOCUS]: Strictly faceless showcase with NO human face visible. The camera prioritizes the product as the primary focal subject in ultra-detailed macro close-up. "

    char_name = cfg.get("name", "the creator")
    return (
        f"[FACELESS REVIEW WITH SUBTLE PRESENCE]: Video review không lộ mặt, strictly NO clear human face. "
        f"[HERO PRODUCT FOCUS: 100% PRODUCT HERO]: The primary visual hero is 100% the product in ultra-detailed macro close-up. "
        f"The creator ({char_name}) only interacts with elegant hands demonstrating the product, or appears softly blurred in creamy background bokeh without showing the face. "
    )
