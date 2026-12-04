import re
import os
import sys

def has_word(kw: str, text: str) -> bool:
    """Kiểm tra từ khóa với ranh giới từ để tránh nhầm (ví dụ: 'mic' không bị dính vào 'ceramic')"""
    if len(kw.split()) == 1 and len(kw) <= 5:
        pattern = r'(?<!\w)' + re.escape(kw) + r'(?!\w)'
        return bool(re.search(pattern, text))
    return kw in text

def detect_product_category(product_name: str, channel: str = "") -> str:
    """
    Phân loại sản phẩm thông minh:
    - ƯU TIÊN SỐ 1: Quét từ khóa trong chính Tên Sản Phẩm trước để đảm bảo chính xác 100%.
    - Chỉ khi tên sản phẩm không rõ ràng mới tham khảo Kênh được chọn ở thanh bên.
    """
    p_lower = product_name.strip().lower()

    # 1. Đồ Gia Dụng & Tiện Ích Đời Sống (Bắt đồ gia dụng bếp, nồi, chảo sớm)
    home_kw = [
        "nồi", "chảo", "bếp", "hút bụi", "lau nhà", "bình", "ly", "cốc", 
        "máy xay", "máy ép", "ấm", "nồi chiên", "hộp", "kệ", "giá treo", "đèn", "quạt", 
        "máy lọc", "khăn", "chăn", "ga", "gối", "gia dụng", "dao", "thớt", "bình giữ nhiệt"
    ]
    for kw in home_kw:
        if has_word(kw, p_lower):
            return "home"

    # 2. Mỹ Phẩm & Chăm Sóc Sắc Đẹp
    beauty_kw = [
        "son", "serum", "kem", "chống nắng", "cushion", "phấn", "nước hoa", 
        "sữa rửa mặt", "toner", "tẩy trang", "dưỡng ẩm", "trắng da", "mụn", 
        "mặt nạ", "body", "mascara", "eyeliner", "dầu gội", "sữa tắm", "mỹ phẩm", "collagen", "nước tẩy trang"
    ]
    for kw in beauty_kw:
        if has_word(kw, p_lower):
            return "beauty"

    # 3. Đồ Công Nghệ & Phụ Kiện
    tech_kw = [
        "loa", "tai nghe", "bluetooth", "sạc", "pin", "cáp", "dây sạc", "ốp", "cường lực", 
        "chuột", "bàn phím", "keyboard", "mouse", "đồng hồ", "smartwatch", "máy tính", "laptop", 
        "màn hình", "điện thoại", "mic", "micro", "tripod", "gimbal", "công nghệ", "usb", "hub", "thẻ nhớ"
    ]
    for kw in tech_kw:
        if has_word(kw, p_lower):
            return "tech"

    # 4. Thời Trang & Trang Phục, Phụ Kiện Thời Trang
    fashion_kw = [
        "áo dài", "áo", "đầm", "váy", "quần", "set đồ", "chân váy", "sơ mi", 
        "khoác", "blazer", "vest", "gấm", "lụa", "tơ", "len", "nỉ", "hoodie", 
        "túi xách", "túi", "balo", "ví", "giày", "dép", "sandal", "sneaker", "nón", "mũ", 
        "bikini", "nội y", "đồ lót", "thời trang", "polo", "jean", "jeans", "croptop"
    ]
    for kw in fashion_kw:
        if has_word(kw, p_lower):
            return "fashion"

    # Nếu tên sản phẩm không chứa từ khóa đặc trưng, mới dựa theo Kênh người dùng chọn
    ch_lower = channel.lower()
    if "thời trang" in ch_lower:
        return "fashion"
    if "mỹ phẩm" in ch_lower or "làm đẹp" in ch_lower:
        return "beauty"
    if "gia dụng" in ch_lower or "nhà" in ch_lower:
        return "home"
        
    return "home"

def clean_copy_text(text: str) -> str:
    """Loại bỏ ký tự đặc biệt, chuẩn hóa chữ cái tiếng Việt thường cho TTS"""
    t = re.sub(r'[\*\#\_\[\]\(\)\{\}\<\>\@\$\%\^\&\+\=\|\/\~\`]', ' ', text)
    t = re.sub(r'\s+', ' ', t).strip().lower()
    return t

