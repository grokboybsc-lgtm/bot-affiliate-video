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


def compose_pro_image_prompt(product_name: str, channel: str = "") -> dict:
    """
    Sinh câu lệnh 'Kiểu PRO' chuẩn chỉnh giữ nguyên sản phẩm gốc,
    xóa sạch watermark/logo sàn Shopee, xuất ảnh dọc 9:16 cho TikTok/Reels.
    """
    clean_name = product_name.strip() if product_name else "Sản phẩm"
    clean_ch = channel.strip() if channel else "Đồ gia dụng"

    # Tối ưu bối cảnh phù hợp ngành hàng
    if "thời trang" in clean_ch.lower():
        env_vi = "Không gian studio thời trang cao cấp, bục trưng bày tối giản (minimalist podium), ánh sáng lookbook mềm mại, sang trọng và có chiều sâu."
        env_en = "Luxury high-fashion studio setting, minimalist pedestal podium, soft editorial lookbook lighting, elegant neutral background, high depth of field."
    elif "mỹ phẩm" in clean_ch.lower():
        env_vi = "Bàn trang điểm lát đá marble sáng bóng, hoa tươi tinh tế mờ ảo phía sau, ánh sáng tự nhiên trong trẻo tôn lên sự mịn màng và cao cấp."
        env_en = "Luxury vanity countertop with polished marble, soft delicate floral accents blurred in the background, pure bright morning light emphasizing premium cosmetic packaging."
    else: # Gia dụng / mặc định
        env_vi = "Mặt bàn bếp lát đá marble hiện đại và sạch bóng, ánh sáng tự nhiên dịu nhẹ rọi qua cửa sổ, không gian ấm cúng, tinh tế và cao cấp."
        env_en = "Luxury modern kitchen countertop with polished marble surface, soft natural daylight casting subtle realistic shadows, warm cozy high-end interior setting."

    prompt_vi = f"""Hãy sử dụng hình ảnh sản phẩm tôi tải lên làm hình ảnh tham chiếu và TÁI TẠO thành một bức ảnh quảng cáo sản phẩm chuyên nghiệp, chất lượng cao cho: "{clean_name}".

YÊU CẦU QUAN TRỌNG:

1. GIỮ NGUYÊN SẢN PHẨM:
- Giữ chính xác hình dáng, cấu tạo, màu sắc, chất liệu và tỷ lệ thực tế của sản phẩm gốc trong ảnh tham chiếu.
- Không thay đổi thiết kế, không thêm hoặc bớt chi tiết.
- Không làm sai thương hiệu, kiểu dáng hoặc đặc điểm nhận diện của sản phẩm.
- Sản phẩm phải là chủ thể chính, rõ nét và chân thực.

2. LOẠI BỎ HOÀN TOÀN:
- Logo của shop bán hàng.
- Watermark, tên cửa hàng, số điện thoại.
- Khung viền, sticker, biểu tượng, icon quảng cáo.
- Chữ khuyến mãi, giá bán, mã giảm giá.
- Các chi tiết trang trí không thuộc sản phẩm.
- Không thêm bất kỳ logo hay watermark mới nào.

3. THIẾT KẾ HÌNH HỌA MỚI:
- Tạo bối cảnh chụp ảnh sản phẩm cao cấp: {env_vi}
- Ánh sáng studio chuyên nghiệp, đổ bóng tự nhiên.
- Màu sắc hài hòa, sang trọng, có chiều sâu.
- Bố cục đẹp mắt, sản phẩm nổi bật ngay từ cái nhìn đầu tiên.
- Chất lượng hình ảnh photorealistic, sắc nét, chi tiết cao (8K).
- Tạo cảm giác như ảnh được chụp bởi nhiếp ảnh gia quảng cáo chuyên nghiệp.

4. BỐ CỤC:
- Chỉ có sản phẩm và bối cảnh phù hợp.
- Không có người, bàn tay hoặc nhân vật.
- Không có chữ, tiêu đề, slogan hoặc thông tin bán hàng.
- Không chia khung, không ghép nhiều ảnh.
- Không tạo ảnh dạng poster hoặc banner.
- Sản phẩm nằm ở vị trí trung tâm, chiếm khoảng 70–80% khung hình.

5. ĐẦU RA:
- Một ảnh duy nhất.
- Tỷ lệ khung hình dọc 9:16 (chuẩn TikTok, Reels).
- Độ phân giải cao, sạch sẽ, chân thực, chuyên nghiệp."""

    prompt_en = f"""Use the uploaded product photo as the strict visual reference and recreate it into a high-end, professional commercial product advertisement photograph for: "{clean_name}".

CRITICAL REQUIREMENTS:

1. PRESERVE THE ORIGINAL PRODUCT:
- Keep the exact shape, structure, color, material, labels, and realistic proportions of the original product shown in the reference image.
- Do not alter the design, do not add or remove parts.
- Maintain brand accuracy, packaging silhouette, and key identity features.
- The product must be the primary, sharp, and hyper-realistic subject.

2. COMPLETELY REMOVE:
- Any seller/shop logos, watermarks, phone numbers, store names.
- Promo badges, discount stickers, voucher frames, or banner graphics.
- All promotional text, price tags, and unrelated decorative graphics.
- Do NOT add any new logos or watermarks.

3. NEW PREMIUM ENVIRONMENT:
- Breathtaking commercial setting: {env_en}
- Professional studio lighting with subtle, natural contact shadows.
- Harmonious, luxurious color palette with rich depth of field.
- Award-winning photorealistic quality, 8k resolution, razor-sharp details.
- Shot on 50mm f/1.8 lens, commercial product photography excellence.

4. COMPOSITION:
- Product and fitting background only.
- No humans, no hands, no background characters.
- No typography, no subtitles, no slogans, no overlay text.
- Clean single frame, no collage, no poster style.
- Product centered, occupying approximately 70-80% of the vertical frame.

5. OUTPUT:
- Single photorealistic image.
- Vertical aspect ratio 9:16 (optimized for TikTok and Reels). --ar 9:16"""

    return {
        "vi": prompt_vi,
        "en": prompt_en,
        "env_vi": env_vi,
        "env_en": env_en
    }


