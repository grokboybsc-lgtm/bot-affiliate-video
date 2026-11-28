import os
import io
import re
import json
import random
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from modules.gemini_engine import get_gemini_api_key, CANDIDATE_MODELS

def generate_google_flow_prompts(product_name: str, channel: str = "", image_input=None) -> list[dict]:
    """
    Sinh 3 câu prompt tiếng Anh chuẩn Studio Photography dành cho Google Flow,
    Midjourney, Flux, Canva AI... để người dùng tự tạo ảnh đẹp không bị quét 0 view.
    """
    clean_name = product_name.strip() if product_name else "Sản phẩm gia dụng thông minh"
    clean_ch = channel.strip() if channel else "Đồ gia dụng"

    # Thử sinh bằng Google Gemini AI trước
    api_key = get_gemini_api_key()
    if api_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key)
            prompt_content = [
                f"""Bạn là chuyên gia thiết kế hình ảnh thương mại điện tử (E-commerce Product Photography Specialist).
Nhiệm vụ: Viết 3 câu Prompt tiếng Anh chuẩn studio chuyên nghiệp cho công cụ AI tạo ảnh (Google Flow, Midjourney, Flux, Canva AI) cho sản phẩm:
- Tên sản phẩm: {clean_name}
- Ngành hàng: {clean_ch}

Yêu cầu 3 góc máy đắt giá:
1. Scene 1 (Hero Shot): Cận cảnh sản phẩm đứng kiêu hãnh trên bối cảnh sang trọng, hiện đại, ánh sáng tự nhiên chuẩn TVC quảng cáo.
2. Scene 2 (Action / UGC Shot): Cận cảnh đang sử dụng thực tế (bàn tay cầm sản phẩm, đang xịt bọt hoặc trải nghiệm), cực kỳ chân thật bám sát đời sống.
3. Scene 3 (Result Shot): Thành quả sáng bóng, sạch sẽ hoặc kết quả hoàn hảo sau khi dùng, sản phẩm đứng cạnh trong không gian ấm cúng.

Trả về DUY NHẤT một mảng JSON (không bọc trong markdown hoặc chỉ bọc trong ```json):
[
  {{"scene": "📸 Cảnh 1: Cận Cảnh Sang Trọng (Hero Shot)", "desc": "Mô tả ngắn tiếng Việt góc máy và bối cảnh", "prompt": "Prompt tiếng Anh chuẩn studio 8k photorealistic..."}},
  {{"scene": "⚡ Cảnh 2: Đang Sử Dụng Thực Tế (Action Shot)", "desc": "Mô tả ngắn tiếng Việt hành động thực tế", "prompt": "Prompt tiếng Anh chuẩn UGC realistic..."}},
  {{"scene": "✨ Cảnh 3: Thành Quả Sáng Bóng (Result Shot)", "desc": "Mô tả ngắn tiếng Việt thành quả sạch đẹp", "prompt": "Prompt tiếng Anh chuẩn lifestyle..."}}
]"""
            ]

            if image_input is not None:
                try:
                    if hasattr(image_input, "convert"):
                        rgb_img = image_input.convert("RGB")
                        buf = io.BytesIO()
                        rgb_img.save(buf, format="JPEG", quality=85)
                        prompt_content.append(types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg"))
                except Exception:
                    pass

            for model_name in CANDIDATE_MODELS:
                try:
                    resp = client.models.generate_content(
                        model=model_name,
                        contents=prompt_content,
                        config=types.GenerateContentConfig(
                            temperature=0.4,
                            response_mime_type="application/json"
                        )
                    )
                    if resp and resp.text:
                        raw = resp.text.strip()
                        raw = re.sub(r"^```(?:json)?\s*", "", raw)
                        raw = re.sub(r"\s*```$", "", raw)
                        data = json.loads(raw)
                        if isinstance(data, list) and len(data) >= 3:
                            return data[:3]
                except Exception:
                    continue
        except Exception:
            pass

    # Phương án dự phòng cục bộ (Local Template) nếu chưa có API Key
    return [
        {
            "scene": "📸 Cảnh 1: Cận Cảnh Sang Trọng (Hero Shot)",
            "desc": f"Cận cảnh {clean_name} trên mặt bàn đá marble hiện đại, ánh sáng tự nhiên dịu nhẹ",
            "prompt": f"Commercial editorial product photography of {clean_name}, standing gracefully on a luxury modern kitchen marble countertop, soft natural morning sunlight from a side window, gentle elegant shadows, shallow depth of field, 8k resolution, shot on 35mm lens, photorealistic, cinematic studio lighting --ar 1:1"
        },
        {
            "scene": "⚡ Cảnh 2: Đang Sử Dụng Thực Tế (Action / UGC Shot)",
            "desc": f"Bàn tay đang cầm {clean_name} xịt bọt tuyết hoặc thao tác vệ sinh thực tế, cực kỳ chân thực",
            "prompt": f"Authentic candid UGC lifestyle photo of a person's hand holding {clean_name}, spraying rich white active cleaning foam onto a greasy stainless steel kitchen stove, dynamic action shot, photorealistic texture, natural home kitchen ambient lighting, high detail, 8k --ar 1:1"
        },
        {
            "scene": "✨ Cảnh 3: Thành Quả Sáng Bóng (Result Shot)",
            "desc": f"Mặt bếp sạch bóng như mới sau khi sử dụng, chai {clean_name} đứng bên cạnh kiêu hãnh",
            "prompt": f"Spotless sparkling clean luxury kitchen stove and countertop reflecting warm ambient light, with {clean_name} bottle standing proudly next to it, cozy inviting atmosphere, magazine worthy lifestyle composition, photorealistic, 8k UHD --ar 1:1"
        }
    ]

def enhance_and_uniquify_image(pil_img: Image.Image, style: str = "cinematic_warm") -> Image.Image:
    """
    Biến đổi ảnh Shopee cũ thành ảnh mới độc quyền 100%:
    1. Cắt xén thông minh 5% viền ngoài (xóa sạch watermark, logo sàn, khung giảm giá).
    2. Nâng cấp độ sắc nét (Sharpen) và độ tương phản tự nhiên.
    3. Áp dụng bảng màu điện ảnh (Cinematic Color Grading) theo phong cách lựa chọn.
    4. Thêm hiệu ứng hội tụ ánh sáng nhẹ (Subtle Vignette) để làm nổi bật sản phẩm ở giữa.
    5. Mã hóa lại toàn bộ điểm ảnh và xóa sạch EXIF metadata (Mã hash mới 100%, chống quét trùng lặp).
    """
    img = pil_img.convert("RGB")
    w, h = img.size

    # 1. Cắt xén 5% mỗi chiều để loại bỏ viền, khung voucher của Shopee
    crop_pct = 0.05
    cx = int(w * crop_pct)
    cy = int(h * crop_pct)
    img = img.crop((cx, cy, w - cx, h - cy))

    # Resize lại kích thước ban đầu với thuật toán chất lượng cao Lanczos
    img = img.resize((w, h), Image.Resampling.LANCZOS)

    # 2. Áp dụng bộ lọc màu theo phong cách
    if style == "cinematic_warm":
        # Ấm áp, sang trọng (phù hợp Đồ gia dụng, Bếp núc, Đời sống)
        img = ImageEnhance.Color(img).enhance(1.15)
        img = ImageEnhance.Contrast(img).enhance(1.10)
        img = ImageEnhance.Brightness(img).enhance(1.04)
        img = ImageEnhance.Sharpness(img).enhance(1.30)
    elif style == "studio_clean":
        # Sáng trong trẻo, hiện đại (phù hợp Mỹ phẩm, Thời trang)
        img = ImageEnhance.Color(img).enhance(1.08)
        img = ImageEnhance.Contrast(img).enhance(1.12)
        img = ImageEnhance.Brightness(img).enhance(1.08)
        img = ImageEnhance.Sharpness(img).enhance(1.35)
    else: # high_contrast
        # Nổi bật, bắt mắt
        img = ImageEnhance.Color(img).enhance(1.20)
        img = ImageEnhance.Contrast(img).enhance(1.15)
        img = ImageEnhance.Sharpness(img).enhance(1.40)

    # 3. Thêm hiệu ứng Vignette hội tụ nhẹ để làm nổi bật sản phẩm ở trung tâm
    try:
        vignette = Image.new("L", (w, h), 0)
        from PIL import ImageDraw
        draw = ImageDraw.Draw(vignette)
        margin_x = int(w * 0.12)
        margin_y = int(h * 0.12)
        draw.ellipse([margin_x, margin_y, w - margin_x, h - margin_y], fill=255)
        vignette = vignette.filter(ImageFilter.GaussianBlur(radius=int(min(w, h) * 0.18)))
        
        # Hòa trộn nhẹ vignette (5-8% tối ở viền ngoài)
        dark_overlay = Image.new("RGB", (w, h), (15, 15, 15))
        mask = ImageOps.invert(vignette)
        mask = ImageEnhance.Brightness(mask).enhance(0.18)
        img = Image.composite(dark_overlay, img, mask)
    except Exception:
        pass

    return img