def auto_generate_features_and_benefits(product_name: str, channel: str = ""):
    """
    Tự động phân tích sản phẩm và tạo ra 1 cặp Ưu điểm (Feature) & Lợi ích (Benefit) chuẩn copywriter.
    Xác định chính xác từng tiểu loại sản phẩm, đánh thẳng vào thông số thực tế, không nói lan man!
    """
    clean_name = product_name.strip().lower()
    category = detect_product_category(clean_name, channel)

    # ==========================================
    # 1. NGÀNH HÀNG: THỜI TRANG & PHỤ KIỆN
    # ==========================================
    if category == "fashion":
        is_aodai = "áo dài" in clean_name or "ao dai" in clean_name or "cách tân" in clean_name
        is_gam = "gấm" in clean_name or "tơ tằm" in clean_name or "hoa nổi" in clean_name
        
        if is_aodai:
            mat = "chất liệu gấm hoa nổi phối tơ tằm dệt cao cấp" if is_gam else "chất vải lụa tơ tằm mềm mượt thướt tha"
            feature = f"{mat}, form suông cách tân chuẩn dáng truyền thống che khuyết điểm cực khéo"
            benefit = "mặc tôn dáng quý phái sang trọng, tự tin rạng rỡ khi đi chúc tết, du xuân hay dự tiệc dạm ngõ"
        elif "thun" in clean_name or "phông" in clean_name or "polo" in clean_name or "t-shirt" in clean_name or "croptop" in clean_name:
            feature = "chất cotton một trăm phần trăm co giãn bốn chiều, thấm hút mồ hôi tốt, không bai dão không xù lông"
            benefit = "mặc thoáng mát dễ chịu suốt cả ngày, lên form suông trẻ trung năng động cực kỳ dễ mix đồ"
        elif "sơ mi" in clean_name:
            feature = "chất vải thô lụa mềm mịn chống nhăn, cổ áo đứng form chỉn chu từng đường kim mũi chỉ"
            benefit = "toát lên phong thái thanh lịch trang nhã, mặc đi làm công sở hay đi gặp gỡ đối tác đều cực kỳ sang"
        elif "đầm" in clean_name or "váy" in clean_name or "chân váy" in clean_name:
            feature = "chất vải voan tơ mềm mại thướt tha, đường chiết eo tinh tế hack dáng đôi chân dài miên man"
            benefit = "tôn trọn ba vòng cuốn hút, thu hút mọi ánh nhìn trong từng bước đi dạo phố hay dự tiệc"
        elif "quần" in clean_name or "jean" in clean_name or "kaki" in clean_name or "short" in clean_name:
            feature = "cạp cao ôm bụng giấu mỡ thừa, ống suông đứng chuẩn form không nhăn không xù lông"
            benefit = "hack dáng chân thon dài miên man, mặc đi làm hay đi chơi cả ngày vẫn êm ái thoải mái"
        elif "khoác" in clean_name or "blazer" in clean_name or "vest" in clean_name or "hoodie" in clean_name or "cardigan" in clean_name:
            feature = "lớp lót lụa mềm mượt, đệm vai đứng form tôn dáng chuẩn phong cách thời thượng"
            benefit = "nâng tầm diện mạo sang trọng tức thì, phối cùng đồ nào cũng toát lên thần thái cuốn hút"
        elif "giày" in clean_name or "dép" in clean_name or "sandal" in clean_name or "sneaker" in clean_name:
            feature = "đế cao su đúc nguyên khối chống trơn trượt, đệm lót êm ái đàn hồi tốt không lo đau mỏi chân"
            benefit = "bước đi êm ái nhẹ nhàng suốt cả ngày, kiểu dáng thời thượng phối cùng trang phục nào cũng đẹp"
        elif "túi" in clean_name or "balo" in clean_name or "ví" in clean_name:
            feature = "da pu cao cấp chống thấm nước, khóa kéo kim loại mạ tĩnh điện sáng bóng và bền bỉ"
            benefit = "nhiều ngăn chứa đồ tiện lợi gọn gàng, tôn lên vẻ ngoài sang trọng và đẳng cấp cho người dùng"
        else:
            feature = "chất vải mềm mịn thoáng mát, form dáng thời thượng trẻ trung, tỉ mỉ từng đường kim mũi chỉ"
            benefit = "lên form cực kỳ tôn dáng, dễ dàng mix đồ và mang lại sự tự tin thoải mái trong mọi hoạt động"

    # ==========================================
    # 2. NGÀNH HÀNG: MỸ PHẨM & LÀM ĐẸP
    # ==========================================
    elif category == "beauty":
        if "chống nắng" in clean_name:
            feature = "chỉ số chống nắng spf năm mươi cộng, kết cấu mỏng nhẹ nâng tone trắng hồng kiềm dầu suốt tám tiếng"
            benefit = "bảo vệ da tối ưu không lo sạm nám lão hóa, lớp finish mịn màng không hề lộ vân kem hay bết dính"
        elif "son" in clean_name:
            feature = "chất son kem lì mịn mướt như nhung, màu lên chuẩn đét và bền màu lâu trôi sau ăn uống"
            benefit = "đôi môi luôn căng mọng quyến rũ không lo khô môi, tôn da trắng sáng rạng rỡ tức thì"
        elif "serum" in clean_name or "tinh chất" in clean_name:
            feature = "tinh chất cô đặc thẩm thấu sâu đa tầng, bảng thành phần lành tính an toàn cho mọi loại da"
            benefit = "cải thiện làn da căng bóng mịn màng, mờ thâm nám và phục hồi da khỏe khoắn chỉ sau hai tuần"
        elif "sữa rửa mặt" in clean_name:
            feature = "độ ph năm chấm năm dịu nhẹ chuẩn y khoa, bọt siêu mịn làm sạch sâu bã nhờn mà không gây khô da"
            benefit = "da sạch thoáng mịn màng, ngừa mụn hiệu quả và giữ hàng rào bảo vệ da luôn khỏe mạnh"
        elif "nước hoa" in clean_name or "body mist" in clean_name:
            feature = "ba tầng hương thơm sang trọng quyến rũ, độ lưu hương bền bỉ suốt tám đến mười hai tiếng"
            benefit = "tỏa hương tinh tế cuốn hút, tạo dấu ấn cá nhân sang trọng tự tin trong mọi cuộc gặp gỡ"
        elif "dưỡng ẩm" in clean_name or "kem dưỡng" in clean_name or "body" in clean_name:
            feature = "công thức dưỡng ẩm chuyên sâu, khóa ẩm đa tầng và làm mềm mịn vùng da khô ráp"
            benefit = "nuôi dưỡng làn da ẩm mượt căng mọng, chống nứt nẻ và làm chậm quá trình lão hóa da"
        elif "gội" in clean_name or "tắm" in clean_name or "tóc" in clean_name:
            feature = "chiết xuất thảo mộc tự nhiên lành tính, làm sạch dịu nhẹ và lưu hương thơm ngát suốt ngày dài"
            benefit = "tóc bồng bềnh suôn mượt giảm gãy rụng, da dẻ mịn màng sạch thoáng thư giãn sảng khoái"
        else:
            feature = "chiết xuất thành phần thiên nhiên lành tính, dưỡng chất thẩm thấu nhanh không gây bết rít"
            benefit = "chăm sóc da căng mịn rạng ngời từ sâu bên trong, an tâm dùng cho cả làn da nhạy cảm"

    # ==========================================
    # 3. NGÀNH HÀNG: ĐỒ CÔNG NGHỆ / PHỤ KIỆN
    # ==========================================
    elif category == "tech":
        if "bàn phím" in clean_name or "keyboard" in clean_name:
            feature = "phím bấm cơ học đầm tay êm ái, cấu trúc gasket mount tiêu âm kèm đèn led rgb sống động"
            benefit = "gõ phím siêu sướng tay không lo mỏi, âm thanh đầm chắc mượt mà nâng tầm góc làm việc"
        elif "chuột" in clean_name or "mouse" in clean_name:
            feature = "form cầm công thái học chống mỏi cổ tay, mắt đọc quang học chuẩn xác và click chuột êm ái"
            benefit = "thao tác mượt mà chuẩn xác từng milimet, không gây tiếng ồn khó chịu khi làm việc ban đêm"
        elif "màn hình" in clean_name:
            feature = "độ phân giải sắc nét, tần số quét cao mượt mà và tấm nền ips chống chói bảo vệ mắt"
            benefit = "hình ảnh sống động chân thực từng chi tiết, làm việc hay xem phim giải trí đều cực kỳ mãn nhãn"
        elif "loa" in clean_name:
            feature = "âm thanh đa hướng công suất lớn, âm bass trầm ấm và chống nước chuẩn ipx"
            benefit = "khuấy động mọi bữa tiệc âm nhạc, kích thước nhỏ gọn mang đi dã ngoại hay chill trong phòng cực đã"
        elif "tai nghe" in clean_name:
            feature = "chống ồn chủ động anc, chất âm chân thực sống động và thời lượng pin lên đến ba mươi giờ"
            benefit = "nghe nhạc đắm chìm không lẫn tạp âm, đeo cả ngày êm ái không hề đau cấn tai"
        elif "sạc" in clean_name or "pin" in clean_name or "cáp" in clean_name:
            feature = "công nghệ sạc nhanh thông minh, chip tự ngắt an toàn chống chai pin chống cháy nổ"
            benefit = "rút ngắn một nửa thời gian sạc, yên tâm vi vu ra ngoài cả ngày không lo điện thoại cạn pin"
        elif "bao da" in clean_name or "ốp" in clean_name or "cường lực" in clean_name:
            feature = "chất liệu cao cấp chống sốc bốn góc, gờ cao bảo vệ màn hình và camera chống trầy xước"
            benefit = "bảo vệ thiết bị an toàn tuyệt đối khi va đập, cầm nắm êm ái chống trơn trượt"
        elif "tripod" in clean_name or "gimbal" in clean_name or "giá đỡ" in clean_name:
            feature = "khung hợp kim nhôm cứng cáp chống rung lắc, khớp xoay ba trăm sáu mươi độ linh hoạt"
            benefit = "quay chụp video sắc nét mượt mà không rung tay, livestream rảnh tay vô cùng tiện lợi"
        else:
            feature = "kết nối thông minh độ nhạy cao, vật liệu hợp kim và nhựa abs bền bỉ chịu lực tốt"
            benefit = "nâng tầm trải nghiệm làm việc và giải trí hàng ngày, thao tác nhanh nhạy tiện lợi"

    # ==========================================
    # 4. NGÀNH HÀNG: GIA DỤNG & TIỆN ÍCH
    # ==========================================
    else:
        # Phân biệt rõ Nồi Cơm vs Nồi Chiên vs Chảo vs Bếp vs Nồi Áp Suất!
        if "cơm" in clean_name:
            feature = "công nghệ nhiệt cao tần ih tuần hoàn, lòng nồi phủ men chống dính x-wall cao cấp"
            benefit = "cơm nấu chín đều dẻo thơm từng hạt giữ trọn dưỡng chất, giữ ấm suốt bốn mươi tám tiếng không khô"
        elif "chiên" in clean_name:
            feature = "công nghệ nhiệt đối lưu xoay tròn giúp món ăn chín giòn rụm bên ngoài mọng nước bên trong"
            benefit = "giảm đến tám mươi lăm phần trăm dầu mỡ bảo vệ sức khỏe, nấu nướng nhanh gọn nhàn tênh"
        elif "chảo" in clean_name:
            feature = "lòng chảo phủ men chống dính vân đá ceramic cao cấp, đáy từ dẫn nhiệt nhanh và đều"
            benefit = "chiên xào không lo dính chảo, tiết kiệm dầu ăn và lau chùi vệ sinh nhanh gọn chỉ trong ba giây"
        elif "bếp" in clean_name:
            feature = "công suất nấu cực lớn đun sôi nhanh, mặt kính cường lực chịu nhiệt chống trầy xước"
            benefit = "nấu nướng nhanh gấp đôi tiết kiệm điện năng, tính năng tự ngắt an toàn tuyệt đối khi quá nhiệt"
        elif "áp suất" in clean_name:
            feature = "áp suất cao khóa nhiệt thông minh, van xả an toàn tự động chống cháy khét"
            benefit = "ninh hầm xương thịt mềm nhừ nhanh gấp ba lần, giữ trọn vẹn vị ngọt tự nhiên và dinh dưỡng"
        elif "xay" in clean_name or "ép" in clean_name:
            feature = "lưỡi dao thép titan sắc bén, động cơ đồng công suất lớn xay nhuyễn mịn mọi nguyên liệu"
            benefit = "chế biến đồ uống sinh tố và nước ép sánh mịn trong ba mươi giây, dễ dàng tháo rời vệ sinh"
        elif "hút bụi" in clean_name:
            feature = "lực hút lốc xoáy cực mạnh, thiết kế không dây nhẹ tênh kèm nhiều đầu hút chuyên dụng"
            benefit = "dọn sạch lông thú cưng và bụi bẩn ở mọi ngóc ngách khe hẹp chỉ trong vài giây"
        elif "lau nhà" in clean_name:
            feature = "bàn lau xoay ba trăm sáu mươi độ, tự vắt ráo nước thông minh chỉ với một thao tác đẩy"
            benefit = "lau sạch gầm giường gầm tủ mà không cần cúi lưng hay chạm tay vào nước bẩn"
        elif "bình" in clean_name or "ly" in clean_name or "cốc" in clean_name:
            feature = "lõi inox ba linh bốn cao cấp không gỉ, giữ nhiệt nóng lạnh liên tục suốt mười hai tiếng"
            benefit = "luôn có sẵn đồ uống thơm ngon mát lạnh bất kể mùa hè hay mùa đông, nắp chống tràn tuyệt đối"
        elif "ấm" in clean_name:
            feature = "ruột inox ba linh bốn đúc nguyên khối, đun sôi nước siêu tốc chỉ trong ba phút"
            benefit = "luôn sẵn nước nóng pha trà pha sữa, rơ le tự ngắt an toàn tuyệt đối chống cháy nổ"
        elif "quạt" in clean_name:
            feature = "động cơ không chổi than vận hành êm ái, pin dung lượng lớn dùng liên tục cả ngày"
            benefit = "làm mát tức thì xua tan cái nóng bức, chạy êm ru không ồn giúp ngủ ngon sảng khoái"
        elif "đèn" in clean_name:
            feature = "ánh sáng led dịu nhẹ chống cận thị, nhiều chế độ sáng cảm ứng điều chỉnh linh hoạt"
            benefit = "bảo vệ thị lực tối ưu khi học tập làm việc, thiết kế hiện đại làm đẹp góc phòng"
        else:
            feature = "thiết kế thông minh nhỏ gọn, vật liệu cao cấp an toàn và độ bền vượt trội"
            benefit = "giúp cuộc sống gia đình tiện nghi nhàn tênh, tiết kiệm tối đa thời gian dọn dẹp hàng ngày"

    return clean_copy_text(feature), clean_copy_text(benefit)