def compose_3_pro_prompts(product_name: str, channel: str = "") -> list[dict]:
    """Tương thích ngược: lấy 3 phân cảnh đầu tiên"""
    return compose_5_pro_prompts(product_name, channel, count=3)


def compose_5_pro_prompts(product_name: str, channel: str = "", count: int = 5) -> list[dict]:
    """
    Sinh trọn bộ 4-5 câu lệnh 'Kiểu PRO' tương ứng với bộ ảnh:
    - Ảnh 1: Hero Macro Shot (Cận cảnh sang trọng 9:16)
    - Ảnh 2: Detail Texture Shot (Chi tiết chất liệu & bao bì sắc nét 9:16)
    - Ảnh 3: Action / Function Context (Bối cảnh công năng sinh động 9:16)
    - Ảnh 4: Lifestyle Ambiance (Góc nhìn phong cách sống đời thực 9:16)
    - Ảnh 5: Pristine Result Shot (Thành quả hoàn mỹ sáng bóng 9:16)
    Cả 5 đều giữ nguyên 100% sản phẩm gốc, xóa sạch logo sàn/watermark, xuất ảnh dọc 9:16 TikTok.
    """
    clean_name = product_name.strip() if product_name else "Sản phẩm"
    clean_ch = channel.strip() if channel else "Đồ gia dụng"

    scenes_def = [
        {
            "id": 1,
            "title": "📸 Cảnh 1: Cận Cảnh Sang Trọng (Hero Shot 9:16)",
            "desc": "Cận cảnh sản phẩm đứng kiêu hãnh trên bục đá cẩm thạch tối giản hiện đại",
            "env_vi": "Bục đá cẩm thạch marble sang trọng, phong cách tối giản hiện đại, ánh sáng studio ban mai dịu nhẹ chiếu nghiêng 45 độ, bóng đổ mềm mại tự nhiên, làm nổi bật đường nét tinh tế của sản phẩm.",
            "env_en": "Luxury marble pedestal podium, modern minimalist aesthetic, soft studio morning daylight angled at 45 degrees, gentle contact shadows, highlighting every fine detail and texture of the product."
        },
        {
            "id": 2,
            "title": "🔍 Cảnh 2: Chi Tiết Chất Liệu & Bao Bì (Detail Shot 9:16)",
            "desc": "Cận cảnh góc cạnh tinh xảo, chất liệu cao cấp và nhãn mác sắc nét",
            "env_vi": "Góc máy cận cảnh chi tiết chất liệu, bao bì sắc sảo, bề mặt phản xạ ánh sáng cao cấp, tôn vinh độ tinh xảo và hoàn thiện vượt trội của sản phẩm.",
            "env_en": "Extreme macro detail shot focusing on premium material texture, sharp packaging labels, subtle reflective highlights emphasizing superior craftsmanship."
        },
        {
            "id": 3,
            "title": "⚡ Cảnh 3: Bối Cảnh Công Năng Thực Tế (Action Context 9:16)",
            "desc": "Không gian sinh động thể hiện rõ công năng và giá trị thiết thực của sản phẩm",
            "env_vi": "Không gian nội thất cao cấp chân thực phù hợp với công dụng sản phẩm (gian bếp hiện đại, phòng khách ấm cúng hoặc phòng tắm sang trọng), bối cảnh sống động tự nhiên, không gian có chiều sâu và ấm cúng.",
            "env_en": "High-end authentic interior setting fitting the product's daily purpose (modern luxury kitchen or stylish living space), vivid realistic context, warm ambient lighting with shallow depth of field."
        },
        {
            "id": 4,
            "title": "🌿 Cảnh 4: Góc Nhìn Đời Sống (Lifestyle Ambiance 9:16)",
            "desc": "Không gian đời sống phong cách tạp chí, hài hòa và gần gũi",
            "env_vi": "Không gian phong cách sống hiện đại, ánh sáng tự nhiên dịu nhẹ chiếu qua rèm cửa, bố cục thẩm mỹ chuẩn tạp chí phong cách sống, mang lại cảm giác thân thuộc và đẳng cấp.",
            "env_en": "Magazine-editorial lifestyle setting, warm ambient natural light streaming through windows, cozy and aesthetic arrangement elevating daily living."
        },
        {
            "id": 5,
            "title": "✨ Cảnh 5: Thành Quả Hoàn Mỹ (Result Shot 9:16)",
            "desc": "Bề mặt sáng bóng sạch tinh tươm phản chiếu ánh sáng sang trọng",
            "env_vi": "Bề mặt sáng bóng sạch tinh tươm như mới, phản chiếu ánh sáng ấm áp, sản phẩm đứng uy nghiêm ở vị trí trung tâm, toát lên sự đẳng cấp và thành quả vượt trội.",
            "env_en": "Spotless pristine sparkling clean surface reflecting warm ambient light, product standing proudly centered, magazine-worthy luxury commercial advertisement aesthetic."
        }
    ]

    selected_scenes = scenes_def[:count]
    results = []
    for sc in selected_scenes:
        p_vi = f"""Hãy sử dụng hình ảnh sản phẩm tôi tải lên làm hình ảnh tham chiếu và TÁI TẠO thành một bức ảnh quảng cáo sản phẩm chuyên nghiệp, chất lượng cao cho: "{clean_name}".

PHÂN CẢNH: {sc['title']}

YÊU CẦU QUAN TRỌNG:

1. GIỮ NGUYÊN SẢN PHẨM:
- Giữ chính xác hình dáng, cấu tạo, màu sắc, chất liệu và tỷ lệ thực tế của sản phẩm gốc trong ảnh tham chiếu.
- Không thay đổi thiết kế, không thêm hoặc bớt chi tiết.
- Không làm sai thương hiệu, kiểu dáng hoặc đặc điểm nhận diện của sản phẩm.
- Sản phẩm phải là chủ thể chính, rõ nét và chân thực.

2. LOẠI BỎ HOÀN TOÀN:
- Logo của shop bán hàng.
- Watermark, tên cửa hàng, số điện thoại.
- Khung viền, sticker, biểu tượng, icon quảng cáo.
- Chữ khuyến mãi, giá bán, mã giảm giá.
- Các chi tiết trang trí không thuộc sản phẩm.
- Không thêm bất kỳ logo hay watermark mới nào.

3. THIẾT KẾ HÌNH ẢNH MỚI:
- Tạo bối cảnh chụp ảnh sản phẩm cao cấp: {sc['env_vi']}
- Ánh sáng studio chuyên nghiệp, đổ bóng tự nhiên.
- Màu sắc hài hòa, sang trọng, có chiều sâu.
- Bố cục đẹp mắt, sản phẩm nổi bật ngay từ cái nhìn đầu tiên.
- Chất lượng hình ảnh photorealistic, sắc nét, chi tiết cao (8K).
- Tạo cảm giác như ảnh được chụp bởi nhiếp ảnh gia quảng cáo chuyên nghiệp.

4. BỐ CỤC:
- Chỉ có sản phẩm và bối cảnh phù hợp.
- Không có người, bàn tay hoặc nhân vật.
- Không có chữ, tiêu đề, slogan hoặc thông tin bán hàng.
- Không chia khung, không ghép nhiều ảnh.
- Không tạo ảnh dạng poster hoặc banner.
- Sản phẩm nằm ở vị trí trung tâm, chiếm khoảng 70–80% khung hình.

5. ĐẦU RA:
- Một ảnh duy nhất.
- Tỷ lệ khung hình dọc 9:16 (chuẩn TikTok, Reels).
- Độ phân giải cao, sạch sẽ, chân thực, chuyên nghiệp.

Hãy sáng tạo bối cảnh mới phù hợp với công dụng sản phẩm, nhưng tuyệt đối không làm thay đổi bản thân sản phẩm."""

        p_en = f"""Use the uploaded product photo as the strict visual reference and recreate it into a high-end, professional commercial product advertisement photograph for: "{clean_name}".

SCENE: {sc['title']}

CRITICAL REQUIREMENTS:
1. PRESERVE THE ORIGINAL PRODUCT: Keep exact shape, structure, color, material, labels, and realistic proportions of the original product. Do not alter design or identity.
2. COMPLETELY REMOVE: Seller/shop logos, watermarks, phone numbers, promo badges, discount stickers, voucher frames, and banner graphics.
3. NEW PREMIUM ENVIRONMENT: {sc['env_en']} Professional studio lighting with subtle natural contact shadows, photorealistic 8k, shot on 50mm f/1.8 lens.
4. COMPOSITION: Product centered occupying 70-80% of vertical frame. No humans, no hands, no overlay text, clean single frame.
5. OUTPUT: Single photorealistic image, vertical 9:16 aspect ratio (TikTok/Reels format). --ar 9:16"""

        flow_p = f"Ảnh quảng cáo sản phẩm thương mại cho: {clean_name}. {sc['desc']}. Bối cảnh: {sc['env_vi']} Sản phẩm nổi bật ở trung tâm, không có người, không có chữ, ánh sáng studio, photorealistic 8k, tỷ lệ 9:16"

        results.append({
            "id": sc["id"],
            "title": sc["title"],
            "desc": sc["desc"],
            "vi": p_vi,
            "en": p_en,
            "flow_prompt": flow_p
        })

    return results
