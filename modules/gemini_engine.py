import os
import json
import re
from google import genai
from google.genai import types

from modules.ai_copywriter import (
    auto_generate_features_and_benefits as local_feat_bene,
    compose_muse_video_prompt as local_muse_prompt,
    compose_post_caption as local_post_caption,
    detect_product_category as local_detect_cat
)
from modules.script_generator import get_script_by_channel as local_script_gen

ENV_FILE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")

# Danh sách model Gemini Flash ưu tiên theo thứ tự (tận dụng tối đa các hạn ngạch quota khả dụng và tốc độ nhanh nhất)
CANDIDATE_MODELS = [
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3.8-flash",
    "gemini-3.7-flash"
]

def get_gemini_api_key() -> str:
    """Lấy Gemini API Key từ st.secrets, biến môi trường hoặc file .env"""
    try:
        import streamlit as st
        if hasattr(st, "secrets") and "GEMINI_API_KEY" in st.secrets:
            sec_key = st.secrets["GEMINI_API_KEY"]
            if sec_key and sec_key.strip():
                return sec_key.strip()
    except Exception:
        pass

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    
    if os.path.exists(ENV_FILE_PATH):
        try:
            with open(ENV_FILE_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("GEMINI_API_KEY="):
                        val = line.split("=", 1)[1].strip().strip('"').strip("'")
                        if val:
                            return val
        except Exception:
            pass
    return ""

def save_gemini_api_key(key: str):
    """Lưu API Key vào file .env và nạp vào os.environ"""
    key = key.strip()
    os.environ["GEMINI_API_KEY"] = key
    lines = []
    if os.path.exists(ENV_FILE_PATH):
        try:
            with open(ENV_FILE_PATH, "r", encoding="utf-8") as f:
                lines = [l for l in f.readlines() if not l.strip().startswith("GEMINI_API_KEY=")]
        except Exception:
            lines = []
    lines.append(f'GEMINI_API_KEY="{key}"\n')
    with open(ENV_FILE_PATH, "w", encoding="utf-8") as f:
        f.writelines(lines)

def is_gemini_available() -> bool:
    """Kiểm tra xem người dùng đã cấu hình API Key hay chưa"""
    return bool(get_gemini_api_key())

def test_gemini_connection(api_key: str) -> tuple[bool, str]:
    """Kiểm tra tính hợp lệ của API Key gửi tới Google Gemini API"""
    if not api_key:
        return False, "Chưa nhập API Key"
    
    last_err = ""
    for model_name in CANDIDATE_MODELS:
        try:
            client = genai.Client(api_key=api_key)
            resp = client.models.generate_content(
                model=model_name,
                contents="Xin chào, phản hồi 'OK' nếu bạn đọc được tin nhắn này.",
                config=types.GenerateContentConfig(max_output_tokens=10, temperature=0.1)
            )
            if resp and resp.text:
                return True, f"Kết nối thành công tới Google Gemini AI ({model_name})!"
        except Exception as e:
            last_err = str(e)
            continue
            
    return False, f"Lỗi kết nối Gemini API: {last_err[:120]}"

def generate_affiliate_content_with_gemini(
    product_name: str,
    channel: str = "",
    tone: str = "review",
    style: str = "veo3_kol_vi",
    image_input = None
) -> dict:
    """
    Sử dụng trí tuệ nhân tạo Google Gemini để:
    1. Đọc hiểu 100% bản chất sản phẩm và QUAN SÁT ẢNH THỰC TẾ (nếu có ảnh).
    2. Tự động trích xuất Tên sạch, Tính năng nổi bật & Lợi ích mang lại.
    3. Viết kịch bản video TikTok 6 câu đỉnh cao, chuyển đổi cao theo đúng tông giọng.
    4. Soạn Prompt Muse.ai bám sát 100% chi tiết ảnh thực tế, chuyển động trơn tru xuyên suốt, KHÔNG lặp lại, KHÔNG biến dạng sang sản phẩm khác.
    """
    api_key = get_gemini_api_key()
    
    # Nếu chưa có Key, fallback ngay sang bộ máy cục bộ
    if not api_key:
        feat, bene = local_feat_bene(product_name, channel)
        script = local_script_gen(channel, {"product_name": product_name, "feature": feat, "benefit": bene}, tone=tone)
        prompt = local_muse_prompt(product_name, feat, style=style)
        caption = local_post_caption(product_name, feat, bene, channel=channel)
        return {
            "source": "local",
            "clean_product_name": product_name.split(",")[0].split("-")[0].strip(),
            "category": local_detect_cat(product_name, channel),
            "feature": feat,
            "benefit": bene,
            "script_sentences": script,
            "muse_prompt": prompt,
            "post_caption": caption
        }

    tone_descriptions = {
        "review": "Tông giọng trải nghiệm thực tế, chân thật, tự nhiên, gần gũi như một người bạn thân giới thiệu đồ tốt.",
        "sale": "Tông giọng năng động, giục giã mua hàng, thông báo deal hời độc quyền, kêu gọi săn ngay kẻo lỡ.",
        "luxury": "Tông giọng tinh tế, quý phái, sang trọng, tôn vinh khí chất và đẳng cấp của người sử dụng."
    }
    tone_guide = tone_descriptions.get(tone, tone_descriptions["review"])

    if style == "veo3_kol_vi":
        muse_prompt_section = """QUY TẮC ĐẶC BIỆT CHO "muse_prompt" (PROMPT VEO 3 – VIDEO REVIEW SẢN PHẨM CHÂN THỰC BẰNG TIẾNG VIỆT):
Người dùng yêu cầu "muse_prompt" phải viết HOÀN TOÀN BẰNG TIẾNG VIỆT theo đúng cấu trúc chuyên nghiệp sau để gửi vào Google Flow / Veo 3:

**PROMPT VEO 3 – VIDEO REVIEW SẢN PHẨM CHÂN THỰC**

Tạo video review sản phẩm [Tên sản phẩm thực tế sát ảnh gốc] theo phong cách TikTok Affiliate, tỷ lệ dọc 9:16, thời lượng khoảng 15–30 giây.

**NHÂN VẬT:**
Một cô gái Việt Nam khoảng 25–30 tuổi, ngoại hình ưa nhìn, gương mặt tự nhiên, làn da chân thực, biểu cảm thân thiện, nụ cười tự nhiên. Trang phục hiện đại, phù hợp với sản phẩm.

**BỐI CẢNH:**
[Không gian nhà ở Việt Nam hiện đại, sạch sẽ, ánh sáng tự nhiên phù hợp với sản phẩm thực tế], tạo cảm giác gần gũi như một người thật đang quay video review tại nhà.

**SẢN PHẨM:**
Sử dụng chính xác sản phẩm từ hình ảnh tham chiếu được cung cấp. Giữ nguyên kiểu dáng, màu sắc thực tế quan sát được từ ảnh, kích thước tương đối, logo/nhãn mác và các chi tiết thiết kế. Không tự ý thay đổi hoặc sáng tạo lại sản phẩm.

**HÀNH ĐỘNG:**
- Nhân vật cầm sản phẩm bằng hai tay một cách tự nhiên.
- Nhìn vào camera và bắt đầu giới thiệu.
- Đưa sản phẩm lại gần camera để người xem quan sát rõ [chi tiết thực tế của sản phẩm].
- [Mô tả cụ thể 1-2 thao tác trực tiếp với sản phẩm để minh họa công dụng sát thực tế].
- Thể hiện biểu cảm chân thực khi trải nghiệm.
- Kết thúc bằng nụ cười và lời giới thiệu thân thiện.

**GÓC QUAY:**
Kết hợp góc quay trung cảnh, cận cảnh khuôn mặt và cận cảnh sản phẩm. Camera chuyển động mượt mà, giống video được quay bằng điện thoại hoặc máy quay chuyên nghiệp.

**GIỌNG NÓI:**
Giọng nữ Việt Nam tự nhiên, rõ ràng, thân thiện, nói chuyện như đang chia sẻ trải nghiệm với bạn bè (kèm 1-2 câu thoại review ngắn tự nhiên khớp sản phẩm). Khẩu hình miệng phải khớp chính xác với lời thoại tiếng Việt.

**CHẤT LƯỢNG:**
Hình ảnh người thật, chuyển động cơ thể tự nhiên, bàn tay đúng cấu trúc giải phẫu, ánh sáng chân thực, độ chi tiết cao.

**KHÔNG ĐƯỢC:**
Không hoạt hình, không khuôn mặt giả, không da nhựa, không biến dạng bàn tay, không thừa ngón tay, không thay đổi sản phẩm, không chữ chạy trên màn hình, không phụ đề, không watermark."""
        muse_prompt_json_desc = "Toàn bộ nội dung prompt tiếng Việt theo đúng cấu trúc **PROMPT VEO 3 – VIDEO REVIEW SẢN PHẨM CHÂN THỰC** ở trên (từ '**PROMPT VEO 3...' đến hết '**KHÔNG ĐƯỢC:**...')"
    else:
        muse_prompt_section = """QUY TẮC ĐẶC BIỆT CHO "muse_prompt" (TẠO PROMPT VIDEO THEO ĐÚNG ĐỊNH DẠNG CHATGPT TIKTOK AFFILIATE CHUYÊN NGHIỆP):
Người dùng yêu cầu prompt tạo video phải tuân theo cấu trúc phân cảnh chi tiết (Scene-by-scene storyboard) kiểu ChatGPT để gửi tới các AI Video Generator (Google Flow Veo, Kling, Runway, Luma, Sora):

CẤU TRÚC BẮT BUỘC CỦA "muse_prompt":
Create a highly realistic TikTok product review video for a **[Tên sản phẩm tiếng Anh chính xác kèm thông số/dung tích/chất liệu]**, designed to maximize viewer engagement and TikTok affiliate conversions.

**Video style:**
- Vertical 9:16 format, 4K realistic quality.
- Authentic UGC product review style.
- [Bối cảnh cụ thể phù hợp sản phẩm tại Việt Nam: Bright, modern Vietnamese home kitchen cho đồ gia dụng phòng bếp; Cozy modern Vietnamese living room/bedroom cho thiết bị gia đình; Chic modern Vietnamese bedroom and wardrobe cho thời trang; Pristine aesthetic vanity with natural morning light cho mỹ phẩm; Clean modern minimalist desk setup with ambient warm backlighting cho đồ công nghệ].
- Natural lighting, realistic textures and reflections.
- Professional commercial cinematography mixed with handheld smartphone footage.
- Fast-paced editing, smooth transitions and attractive close-up shots.
- The product must remain visually consistent throughout the video.

**Scene 1 – Attention-grabbing hook (0–3 seconds):**
Show [Mô tả cảnh mở đầu bắt mắt trên bệ bếp / bàn / không gian sống, một bàn tay đưa vào tương tác hoặc nhấc sản phẩm lên].
Camera: Quick cinematic close-up.
On-screen text: "[Câu giật tít ngắn gọn viết hoa bằng tiếng Việt, ví dụ: ẤM SIÊU TỐC CHƯA ĐẾN 200K?]"

**Scene 2 – Product introduction (3–7 seconds):**
Show [Giới thiệu cận cảnh và tổng thể sản phẩm từ nhiều góc độ, làm nổi bật chất liệu, màu sắc thực tế, kiểu dáng và độ hoàn thiện tinh xảo].
Camera: Slow rotating product showcase.
On-screen text: "[Tên sản phẩm ngắn gọn – Điểm nhấn thiết kế nổi bật]"

**Scene 3 – [Tên tính năng 1 / Trình diễn dung tích hoặc chất liệu] (7–12 seconds):**
Show [Đôi bàn tay thực hiện thao tác chứng minh tính năng 1, ví dụ rót nước vào ấm, kiểm tra độ co giãn vải, thử độ mịn serum, cắm thử dây cáp...].
Camera: Close-up of action.
On-screen text: "[Lợi ích thực tế 1 bằng tiếng Việt]"

**Scene 4 – [Tên công năng vận hành / Trình diễn hiệu quả thực tế] (12–18 seconds):**
Show [Sản phẩm hoạt động trong thực tế với hiệu ứng vật lý chân thật: nước sôi bốc hơi nhẹ, vải tôn dáng khi mặc, thẩm thấu nhanh trên da, sạc pin hiển thị đèn led...].
Camera: Close-up during operation.
On-screen text: "[Công năng chính và sự tiện lợi hàng ngày bằng tiếng Việt]"

**Scene 5 – [Tính năng tiện ích / An toàn / Điểm cộng độc đáo] (18–23 seconds):**
Show [Tính năng thuyết phục người mua: tự động ngắt điện an toàn, đường may kép chắc chắn, chống trôi nước, cổng kết nối bọc dù bền bỉ...].
Camera: Focused demonstration shot.
On-screen text: "[Điểm nhấn chốt đơn bằng tiếng Việt]"

**Scene 6 – Final product showcase and CTA (23–30 seconds):**
Show [Kết quả mãn nhãn sau khi sử dụng: rót nước sôi pha trà/mì, diện đồ tự tin trước gương, làn da mịn màng, góc bàn làm việc gọn gàng + Hero shot sản phẩm tuyệt đẹp].
Camera: Hero beauty shot pull-back.
On-screen text: "[Một câu khen ngợi sản phẩm]
Nhấn vào giỏ hàng để xem giá nhé!"

**Important requirements:**
- Realistic product appearance and accurate proportions, 100% strict visual fidelity to the reference image.
- Strictly faceless showcase with NO human face visible (hands interacting or demonstrating only).
- Do not invent product certifications, safety claims or technical specifications.
- No exaggerated speed or unrealistic visual effects.
- No distorted hands, extra fingers or warped product geometry.
- Make the video look like a genuine customer review rather than an obvious advertisement.
- Vietnamese subtitles must be clear, correctly spelled and easy to read."""
        muse_prompt_json_desc = "Toàn bộ nội dung prompt tạo video tiếng Anh theo đúng cấu trúc chuẩn ChatGPT ở trên (từ 'Create a highly realistic TikTok product review video for a **...' đến hết '**Important requirements:**...')"

    system_prompt = f"""Bạn là một chuyên gia Copywriter và Đạo diễn sáng tạo hàng đầu cho video Affiliate TikTok / Facebook Reels triệu view tại Việt Nam.

Nhiệm vụ của bạn là phân tích sản phẩm sau đây và tạo ra trọn bộ nội dung video hoàn hảo:
- TÊN HOẶC TIÊU ĐỀ SẢN PHẨM: "{product_name}"
- KÊNH / NGÀNH HÀNG: "{channel}"
- TÔNG GIỌNG KỊCH BẢN: {tone_guide}
- PHONG CÁCH QUAY VIDEO: {style}

HÃY ĐỌC HIỂU ĐÚNG 100% BẢN CHẤT SẢN PHẨM & QUAN SÁT ẢNH ĐÍNH KÈM (NẾU CÓ):
- Nếu có ảnh đính kèm: Hãy nhìn kỹ bức ảnh để nhận diện chính xác loại sản phẩm, màu sắc thực tế, kiểu dáng, chất liệu, đường viền và nhãn mác.
- Tuyệt đối KHÔNG nhầm lẫn sản phẩm! Nếu là nồi cơm thì tập trung vào nồi cơm và chất lượng cơm; nếu là chảo thì nói về độ chống dính; nếu là áo thun thì nói về vải và form áo; nếu là kem chống nắng thì nói về chống tia UV và kiềm dầu. Chỉ khi sản phẩm thực sự là Áo Dài thì mới nhắc đến áo dài.
- Loại bỏ các từ rác SEO Shopee như [FREESHIP XTRA], [CHÍNH HÃNG], mã sản phẩm... để lấy tên sạch đẹp.

{muse_prompt_section}

QUY TẮC ĐẶC BIỆT CHO "post_caption" (VIẾT BÀI ĐĂNG TIKTOK / FACEBOOK CHUẨN VIRAL & CHUYÊN NGHIỆP):
Bạn phải viết nội dung bài đăng TikTok (caption) chuẩn UGC review theo đúng cấu trúc cuốn hút, chi tiết và chuyên nghiệp sau:
- Dòng 1: [Icon phù hợp với sản phẩm] [Câu hook ngắn mở đầu tự nhiên, đánh trúng cảm xúc/nhu cầu đời sống]
- Dòng 2: Cách 1 dòng trống. [Tên sản phẩm sạch]:
- Dòng 3: 4 dòng gạch đầu dòng với icon ✅ nêu bật thông số kỹ thuật (công suất, dung tích, chất liệu...), công năng thực tế, tính đa năng và độ tiện dụng khi dùng trong gia đình.
- Dòng 4: Cách 1 dòng trống. [1 câu nhận xét / gợi ý thân thiện cho người dùng mục tiêu, ví dụ: 'Ai hay nấu ăn tại nhà thì tham khảo thử nhé!' hoặc 'Bác nào đang tìm... thì tham khảo thử nhé!'].
- Dòng 5: Cách 1 dòng trống. '🛒 Sản phẩm có trong giỏ hàng!'
- Dòng 6: Cách 1 dòng trống. Bộ hashtag: #xuhuong #review #dogiadung (nếu thời trang thì #thoitrang, mỹ phẩm thì #mypham).

YÊU CẦU ĐẦU RA JSON CHUẨN XÁC VỚI CÁC TRƯỜNG SAU:
{{
  "clean_product_name": "Tên sản phẩm sạch, ngắn gọn (dưới 40 ký tự)",
  "category": "fashion, beauty, tech, hoặc home",
  "feature": "1 câu ngắn gọn nêu bật chất liệu/công nghệ/đặc tính vượt trội nhất (chữ thường, chuẩn tiếng Việt cho giọng đọc AI)",
  "benefit": "1 câu ngắn gọn nêu bật lợi ích thực tế và cảm giác khi sử dụng (chữ thường, chuẩn tiếng Việt cho giọng đọc AI)",
  "script_sentences": [
    "Câu thoại 1 mở đầu cuốn hút người xem (CHỈ VIẾT LỜI THOẠI ĐỌC, TUYỆT ĐỐI KHÔNG thêm chữ 'Câu 1:' hay số thứ tự)",
    "Câu thoại 2 giới thiệu tên sản phẩm sạch và tạo sự tò mò",
    "Câu thoại 3 nêu điểm nhấn ấn tượng nhất về chất liệu, thông số hoặc công nghệ",
    "Câu thoại 4 chia sẻ trải nghiệm thực tế khi sử dụng và công năng vượt trội",
    "Câu thoại 5 lý do vì sao món đồ này là chân ái",
    "Câu thoại 6 kêu gọi hành động (CTA) bấm vào giỏ hàng góc trái màn hình"
  ],
  "muse_prompt": "{muse_prompt_json_desc}",
  "post_caption": "Toàn bộ bài viết đăng TikTok hoàn chỉnh theo đúng cấu trúc chuẩn ở trên (từ icon câu hook, tên sản phẩm, 4 gạch đầu dòng ✅, câu gợi ý thân thiện, '🛒 Sản phẩm có trong giỏ hàng!' đến hashtag #xuhuong #review #dogiadung)"
}}

LƯU Ý QUAN TRỌNG CHO KỊCH BẢN ĐỌC:
- TUYỆT ĐỐI KHÔNG ĐƯỢC thêm bất kỳ tiền tố nào như 'Câu 1:', 'Câu 2:', '[Hook]:', '1.', '2.' vào các câu trong script_sentences!
- Kịch bản được nạp trực tiếp vào giọng đọc AI để phát trong video TikTok, nên mỗi dòng CHỈ CHỨA DUY NHẤT LỜI THOẠI NÓI TỰ NHIÊN.
- Viết bằng tiếng Việt tự nhiên, không dùng ký tự đặc biệt (*, #, _, -).
- Đọc số và đơn vị tự nhiên (ví dụ: 100% -> một trăm phần trăm, 50ml -> năm mươi mi li lít, 2m -> hai mét).
- Trả về DUY NHẤT một chuỗi JSON hợp lệ, không kèm văn bản giải thích nào khác ngoài JSON.
"""

    client = genai.Client(api_key=api_key)
    last_err = ""

    # Chuẩn bị payload nội dung: Văn bản nhắc nhở + Ảnh đính kèm (nếu có)
    contents_payload = [system_prompt]
    if image_input is not None:
        try:
            if isinstance(image_input, str) and os.path.exists(image_input):
                from PIL import Image
                contents_payload.append(Image.open(image_input))
            elif hasattr(image_input, "convert"):
                contents_payload.append(image_input)
        except Exception as img_err:
            print(f"[GeminiEngine] Không thể nạp ảnh đính kèm: {img_err}")

    # Thử tuần tự các model ứng viên cho đến khi thành công
    for model_name in CANDIDATE_MODELS:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=contents_payload,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.7
                )
            )
            raw_text = resp.text.strip()
            
            # Xử lý chuỗi JSON nếu có bao quanh bởi markdown codeblocks
            if raw_text.startswith("```"):
                raw_text = re.sub(r"^```(?:json)?\s*", "", raw_text)
                raw_text = re.sub(r"\s*```$", "", raw_text)
            
            result = json.loads(raw_text)
            
            # Đảm bảo có đủ các trường cần thiết
            if "script_sentences" not in result or len(result["script_sentences"]) < 4:
                raise ValueError("Kịch bản sinh ra không đủ câu")
                
            # Làm sạch triệt để các tiền tố "Câu 1:", "1.", "[Hook]" nếu AI vô tình sinh ra
            cleaned_sentences = []
            prefix_pattern = r'^(?:\d+[\.\:\)\-]\s*|câu\s*\d+\s*[:\.\-–—]?\s*|\[.*?\]\s*|cảnh\s*\d+\s*[:\.\-–—]?\s*|phần\s*\d+\s*[:\.\-–—]?\s*|[:;–—\-_|\.\,\s]+)+'
            for s in result["script_sentences"]:
                clean_s = re.sub(prefix_pattern, '', str(s), flags=re.IGNORECASE).strip()
                if clean_s:
                    cleaned_sentences.append(clean_s)
            result["script_sentences"] = cleaned_sentences

            # Đảm bảo trường post_caption luôn có dữ liệu chuẩn đẹp
            if "post_caption" not in result or not str(result["post_caption"]).strip():
                result["post_caption"] = local_post_caption(
                    result.get("clean_product_name", product_name),
                    result.get("feature", ""),
                    result.get("benefit", ""),
                    channel=channel
                )

            result["source"] = f"gemini ({model_name})"
            result["model"] = model_name
            return result

        except Exception as e:
            last_err = str(e)
            print(f"[GeminiEngine] Model {model_name} gặp sự cố ({e}), đang thử model tiếp theo...")
            continue

    # Nếu tất cả các model Gemini đều lỗi (hoặc mất mạng), tự động fallback sang bộ máy cục bộ
    print(f"[GeminiEngine] Toàn bộ model Gemini không phản hồi ({last_err}), chuyển sang bộ máy cục bộ.")
    feat, bene = local_feat_bene(product_name, channel)
    script = local_script_gen(channel, {"product_name": product_name, "feature": feat, "benefit": bene}, tone=tone)
    prompt = local_muse_prompt(product_name, feat, style=style)
    caption = local_post_caption(product_name, feat, bene, channel=channel)
    return {
        "source": f"local_fallback (Lỗi API: {last_err[:50]})",
        "clean_product_name": product_name.split(",")[0].split("-")[0].strip(),
        "category": local_detect_cat(product_name, channel),
        "feature": feat,
        "benefit": bene,
        "script_sentences": script,
        "muse_prompt": prompt,
        "post_caption": caption
    }