VIDEO_STYLES = {
    "veo3_kol_vi": {
        "label": "👩 KOL Nữ Việt Nam Review Chân Thực (Prompt Veo 3 - Chuẩn Tiếng Việt)",
        "desc": "Cô gái Việt 25–30 tuổi cầm sản phẩm review tại nhà, góc quay trung/cận cảnh tự nhiên, khẩu hình tiếng Việt, không chữ/phụ đề/watermark."
    },
    "luxury_tvc": {
        "label": "🌟 TVC Quảng Cáo Sang Trọng (Luxury Editorial TVC - 4K 60fps)",
        "desc": "Ánh sáng studio cao cấp, chuyển động chậm mượt mà, tôn vinh chất liệu và chi tiết tinh xảo."
    },
    "golden_hour": {
        "label": "🌅 Ánh Nắng Hoàng Hôn Tự Nhiên (Golden Hour Cinematic)",
        "desc": "Ánh nắng xiên hoàng hôn ấm áp, bokeh lung linh, tôn da người mẫu và màu sắc cực thơ."
    },
    "festive_spring": {
        "label": "🌸 Không Gian Lễ Tết & Xuân Ấm Cúng (Festive Spring Ambiance)",
        "desc": "Không gian xuân sang trọng, hoa mai hoa đào mờ ảo phía sau, ấm cúng và rạng ngời."
    },
    "fashion_runway": {
        "label": "📸 Sàn Diễn Thời Trang & Lookbook Studio (Fashion Runway)",
        "desc": "Nền tối giản thanh lịch, đèn viền nghệ thuật (rim light), góc máy thời trang Paris/Milan."
    },
    "macro_detail": {
        "label": "🔍 Quay Cận Cảnh Chi Tiết & Chất Liệu (Macro Texture 8K)",
        "desc": "Cận cảnh 100mm, thấy rõ từng thớ vải, đường may, kim tuyến óng ánh và chi tiết tinh xảo."
    }
}

def compose_muse_video_prompt(
    product_name: str, 
    feature: str = "", 
    image_path: str = None,
    style: str = "luxury_tvc",
    channel: str = ""
) -> str:
    """
    Soạn thảo câu lệnh Prompt điện ảnh chuyên biệt theo phong cách phân cảnh ChatGPT (Scene-by-scene storyboard):
    - Dành cho Muse.ai, Kling, Runway, Luma, Sora.
    - Cấu trúc chuẩn: Video style, Scene 1 (Hook), Scene 2 (Intro), Scene 3 (Demo feature), Scene 4 (Operation), Scene 5 (Safety/Convenience), Scene 6 (CTA), Important requirements.
    - 100% Faceless product review (không lộ mặt, tập trung sản phẩm).
    """
    clean_p = product_name.strip()
    category = detect_product_category(clean_p, channel)
    short_name = clean_p.split(",")[0].split("-")[0].strip()[:60]
    p_lower = clean_p.lower()

    if style == "veo3_kol_vi":
        feat_hint = feature.strip() if feature else "thiết kế thực tế và công dụng nổi bật"
        if category == "fashion":
            outfit_setting = "Trang phục thanh lịch, gọn gàng phù hợp để thử và phối cùng sản phẩm. Không gian phòng khách hoặc góc gương phòng ngủ hiện đại, sạch sẽ, ánh sáng tự nhiên ban ngày."
            usage_action = f"Cầm {short_name} bằng hai tay một cách tự nhiên, đưa lại gần camera để thấy rõ chất liệu vải/đường may, sờ nhẹ hoặc ướm thử để minh họa form dáng thực tế."
        elif category == "beauty":
            outfit_setting = "Áo thun hoặc sơ mi nhẹ nhàng, tóc buộc gọn gàng. Không gian bàn trang điểm hoặc phòng tắm sáng sủa, sạch sẽ, ánh sáng tự nhiên ban ngày."
            usage_action = f"Cầm lọ/tuýp {short_name} bằng hai tay tự nhiên, đưa lại gần camera thấy rõ bao bì gốc, mở nắp thử nhẹ lên mu bàn tay để minh họa kết cấu ({feat_hint})."
        elif category == "tech":
            outfit_setting = "Trang phục năng động, trẻ trung, hiện đại. Không gian bàn làm việc tại nhà gọn gàng, sạch sẽ, ánh sáng tự nhiên ban ngày."
            usage_action = f"Cầm {short_name} bằng hai tay một cách tự nhiên, xoay nhẹ đưa lại gần camera để quan sát chi tiết cổng kết nối/nút bấm, rồi bật thử thao tác trực tiếp ({feat_hint})."
        else:
            outfit_setting = "Trang phục mặc nhà lịch sự, gọn gàng, trẻ trung. Không gian phòng bếp hoặc phòng khách nhà ở hiện đại, sạch sẽ, ánh sáng tự nhiên ban ngày."
            usage_action = f"Cầm {short_name} bằng hai tay một cách tự nhiên, đưa sản phẩm lại gần camera để người xem quan sát rõ bao bì và chi tiết thật, sau đó thao tác sử dụng trực tiếp minh họa công dụng ({feat_hint})."

        return (
            f"**PROMPT VEO 3 – VIDEO REVIEW SẢN PHẨM CHÂN THỰC ({short_name})**\n\n"
            f"Tạo video review sản phẩm **{short_name}** theo phong cách TikTok Affiliate, tỷ lệ dọc 9:16, thời lượng khoảng 15–30 giây.\n\n"
            f"**NHÂN VẬT:**\n"
            f"Một cô gái Việt Nam khoảng 25–30 tuổi, ngoại hình ưa nhìn, gương mặt tự nhiên, làn da chân thực, biểu cảm thân thiện, nụ cười tự nhiên. {outfit_setting}\n\n"
            f"**BỐI CẢNH:**\n"
            f"Không gian nhà ở hiện đại tại Việt Nam, sạch sẽ, ánh sáng tự nhiên, tạo cảm giác gần gũi như một người thật đang quay video review tại nhà.\n\n"
            f"**SẢN PHẨM:**\n"
            f"Sử dụng chính xác sản phẩm **{short_name}** từ hình ảnh tham chiếu được cung cấp. Giữ nguyên 100% kiểu dáng, màu sắc, kích thước tương đối, nhãn mác/logo và các chi tiết thiết kế. Không tự ý thay đổi hoặc sáng tạo lại sản phẩm.\n\n"
            f"**HÀNH ĐỘNG:**\n"
            f"- Nhân vật cầm {short_name} bằng hai tay một cách tự nhiên.\n"
            f"- Nhìn thẳng vào camera và bắt đầu giới thiệu thân thiện.\n"
            f"- {usage_action}\n"
            f"- Thể hiện biểu cảm hài lòng, chân thực khi trải nghiệm thực tế.\n"
            f"- Kết thúc bằng nụ cười rạng rỡ và lời khuyên mua hàng gần gũi.\n\n"
            f"**GÓC QUAY:**\n"
            f"Kết hợp góc quay trung cảnh, cận cảnh khuôn mặt và cận cảnh sản phẩm. Camera chuyển động mượt mà, giống video được quay bằng điện thoại hoặc máy quay chuyên nghiệp.\n\n"
            f"**GIỌNG NÓI:**\n"
            f"Giọng nữ Việt Nam tự nhiên, rõ ràng, thân thiện, nói chuyện như đang chia sẻ trải nghiệm thật với bạn bè về {short_name}. Khẩu hình miệng phải khớp chính xác với lời thoại tiếng Việt.\n\n"
            f"**CHẤT LƯỢNG:**\n"
            f"Hình ảnh người thật, chuyển động cơ thể tự nhiên, bàn tay đúng cấu trúc giải phẫu, ánh sáng chân thực, độ chi tiết cao.\n\n"
            f"**KHÔNG ĐƯỢC:**\n"
            f"Không hoạt hình, không khuôn mặt giả, không da nhựa, không biến dạng bàn tay, không thừa ngón tay, không thay đổi sản phẩm gốc, không chữ chạy trên màn hình, không phụ đề, không watermark."
        )

    # Style mapping
    style_lighting_map = {
        "luxury_tvc": "Directional soft studio key light, delicate golden rim reflections, pristine clean aesthetic backdrop, creamy shallow depth of field.",
        "golden_hour": "Warm natural golden hour sunlight streaming in at 45 degrees, soft amber lens flares, natural soft shadows, warm cinematic atmosphere.",
        "festive_spring": "Warm celebratory spring ambient lighting, soft luminous golden bokeh, vibrant festive warmth, subtle atmospheric glow.",
        "fashion_runway": "High-fashion editorial lighting, sculpted sharp rim light, minimalist chic architectural backdrop, Parisian lookbook aesthetic.",
        "macro_detail": "High-precision macro studio lighting with soft specular highlights tracking across authentic textures, weave patterns, and fine micro-details."
    }
    lighting_desc = style_lighting_map.get(style, style_lighting_map["luxury_tvc"])

    # 1. THỜI TRANG (fashion)
    if category == "fashion":
        is_accessory = any(x in p_lower for x in ["giày", "dép", "sandal", "sneaker", "túi", "balo", "ví", "đồng hồ"])
        if is_accessory:
            english_name = f"**{short_name} (Luxury Fashion Accessory)**"
            setting = "Chic, aesthetic Vietnamese minimalist fashion boutique with clean marble pedestals."
            scene1_visual = f"Show the exquisite {short_name} displayed on a clean marble surface with soft natural reflections. An elegant hand reaches in to touch and lift it."
            scene1_hook = f"{short_name.upper()} CHƯA ĐẾN 200K?"
            scene2_visual = f"Show the entire {short_name} from multiple 360 angles, highlighting its genuine texture, precision stitching, buckles, zipper, and authentic color."
            scene2_text = f"{short_name} – Thiết kế tinh tế & Sang trọng"
            scene3_visual = "An elegant hand demonstrates the texture, opening the compartments smoothly and showcasing the spacious interior and fine lining."
            scene3_text = "Chất liệu cao cấp – Cầm cực kỳ chắc tay"
            scene4_visual = "Showcase the accessory held naturally beside a stylish casual outfit in fluid, gentle motion."
            scene4_text = "Dễ phối đồ – Nổi bật mọi phong cách"
            scene5_visual = "Macro close-up on heavy-duty durable hardware, smooth glide zipper, and reinforced stitching."
            scene5_text = "Đường may tỉ mỉ – Bền đẹp theo thời gian"
            scene6_visual = f"Finish with an aesthetic hero beauty shot of the {short_name} resting gracefully on the vanity shelf."
        else:
            english_name = f"**{short_name} (Trendy Fashion Apparel)**"
            setting = "Chic modern Vietnamese bedroom and aesthetic wardrobe with warm morning sunlight."
            scene1_visual = f"Show the neatly styled {short_name} hanging on an aesthetic wooden hanger. An elegant hand gently lifts the fabric to reveal its drape."
            scene1_hook = f"{short_name.upper()} GIÁ HỜI FORM CỰC ĐẸP?"
            scene2_visual = f"Show the entire garment from 360 rotating angles on a faceless mannequin, highlighting collar, sleeve cut, silhouette, and authentic fabric color."
            scene2_text = f"{short_name} – Form dáng chuẩn xịn"
            scene3_visual = "Hands gently stretch and touch the fabric weave, clearly demonstrating premium softness, breathability, and bounce-back resilience."
            scene3_text = "Chất vải mềm mịn – Co giãn thoáng mát"
            scene4_visual = "Showcase the natural drape and fluid movement of the garment in motion, proving it stays completely wrinkle-free."
            scene4_text = "Mặc lên cực kỳ tôn dáng & nhẹ tênh"
            scene5_visual = "Close-up on double-stitched seams, precision hem, spotless buttons, and durable craftsmanship with zero loose threads."
            scene5_text = "Đường kim mũi chỉ sắc nét – Chuẩn từng milimet"
            scene6_visual = f"Finish with an attractive hero lookbook shot of the {short_name} in front of a minimalist full-length mirror (strictly faceless, outfit focus)."

    # 2. MỸ PHẨM / LÀM ĐẸP (beauty)
    elif category == "beauty":
        english_name = f"**{short_name} (Premium Skincare / Beauty)**"
        setting = "Pristine, aesthetic bathroom vanity with clean marble countertop and soft natural morning light."
        scene1_visual = f"Show the beautiful {short_name} bottle resting on a clean marble vanity with glistening water droplets and soft rim reflections. An elegant hand picks it up."
        scene1_hook = f"{short_name.upper()} ĐANG CỰC HOT CÓ GÌ ĐẶC BIỆT?"
        scene2_visual = f"Show the entire bottle from multiple angles, highlighting its sleek typography, precision pump/dropper, and authentic formula color."
        scene2_text = f"{short_name} – Thiết kế sang trọng & Tinh tế"
        scene3_visual = "Hand dispenses a silky drop of the formula onto the back of hand, demonstrating its rich, velvety, lightweight texture."
        scene3_text = "Kết cấu mỏng nhẹ – Thẩm thấu tức thì"
        scene4_visual = "Hand gently pats and glides the formula across the skin, showing fast absorption leaving a healthy dewy radiant glow with zero greasiness."
        scene4_text = "Cấp ẩm chuyên sâu – Da căng bóng mềm mịn"
        scene5_visual = "Demonstrate the formula's gentle, soothing nature, locking in moisture and leaving the skin feeling deeply nourished and refreshed."
        scene5_text = "Dịu nhẹ cho mọi loại da – Lành tính an toàn"
        scene6_visual = f"Finish with an aesthetic hero beauty shot of the {short_name} bottle placed beside fresh white flowers on the marble vanity."

    # 3. ĐỒ CÔNG NGHỆ / PHỤ KIỆN (tech)
    elif category == "tech":
        english_name = f"**{short_name} (Smart Tech Accessory / Device)**"
        setting = "Clean, modern minimalist desk setup with ambient warm backlighting and sleek peripherals."
        scene1_visual = f"Show the sleek {short_name} resting on a premium desk mat. An elegant hand smoothly picks it up to inspect."
        scene1_hook = f"{short_name.upper()} ĐÁNG MUA NHẤT PHÂN KHÚC?"
        scene2_visual = f"Show the device from multiple angles, highlighting its matte/metallic chassis, precision ports, buttons, and futuristic ergonomic design."
        scene2_text = f"{short_name} – Thiết kế công nghệ tinh xảo"
        scene3_visual = "Hand plugs in cable, presses the responsive button, or pairs the device smoothly with instant satisfying feedback."
        scene3_text = "Kết nối tức thì – Thao tác cực kỳ mượt"
        scene4_visual = "Show the device in active operation with subtle LED indicator glowing, delivering fast, efficient, and stable performance."
        scene4_text = "Hiệu năng mạnh mẽ – Ổn định bền bỉ"
        scene5_visual = "Highlight durability, reinforced build quality, compact portable form factor, and long-lasting endurance."
        scene5_text = "Nhỏ gọn tiện lợi – Đồng hành mọi lúc mọi nơi"
        scene6_visual = f"Finish with an attractive hero shot of the {short_name} seamlessly integrated into the clean modern workspace."

    # 4. ĐỒ GIA DỤNG / KHÁC (home)
    else:
        is_kettle = any(x in p_lower for x in ["ấm", "bình đun", "ấm siêu tốc", "kettle"])
        is_vacuum = any(x in p_lower for x in ["hút bụi", "nệm", "giường", "vacuum"])
        
        if is_kettle:
            english_name = f"**{short_name} (Stainless Steel Electric Kettle)**"
            setting = "Bright, modern Vietnamese home kitchen with clean countertops and natural morning light."
            scene1_visual = f"Show a beautiful {short_name} on a clean kitchen countertop. An elegant hand picks it up and places it near a cup."
            scene1_hook = "ẤM SIÊU TỐC CHƯA ĐẾN 200K?"
            scene2_visual = f"Show the entire kettle from multiple angles, highlighting its stainless steel body, modern design, ergonomic handle, lid and power base."
            scene2_text = f"{short_name} – Thiết kế inox sang trọng & Tiện dụng"
            scene3_visual = "Show a person filling the kettle with water and closing the lid securely, clearly demonstrating its generous capacity."
            scene3_text = "Dung tích lớn – Đun được nhiều nước một lần"
            scene4_visual = "Show the kettle operating on its power base. Capture subtle steam and realistic boiling water movement with glowing indicator light."
            scene4_text = "Đun nước nhanh chóng – Tiết kiệm thời gian"
            scene5_visual = "Show the water reaching a boil and the kettle automatically switching off safely. Power switch returns to off position."
            scene5_text = "Nước sôi – Tự động ngắt điện an toàn"
            scene6_visual = "Show hot water being poured smoothly into a cup of tea, finishing with an attractive hero shot of the kettle on the kitchen counter."
        elif is_vacuum:
            english_name = f"**{short_name} (UV Bed Vacuum Cleaner)**"
            setting = "Bright, cozy modern Vietnamese bedroom with clean bed sheets and pillows."
            scene1_visual = f"Show the sleek {short_name} resting on a cozy mattress. An elegant hand picks it up by its ergonomic handle."
            scene1_hook = "HÚT SẠCH BỤI MỊN GIƯỜNG NỆM DỄ DÀNG?"
            scene2_visual = f"Show the entire vacuum cleaner from multiple angles, highlighting its compact body, dust cup, and UV sterilization base."
            scene2_text = f"{short_name} – Thiết kế gọn nhẹ & Diệt khuẩn UV"
            scene3_visual = "Show a hand gliding the vacuum smoothly across the bed sheet, demonstrating powerful suction and active UV light."
            scene3_text = "Lực hút mạnh mẽ – Diệt sạch vi khuẩn ẩn sâu"
            scene4_visual = "Close-up of the transparent dust cup instantly trapping micro-dust, lint, and hair, proving real filtration power."
            scene4_text = "Hút sạch bụi mịn & mạt bụi trong 5 phút"
            scene5_visual = "Demonstrate easy one-click dust container release and washable filter, keeping hands completely clean."
            scene5_text = "Tháo lắp vệ sinh dễ dàng – Bền bỉ mỗi ngày"
            scene6_visual = "Finish with an attractive hero shot of the vacuum cleaner next to a spotless, perfectly made bed."
        else:
            english_name = f"**{short_name} (Smart Home Appliance)**"
            setting = "Bright, modern Vietnamese home kitchen and living space."
            scene1_visual = f"Show the beautiful {short_name} on a clean home countertop. An elegant hand reaches in to inspect its sleek finish."
            scene1_hook = f"{short_name.upper()} DEAL HỜI CHO MỌI NHÀ?"
            scene2_visual = f"Show the entire appliance from multiple angles, highlighting its modern silhouette, intuitive controls, and premium build."
            scene2_text = f"{short_name} – Thiết kế hiện đại & Tiện dụng"
            scene3_visual = "Hands interact with the appliance, demonstrating its primary capacity and ease of loading or operation."
            scene3_text = "Dễ dàng sử dụng – Phù hợp cho mọi gia đình"
            scene4_visual = "Show the appliance operating smoothly with realistic physics, demonstrating efficiency and outstanding performance."
            scene4_text = "Hoạt động bền bỉ – Tiết kiệm thời gian"
            scene5_visual = "Highlight a key safety or convenience feature, such as auto shut-off, non-stick surface, or easy-cleaning design."
            scene5_text = "Tiện lợi tối đa – An toàn tuyệt đối"
            scene6_visual = f"Finish with an attractive hero shot of the {short_name} displayed proudly in the modern home environment."

    return (
        f"Create a highly realistic TikTok product review video for a {english_name}, designed to maximize viewer engagement and TikTok affiliate conversions.\n\n"
        f"**Video style:**\n"
        f"- Vertical 9:16 format, 4K realistic quality.\n"
        f"- Authentic UGC product review style.\n"
        f"- {setting}\n"
        f"- Natural lighting, realistic textures and reflections. {lighting_desc}\n"
        f"- Professional commercial cinematography mixed with handheld smartphone footage.\n"
        f"- Fast-paced editing, smooth transitions and attractive close-up shots.\n"
        f"- The product must remain visually consistent throughout the video.\n\n"
        f"**Scene 1 – Attention-grabbing hook (0–3 seconds):**\n"
        f"{scene1_visual}\n"
        f"Camera: Quick cinematic close-up.\n"
        f'On-screen text: "{scene1_hook}"\n\n'
        f"**Scene 2 – Product introduction (3–7 seconds):**\n"
        f"{scene2_visual}\n"
        f"Camera: Slow rotating product showcase.\n"
        f'On-screen text: "{scene2_text}"\n\n'
        f"**Scene 3 – Key feature / capacity demonstration (7–12 seconds):**\n"
        f"{scene3_visual}\n"
        f"Camera: Close-up of action.\n"
        f'On-screen text: "{scene3_text}"\n\n'
        f"**Scene 4 – Live operation demonstration (12–18 seconds):**\n"
        f"{scene4_visual}\n"
        f"Camera: Close-up during operation.\n"
        f'On-screen text: "{scene4_text}"\n\n'
        f"**Scene 5 – Convenience & safety highlight (18–23 seconds):**\n"
        f"{scene5_visual}\n"
        f"Camera: Focused demonstration shot.\n"
        f'On-screen text: "{scene5_text}"\n\n'
        f"**Scene 6 – Final product showcase and CTA (23–30 seconds):**\n"
        f"{scene6_visual}\n"
        f"Camera: Hero beauty shot pull-back.\n"
        f'On-screen text: "Một món đồ tiện ích cho mọi gia đình!"\n'
        f'"Nhấn vào giỏ hàng để xem giá nhé!"\n\n'
        f"**Important requirements:**\n"
        f"- Realistic product appearance and accurate proportions.\n"
        f"- Strictly faceless showcase with NO human face visible (hands interacting or demonstrating only).\n"
        f"- Do not invent product certifications, safety claims or technical specifications.\n"
        f"- No exaggerated speed or unrealistic visual effects.\n"
        f"- No distorted hands, extra fingers or warped product geometry.\n"
        f"- Make the video look like a genuine customer review rather than an obvious advertisement.\n"
        f"- Vietnamese subtitles must be clear, correctly spelled and easy to read."
    )

def compose_post_caption(product_name: str, feature: str = "", benefit: str = "", channel: str = "") -> str:
    """
    Soạn thảo nội dung bài đăng (Caption) chuẩn TikTok/Facebook chuyên nghiệp theo đúng phong cách UGC:
    - 1 câu hook mở đầu có icon gần gũi, khơi gợi nhu cầu
    - Tên sản phẩm rõ ràng, chuyên nghiệp
    - 4 gạch đầu dòng ✅ nêu thông số, công năng, tính tiện ích
    - 1 câu nhận xét/gợi ý chân thành cho khách hàng mục tiêu
    - Lời kêu gọi hành động giỏ hàng (CTA)
    - Bộ hashtag chuẩn ngành hàng
    """
    clean_p = product_name.strip()
    category = detect_product_category(clean_p, channel)
    short_name = clean_p.split(",")[0].split("-")[0].strip()[:60]
    p_lower = clean_p.lower()

    if category == "fashion":
        hook = f"👗 Đi làm hay đi chơi diện em {short_name} này vừa tôn dáng vừa tự tin!"
        b1 = "Chất vải mềm mịn, thoáng mát, co giãn thoải mái suốt cả ngày"
        b2 = "Form dáng chuẩn xịn, che khuyết điểm và tôn dáng cực đỉnh"
        b3 = "Đường may kép tỉ mỉ, sắc nét, hoàn toàn không có chỉ thừa"
        b4 = "Dễ dàng phối đồ cùng nhiều phong cách từ thanh lịch đến năng động"
        advice = "Mọi người đang tìm item basic mặc hàng ngày thì tham khảo thử nhé!"
        tags = "#xuhuong #review #thoitrang"

    elif category == "beauty":
        hook = f"🌸 Da dẻ mịn màng, rạng rỡ hơn trông thấy nhờ có em {short_name} này!"
        b1 = "Kết cấu mỏng nhẹ, thẩm thấu tức thì, không gây bết rít khó chịu"
        b2 = "Cấp ẩm chuyên sâu, nuôi dưỡng làn da luôn căng bóng mềm mịn"
        b3 = "Bảng thành phần lành tính, an toàn và dịu nhẹ cho mọi loại da"
        b4 = "Thiết kế sang trọng, nắp đậy chắc chắn tiện lợi mang theo"
        advice = "Bác nào đang tìm sản phẩm chăm sóc da chân ái thì tham khảo thử nhé!"
        tags = "#xuhuong #review #mypham"

    elif category == "tech":
        hook = f"⚡ Góc làm việc và học tập tiện hơn bao nhiêu nhờ có em {short_name} này!"
        b1 = "Thiết kế công nghệ tối giản, chất liệu cao cấp và chống trầy xước"
        b2 = "Hiệu năng mạnh mẽ, kết nối ổn định và phản hồi tức thì"
        b3 = "Tương thích đa nền tảng, cắm vào là sử dụng mượt mà"
        b4 = "Kích thước nhỏ gọn, độ bền cao, dễ dàng mang theo mọi lúc mọi nơi"
        advice = "Ai hay làm việc, học tập hoặc di chuyển nhiều thì tham khảo thử nhé!"
        tags = "#xuhuong #review #congnghe"

    else:  # home
        is_grinder = any(x in p_lower for x in ["xay", "xay thịt", "osaka", "máy xay", "grinder"])
        is_kettle = any(x in p_lower for x in ["ấm", "bình đun", "siêu tốc", "kettle"])
        is_vacuum = any(x in p_lower for x in ["hút bụi", "nệm", "giường", "kyto", "vacuum"])

        if is_grinder:
            hook = "🍖 Bếp nhà có chiếc máy này thì sơ chế thực phẩm tiện hơn nhiều!"
            b1 = "Công suất mạnh mẽ 350W, động cơ vận hành êm ái bền bỉ"
            b2 = "Cối xay dung tích rộng rãi, chất liệu an toàn cho sức khỏe"
            b3 = "Hỗ trợ xay nhuyễn thịt, hành, tỏi, ớt và rau củ chỉ trong vài giây"
            b4 = "Thiết kế nhỏ gọn, dễ dàng tháo rời các bộ phận để vệ sinh sạch sẽ"
            advice = "Ai hay nấu ăn tại nhà thì tham khảo thử nhé!"
            tags = "#xuhuong #review #dogiadung"
        elif is_kettle:
            hook = "⚡ Mùa này có một chiếc ấm siêu tốc xịn xò trong nhà thì tiện đủ đường!"
            b1 = "Dung tích lớn 1.8L, đun nước thoải mái cho cả gia đình"
            b2 = "Thân vỏ inox 304 cao cấp sáng bóng, chống gỉ sét và dễ lau chùi"
            b3 = "Đun nước sôi siêu tốc, tiết kiệm tối đa thời gian và điện năng"
            b4 = "Tự động ngắt điện an toàn tuyệt đối khi nước sôi hoặc cạn nước"
            advice = "Bác nào đang tìm ấm đun nước bền đẹp giá tốt thì tham khảo thử nhé!"
            tags = "#xuhuong #review #dogiadung"
        elif is_vacuum:
            hook = "✨ Giường nệm sạch khuẩn, ngủ ngon hơn hẳn nhờ có chiếc máy này!"
            b1 = "Lực hút lốc xoáy mạnh mẽ, hút sạch bụi mịn, tóc rụng và lông thú cưng"
            b2 = "Đèn tia UV diệt khuẩn và tiêu diệt mạt bụi ẩn sâu trong sợi vải"
            b3 = "Thiết kế cầm tay công thái học gọn nhẹ, di chuyển linh hoạt nhẹ tênh"
            b4 = "Hộp bụi và lõi lọc HEPA dễ dàng tháo rời để rửa sạch bằng nước"
            advice = "Nhà có trẻ nhỏ hay người hay bị ngứa, dị ứng thì rất nên có một chiếc nhé!"
            tags = "#xuhuong #review #dogiadung"
        else:
            hook = f"🏠 Bếp và nhà cửa tiện hơn bao nhiêu khi có em {short_name} này!"
            b1 = "Thiết kế hiện đại, hoàn thiện tỉ mỉ và sang trọng cho không gian sống"
            b2 = "Công năng vượt trội, hỗ trợ đắc lực cho công việc sinh hoạt hàng ngày"
            b3 = "Chất liệu cao cấp, độ bền bỉ cao và tiết kiệm điện năng"
            b4 = "Sử dụng cực kỳ đơn giản, an toàn và dễ dàng vệ sinh"
            advice = "Gia đình nào đang tìm món đồ tiện ích giá tốt thì tham khảo thử nhé!"
            tags = "#xuhuong #review #dogiadung"

    # Nếu người dùng có nhập tính năng cụ thể thì chèn vào b1
    if feature and len(feature.strip()) > 8:
        clean_feat = feature.strip()
        clean_feat = clean_feat[0].upper() + clean_feat[1:]
        b1 = clean_feat

    return (
        f"{hook}\n\n"
        f"{short_name}:\n"
        f"✅ {b1}\n"
        f"✅ {b2}\n"
        f"✅ {b3}\n"
        f"✅ {b4}\n\n"
        f"{advice}\n\n"
        f"🛒 Sản phẩm có trong giỏ hàng!\n\n"
        f"{tags}"
    )
