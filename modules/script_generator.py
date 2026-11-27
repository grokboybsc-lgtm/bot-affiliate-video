import re
from modules.ai_copywriter import detect_product_category

def parse_product_name_and_details(raw_name: str) -> tuple[str, list[str]]:
    """
    Tách tên sản phẩm sạch và các đặc tính nổi bật từ tiêu đề bán hàng dài (Shopee / TikTok Shop).
    Ví dụ: 'Nồi Cơm Điện Cao Tần Cuckoo CRP-LHTR1010FW 1.8L - Lòng Nồi Phủ Men X-Wall [FREESHIP]'
    -> clean_name: 'Nồi Cơm Điện Cao Tần Cuckoo'
    """
    if not raw_name:
        return "Sản phẩm mới", []

    # 1. Bỏ các thẻ quảng cáo trong ngoặc vuông, ngoặc đơn
    cleaned = re.sub(r'\[.*?\]|\(.*?\)', '', raw_name)
    cleaned = re.sub(r'(freeship\s*xtra|freeship|chính\s*hãng|cao\s*cấp|hot\s*trend|hàng\s*chuẩn|nhập\s*khẩu|xả\s*kho|giảm\s*giá|mã\s*giảm)', '', cleaned, flags=re.IGNORECASE)
    
    # 2. Tách theo dấu gạch ngang, gạch đứng, dấu phẩy
    segments = [s.strip() for s in re.split(r'[-–|,/]+', cleaned) if s.strip()]
    
    if not segments:
        return raw_name.strip()[:40], []
    
    # Đoạn đầu tiên thường là tên sản phẩm chính
    core_name = segments[0]
    words = core_name.split()
    if len(words) > 7:
        core_name = " ".join(words[:6])
        
    highlights = []
    for seg in segments[1:]:
        clean_seg = seg.strip().lower()
        if len(clean_seg) > 3:
            highlights.append(clean_seg)
            
    return core_name.strip(), highlights

def format_numbers_for_tts(text: str) -> str:
    """Chuyển đổi số và ký hiệu đơn vị sang chữ đọc tiếng Việt tự nhiên cho Edge-TTS"""
    replacements = [
        (r'(\d+)\%', r'\1 phần trăm'),
        (r'(\d+)\s*k\b', r'\1 cành'),
        (r'(\d+)\s*l\b', r'\1 lít'),
        (r'(\d+)\s*ml\b', r'\1 mi li lít'),
        (r'(\d+)\s*g\b', r'\1 gam'),
        (r'(\d+)\s*kg\b', r'\1 ki lô gam'),
        (r'(\d+)\s*mah\b', r'\1 mili ampe giờ'),
        (r'(\d+)\s*w\b', r'\1 oát'),
        (r'spf\s*(\d+)\+?', r'spf \1 cộng'),
        (r'pa\+{3,4}', r'chống nắng quang phổ rộng'),
        (r'(\d+)k\b', r'\1 nghìn'),
        (r'(\d+)\s*h\b', r'\1 tiếng'),
    ]
    for pattern, repl in replacements:
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)
    return text

def get_script_by_channel(channel: str, product_info: dict, tone: str = "review") -> list[str]:
    """
    Sinh kịch bản video chuẩn chuyên gia Affiliate TikTok / Reels:
    - NÓI ĐÚNG TRỌNG TÂM 100%, KHÔNG NÓI LAN MAN, KHÔNG DÙNG CÂU TỪ SÁO RỖNG.
    - Phân biệt chính xác từng tiểu loại sản phẩm (Nồi cơm vs Nồi chiên, Bàn phím vs Tai nghe, Sơ mi vs Áo thun).
    - Cấu trúc 6 câu chuyển đổi cao: Hook thẳng vào nỗi đau -> Giới thiệu tên sản phẩm -> Thông số kỹ thuật thực tế -> Trải nghiệm công năng thực tế -> Độ tiện dụng/độ bền -> Kêu gọi mua (CTA).
    - Hỗ trợ 3 tông giọng: 'review' (trải nghiệm chân thật), 'sale' (giục mua/săn sale), 'luxury' (tinh tế sang trọng).
    """
    raw_name = product_info.get("product_name", "").strip()
    user_feature = product_info.get("feature", "").strip()
    user_benefit = product_info.get("benefit", "").strip()

    core_name, highlights = parse_product_name_and_details(raw_name)
    category = detect_product_category(raw_name, channel)
    raw_lower = raw_name.lower()

    # ==========================================
    # 1. THỜI TRANG & PHỤ KIỆN
    # ==========================================
    if category == "fashion":
        is_aodai = "áo dài" in raw_lower or "ao dai" in raw_lower or "cách tân" in raw_lower
        is_thun = any(x in raw_lower for x in ["thun", "phông", "polo", "t-shirt", "croptop"])
        is_somi = "sơ mi" in raw_lower
        is_dam_vay = any(x in raw_lower for x in ["đầm", "váy", "chân váy"])
        is_quan = any(x in raw_lower for x in ["quần", "jeans", "jean", "kaki", "short"])
        is_khoac = any(x in raw_lower for x in ["khoác", "blazer", "vest", "hoodie", "cardigan"])
        is_giay = any(x in raw_lower for x in ["giày", "dép", "sandal", "sneaker", "guốc"])
        is_tui = any(x in raw_lower for x in ["túi", "balo", "ví", "clutch"])

        if is_aodai:
            hook = "Muốn diện áo dài vừa tôn dáng quý phái, vừa che khéo mọi khuyết điểm thì xem ngay mẫu này nhé."
            detail = user_feature or "chất liệu gấm hoa nổi dệt gân phối tơ tằm mềm mại thướt tha"
            exp = user_benefit or "form suông cách tân hai tà chuẩn dáng, mặc đi lễ tết hay dự tiệc cưới hỏi đều cực kỳ sang trọng"
            practical = "Màu sắc nhã nhặn tôn da trắng sáng, chụp ảnh sống ảo thì góc nào cũng đẹp rạng ngời."
        elif is_thun:
            hook = "Một chiếc áo thun chân ái vừa thoáng mát thấm hút mồ hôi vừa lên form năng động cho ngày dài đây rồi."
            detail = user_feature or "chất cotton một trăm phần trăm co giãn bốn chiều, mềm mịn và không bai dão"
            exp = user_benefit or "mặc cực kỳ thoáng mát dễ chịu, form suông trẻ trung năng động che khuyết điểm tốt"
            practical = "Dễ dàng mix cùng quần jean hay quần short, giặt máy thoải mái không xù lông."
        elif is_somi:
            hook = "Đi làm hay đi gặp khách hàng muốn chỉn chu, thanh lịch mà không lo nhăn xù thì xem ngay chiếc sơ mi này nhé."
            detail = user_feature or "chất vải thô lụa mềm mịn chống nhăn, nẹp cổ đứng form chỉn chu từng đường kim mũi chỉ"
            exp = user_benefit or "toát lên phong thái lịch thiệp sang trọng, mặc đi làm công sở hay đi tiệc đều chuẩn đẹp"
            practical = "Form dáng ôm vừa vặn thoải mái vận động, chất vải thoáng mát cả ngày."
        elif is_dam_vay:
            hook = "Chị em đang tìm mẫu váy đầm tôn trọn ba vòng cuốn hút và hack dáng chân thon thì đây chính là chân ái."
            detail = user_feature or "chất vải voan tơ mềm mại thướt tha, đường chiết eo tinh tế tỉ mỉ"
            exp = user_benefit or "tôn trọn ba vòng cuốn hút, hack dáng đôi chân dài miên man trong từng bước đi"
            practical = "Mặc đi dạo phố, hẹn hò hay đi tiệc đều thu hút trọn vẹn mọi ánh nhìn xung quanh."
        elif is_quan:
            hook = "Muốn hack dáng chân dài miên man và che trọn khuyết điểm vòng hai thì nhất định phải thử chiếc quần này."
            detail = user_feature or "cạp cao ôm gọn bụng giấu mỡ thừa, ống suông đứng chuẩn form không nhăn xù"
            exp = user_benefit or "hack dáng chân thon dài miên man, mặc đi làm hay đi chơi cả ngày vẫn cực kỳ êm ái"
            practical = "Chất vải co giãn nhẹ vận động thoải mái, phối với áo thun hay sơ mi đều chuẩn đẹp."
        elif is_khoac:
            hook = "Một chiếc áo khoác nâng tầm phong cách tức thì, vừa ấm áp vừa sang xịn cho outfit của bạn."
            detail = user_feature or "chất vải cao cấp lót lụa mềm mượt, đệm vai đứng form chuẩn phong cách thời thượng"
            exp = user_benefit or "khoác nhẹ lên người là nâng tầm cả outfit, cực kỳ sang trọng và ấm áp"
            practical = "Đường may sắc nét tinh tế, phối cùng đồ nào cũng toát lên thần thái cuốn hút."
        elif is_giay:
            hook = "Đôi giày êm ái nâng niu từng bước chân, đi bộ cả ngày không lo đau mỏi mà lại cực kỳ thời trang."
            detail = user_feature or "đế cao su đúc nguyên khối chống trơn trượt, đệm lót đàn hồi êm ái ôm vừa vặn bàn chân"
            exp = user_benefit or "bước đi nhẹ nhàng êm ái suốt ngày dài, không hề bị đau cấn gót chân"
            practical = "Kiểu dáng thời thượng trẻ trung, phối cùng mọi trang phục từ đi làm đến đi chơi đều đẹp."
        elif is_tui:
            hook = "Một chiếc túi xách sang xịn mịn giúp hoàn thiện outfit của bạn một cách đẳng cấp nhất."
            detail = user_feature or "da pu cao cấp chống thấm nước, khóa kéo kim loại mạ tĩnh điện sáng bóng sang trọng"
            exp = user_benefit or "nhiều ngăn chứa đồ tiện lợi gọn gàng, đựng được đầy đủ điện thoại son phấn ví tiền"
            practical = "Form túi cứng cáp giữ dáng cực tốt, mang đi làm hay dạo phố đều toát lên vẻ quý phái."
        else:
            hook = f"Nếu bạn đang tìm một món đồ vừa xinh xắn, vừa tôn dáng lại chất lượng cao thì xem ngay em {core_name} này nhé."
            detail = user_feature or "chất vải cao cấp mềm mịn thoáng mát, tỉ mỉ từng đường kim mũi chỉ"
            exp = user_benefit or "lên form chuẩn đẹp tôn dáng, mang lại sự tự tin thoải mái suốt ngày dài"
            practical = "Dễ dàng phối đồ trong mọi hoàn cảnh, giặt giũ nhanh gọn bền đẹp theo thời gian."

    # ==========================================
    # 2. MỸ PHẨM & LÀM ĐẸP
    # ==========================================
    elif category == "beauty":
        is_sun = "chống nắng" in raw_lower
        is_lip = "son" in raw_lower
        is_serum = "serum" in raw_lower or "tinh chất" in raw_lower
        is_cleanser = "rửa mặt" in raw_lower
        is_perfume = "nước hoa" in raw_lower or "body mist" in raw_lower
        is_cream = any(x in raw_lower for x in ["dưỡng ẩm", "kem dưỡng", "body"])

        if is_sun:
            hook = "Ra ngoài mà sợ đen sạm hay bí tắc nổi mụn thì nhất định phải biết đến em kem chống nắng này."
            detail = user_feature or "chỉ số chống nắng spf năm mươi cộng quang phổ rộng, kết cấu mỏng nhẹ kiềm dầu tám tiếng"
            exp = user_benefit or "nâng tone da trắng hồng tự nhiên, lớp finish mịn màng không hề để lại vệt trắng hay bết dính"
            practical = "Kháng nước chống mồ hôi cực tốt, bảo vệ da an toàn tuyệt đối suốt cả ngày dài."
        elif is_lip:
            hook = "Đôi môi căng mọng quyến rũ không lo khô nứt nẻ sau ăn uống với thỏi son kem lì siêu phẩm này."
            detail = user_feature or "chất son kem lì mịn mướt như nhung, màu lên chuẩn đét và bảng màu siêu tôn da trắng sáng"
            exp = user_benefit or "đánh lên môi nhẹ tênh không lộ vân môi, bền màu lâu trôi bất chấp ăn uống thả ga"
            practical = "Bổ sung thành phần dưỡng ẩm giúp môi luôn mềm mịn, không hề bị khô căng khó chịu."
        elif is_serum:
            hook = "Da thiếu ẩm, sạm màu hay xuất hiện nếp nhăn thì bổ sung ngay tinh chất phục hồi chuyên sâu này nhé."
            detail = user_feature or "tinh chất cô đặc thẩm thấu sâu đa tầng, bảng thành phần lành tính an toàn cho mọi loại da"
            exp = user_benefit or "cải thiện làn da căng bóng mịn màng, mờ thâm nám và phục hồi hàng rào bảo vệ da chỉ sau hai tuần"
            practical = "Thẩm thấu nhanh không gây bết rít, dùng được cho cả làn da nhạy cảm dễ kích ứng."
        elif is_cleanser:
            hook = "Rửa mặt sạch sâu thông thoáng lỗ chân lông mà không hề gây khô rát da với em sữa rửa mặt chân ái này."
            detail = user_feature or "độ ph năm chấm năm chuẩn y khoa dịu nhẹ, bọt siêu mịn cuốn trôi sạch bã nhờn bụi bẩn"
            exp = user_benefit or "giúp da sạch thoáng mịn màng, ngừa mụn hiệu quả và giữ độ ẩm tự nhiên cho da"
            practical = "Không chứa cồn hay paraben độc hại, rửa xong da mềm mại mướt mịn cực kỳ dễ chịu."
        elif is_perfume:
            hook = "Mùi hương nước hoa sang trọng quyến rũ giúp bạn tạo dấu ấn khó phai trong mọi cuộc gặp gỡ."
            detail = user_feature or "ba tầng hương thơm sang trọng cuốn hút, chiết xuất tinh dầu cao cấp lưu hương bền bỉ suốt mười hai tiếng"
            exp = user_benefit or "tỏa hương tinh tế dịu dàng không bị nồng gắt, mang lại vẻ tự tin quý phái cả ngày"
            practical = "Thiết kế chai nước hoa tinh xảo nhỏ gọn, dễ dàng bỏ túi mang theo khi đi làm hay đi tiệc."
        elif is_cream:
            hook = "Cứu tinh cho làn da khô ráp, nứt nẻ thiếu nước với hũ kem dưỡng ẩm phục hồi đa tầng này đây."
            detail = user_feature or "công thức khóa ẩm chuyên sâu, dưỡng chất thẩm thấu nhanh nuôi dưỡng da mềm mịn"
            exp = user_benefit or "da căng mọng ngậm nước suốt hai mươi tư tiếng, làm mờ vết thô ráp và chống lão hóa hiệu quả"
            practical = "Chất kem mỏng nhẹ thấm nhanh không nhờn dính, phù hợp dùng cả ban ngày lẫn ban đêm."
        else:
            hook = f"Hội mê làm đẹp muốn sở hữu làn da rạng rỡ tự tin thì nhất định không được bỏ qua em {core_name} này."
            detail = user_feature or "chiết xuất thành phần thiên nhiên lành tính, dưỡng chất thẩm thấu cực nhanh nuôi dưỡng da chuyên sâu"
            exp = user_benefit or "chăm sóc da căng mịn rạng ngời từ sâu bên trong, an toàn tuyệt đối cho mọi loại da"
            practical = "Dùng đều đặn hàng ngày mang lại hiệu quả thăng hạng nhan sắc rõ rệt."

    # ==========================================
    # 3. ĐỒ CÔNG NGHỆ / PHỤ KIỆN
    # ==========================================
    elif category == "tech":
        is_keyboard = "bàn phím" in raw_lower or "keyboard" in raw_lower
        is_mouse = "chuột" in raw_lower or "mouse" in raw_lower
        is_monitor = "màn hình" in raw_lower
        is_speaker = "loa" in raw_lower
        is_headphone = "tai nghe" in raw_lower
        is_charger = "sạc" in raw_lower or "pin" in raw_lower or "cáp" in raw_lower
        is_case = "bao da" in raw_lower or "ốp" in raw_lower or "cường lực" in raw_lower
        is_stand = "tripod" in raw_lower or "gimbal" in raw_lower or "giá đỡ" in raw_lower

        if is_keyboard:
            hook = "Bàn phím cơ gõ đầm tay êm ái, led rgb sống động nâng tầm góc làm việc cho anh em đây rồi."
            detail = user_feature or "switch cơ học đầm chắc, cấu trúc gasket mount tiêu âm êm ái kèm đèn led rgb rực rỡ"
            exp = user_benefit or "cảm giác gõ phím siêu sướng tay mượt mà không ồn, phản hồi nhanh nhạy không hề có độ trễ"
            practical = "Kết nối không dây bluetooth siêu nhạy, pin trâu dùng cả tuần thoải mái."
        elif is_mouse:
            hook = "Chuột không dây công thái học cầm ôm tay, click êm không tiếng ồn cho anh em làm việc ban đêm."
            detail = user_feature or "thiết kế công thái học chống mỏi cổ tay, mắt đọc quang học chuẩn xác từng milimet"
            exp = user_benefit or "thao tác mượt mà chính xác, nút click chống ồn làm việc ban đêm không làm phiền ai"
            practical = "Form cầm vừa vặn êm tay, pin sạc tiện lợi dùng liên tục nhiều tuần."
        elif is_monitor:
            hook = "Màn hình máy tính sắc nét tần số quét cao, làm việc hay giải trí xem phim đều cực kỳ mãn nhãn."
            detail = user_feature or "độ phân giải sắc nét, tần số quét cao mượt mà và tấm nền ips chống chói bảo vệ mắt"
            exp = user_benefit or "hình ảnh sống động chân thực từng chi tiết, không lo mỏi mắt khi làm việc nhiều giờ"
            practical = "Viền màn hình siêu mỏng hiện đại, đa dạng cổng kết nối tiện lợi."
        elif is_speaker:
            hook = "Loa bluetooth âm bass căng chắc nịch, mở max volume không hề rè khuấy động mọi cuộc vui."
            detail = user_feature or "màng loa kép công suất lớn, dải âm bass trầm ấm và chuẩn chống nước bền bỉ"
            exp = user_benefit or "âm thanh vòm ba trăm sáu mươi độ sống động, nghe nhạc xem phim cực đã"
            practical = "Thiết kế nhỏ gọn tiện lợi mang theo dã ngoại, pin trâu phát nhạc liên tục cả ngày."
        elif is_headphone:
            hook = "Tai nghe chống ồn chủ động anc, chất âm chân thực sống động cho bạn đắm chìm trong âm nhạc."
            detail = user_feature or "công nghệ chống ồn chủ động anc hiện đại, chất âm chi tiết và đệm tai êm ái"
            exp = user_benefit or "đeo cả ngày êm ái không đau cấn tai, đàm thoại to rõ lọc sạch tạp âm xung quanh"
            practical = "Thời lượng pin lên đến ba mươi giờ, kết nối bluetooth siêu nhạy không gián đoạn."
        elif is_charger:
            hook = "Cáp sạc và pin dự phòng sạc nhanh thông minh, an toàn tuyệt đối chống chai pin chống nóng máy."
            detail = user_feature or "công nghệ sạc nhanh thông minh, chip tự ngắt an toàn chống quá nhiệt và bảo vệ pin"
            exp = user_benefit or "rút ngắn một nửa thời gian sạc, yên tâm dùng cả ngày không lo điện thoại sập nguồn"
            practical = "Dây cáp bọc dù siêu bền chống đứt gãy, nhỏ gọn bỏ túi mang đi khắp nơi tiện lợi."
        elif is_case:
            hook = "Ốp lưng chống sốc bốn góc cao cấp, bảo vệ toàn diện cho điện thoại không lo va đập trầy xước."
            detail = user_feature or "chất liệu cao cấp chống sốc bốn góc, gờ cao bảo vệ màn hình và cụm camera an toàn"
            exp = user_benefit or "bảo vệ thiết bị an toàn tuyệt đối khi rơi rớt va đập, cầm nắm êm ái chống trơn trượt"
            practical = "Mặt lưng chống bám vân tay và mồ hôi, phím bấm nảy nhẹ bấm rất thích tay."
        elif is_stand:
            hook = "Giá đỡ và gậy tripod hợp kim nhôm cứng cáp, quay chụp livestream rảnh tay không lo rung lắc."
            detail = user_feature or "khung hợp kim nhôm cứng cáp chống rung lắc, khớp xoay ba trăm sáu mươi độ linh hoạt"
            exp = user_benefit or "quay video livestream mượt mà sắc nét, tùy chỉnh mọi góc độ cao thấp dễ dàng"
            practical = "Gấp gọn bỏ túi nhẹ tênh, chân đế vững chãi trên mọi bề mặt."
        else:
            hook = f"Đồ công nghệ tiện ích nâng tầm cuộc sống mà giá lại cực kỳ hời thì xem ngay em {core_name} này nhé."
            detail = user_feature or "vật liệu cao cấp bền bỉ chịu lực tốt, kết nối thông minh độ nhạy cao"
            exp = user_benefit or "nâng tầm trải nghiệm làm việc và giải trí hàng ngày, thao tác nhanh nhạy tiện lợi"
            practical = "Thiết kế hiện đại nhỏ gọn, hoạt động bền bỉ và ổn định theo thời gian."

    # ==========================================
    # 4. ĐỒ GIA DỤNG / TIỆN ÍCH GIA ĐÌNH
    # ==========================================
    else:
        is_ricecooker = "cơm" in raw_lower
        is_airfryer = "chiên" in raw_lower
        is_pan = "chảo" in raw_lower
        is_stove = "bếp" in raw_lower
        is_pressure = "áp suất" in raw_lower
        is_blender = "xay" in raw_lower or "ép" in raw_lower
        is_vacuum = "hút bụi" in raw_lower
        is_mop = "lau nhà" in raw_lower
        is_cup = "bình" in raw_lower or "ly" in raw_lower or "cốc" in raw_lower
        is_kettle = "ấm" in raw_lower
        is_fan = "quạt" in raw_lower
        is_lamp = "đèn" in raw_lower

        if is_ricecooker:
            hook = "Nấu cơm mà bị nhão hay khô cứng thì đổi ngay sang chiếc nồi cơm điện cao tần thông minh này nhé."
            detail = user_feature or "công nghệ nhiệt cao tần ih tuần hoàn, lòng nồi dày dặn phủ men chống dính x-wall cao cấp"
            exp = user_benefit or "hạt cơm chín đều dẻo thơm tơi xốp giữ trọn dưỡng chất, giữ ấm suốt bốn mươi tám tiếng không bị khô"
            practical = "Bảng điều khiển thông minh dễ dùng, tháo rời nắp phụ và lòng nồi vệ sinh nhàn tênh."
        elif is_airfryer:
            hook = "Chiên nướng đồ ăn giòn rụm bên ngoài mà bên trong vẫn mọng nước, giảm đến tám mươi lăm phần trăm dầu mỡ."
            detail = user_feature or "công nghệ nhiệt đối lưu xoay tròn giúp món ăn chín vàng giòn rụm bên ngoài mọng nước bên trong"
            exp = user_benefit or "giảm đến tám mươi lăm phần trăm lượng dầu mỡ thừa bảo vệ sức khỏe, nấu nướng nhanh gọn nhàn tênh"
            practical = "Dung tích lớn nướng nguyên con gà thoải mái, khay chiên chống dính tháo rời rửa cực nhanh."
        elif is_pan:
            hook = "Chiên xào mà sợ dính chảo hay tróc sơn thì đổi ngay sang chiếc chảo chống dính vân đá cao cấp này nhé."
            detail = user_feature or "lòng chảo phủ men chống dính vân đá ceramic cao cấp, đáy từ dẫn nhiệt nhanh và đều"
            exp = user_benefit or "chiên xào thoải mái không lo dính chảo, tiết kiệm dầu ăn và lau chùi vệ sinh nhanh gọn trong ba giây"
            practical = "Bắt từ siêu nhạy tiết kiệm gas và điện, tay cầm cách nhiệt cầm nắm chắc chắn."
        elif is_stove:
            hook = "Nấu ăn nhanh gấp đôi, tiết kiệm điện năng và an toàn tuyệt đối cho căn bếp gia đình đây rồi."
            detail = user_feature or "công suất nấu cực lớn đun sôi nhanh, mặt kính cường lực chịu nhiệt chống trầy xước"
            exp = user_benefit or "nấu nướng nhanh gọn tiết kiệm điện, tính năng tự ngắt an toàn chống cháy khét"
            practical = "Mặt kính sáng bóng lau phát sạch ngay, khóa an toàn bảo vệ gia đình có trẻ nhỏ."
        elif is_pressure:
            hook = "Ninh hầm xương thịt mềm nhừ nhanh gấp ba lần, giữ trọn vị ngọt tự nhiên với nồi áp suất thông minh này."
            detail = user_feature or "áp suất cao khóa nhiệt thông minh, van xả an toàn tự động chống cháy khét"
            exp = user_benefit or "ninh hầm nhanh mềm nhừ tiết kiệm thời gian, giữ trọn vẹn chất dinh dưỡng cho món ăn"
            practical = "Đa dạng chế độ nấu từ nấu súp hầm xương đến nấu cháo, nắp khóa an toàn tuyệt đối."
        elif is_blender:
            hook = "Làm sinh tố hay nước ép tươi mát cho cả nhà chỉ trong ba mươi giây với cỗ máy xay ép cực đỉnh này."
            detail = user_feature or "lưỡi dao thép titan sắc bén, động cơ đồng công suất lớn xay nhuyễn mịn mọi nguyên liệu"
            exp = user_benefit or "chế biến đồ uống sinh tố và nước ép sánh mịn thơm ngon, giữ trọn vitamin tự nhiên"
            practical = "Cối xay chịu lực an toàn cho sức khỏe, dễ dàng tháo rời các bộ phận để cọ rửa."
        elif is_vacuum:
            hook = "Dọn dẹp nhà cửa nhàn tênh, sạch bong lông thú cưng và bụi mịn chỉ trong vài phút với máy hút bụi không dây này."
            detail = user_feature or "lực hút lốc xoáy cực mạnh, thiết kế không dây nhẹ tênh kèm nhiều đầu hút chuyên dụng"
            exp = user_benefit or "dọn sạch bụi bẩn ở mọi ngóc ngách khe hẹp gầm ghế chỉ trong vài giây"
            practical = "Trọng lượng nhẹ tênh đưa tay đẩy nhẹ là xong, pin dung lượng lớn dọn sạch cả căn nhà."
        elif is_mop:
            hook = "Lau sạch mọi vết bẩn cứng đầu mà không cần cúi lưng hay chạm tay vào nước bẩn với cây lau nhà thông minh này."
            detail = user_feature or "bàn lau xoay ba trăm sáu mươi độ, tự vắt ráo nước thông minh chỉ với thao tác đẩy nhẹ"
            exp = user_benefit or "lau sạch mọi gầm giường gầm tủ ngóc ngách mà không tốn sức cúi lưng"
            practical = "Bông lau sợi microfiber thấm hút cực mạnh, giặt vắt ráo nước trong một nốt nhạc."
        elif is_cup:
            hook = "Một chiếc bình giữ nhiệt chuẩn xịn xò, giữ nóng giữ lạnh liên tục mười hai tiếng cho bạn mang đi khắp nơi."
            detail = user_feature or "lõi inox ba linh bốn cao cấp không gỉ, nắp đậy gioăng cao su chống tràn tuyệt đối"
            exp = user_benefit or "đồ uống luôn thơm ngon mát lạnh hoặc ấm nóng suốt mười hai tiếng bất kể đông hè"
            practical = "Bỏ balo đi học đi làm không lo rỉ nước, màu sắc thời thượng cầm trên tay cực sang."
        elif is_kettle:
            hook = "Đun sôi nước siêu tốc chỉ trong ba phút, ruột inox ba linh bốn an toàn tuyệt đối cho sức khỏe."
            detail = user_feature or "ruột inox ba linh bốn đúc nguyên khối an toàn, đun sôi nước siêu tốc chỉ trong ba phút"
            exp = user_benefit or "luôn có sẵn nước nóng pha trà pha sữa pha mì nhàn tênh, rơ le tự ngắt an toàn chống cháy nổ"
            practical = "Vỏ cách nhiệt hai lớp chống bỏng tay, đế xoay ba trăm sáu mươi độ tiện lợi."
        elif is_fan:
            hook = "Xua tan cái nóng bức tức thì với chiếc quạt mini tích điện êm ru, pin trâu dùng cả ngày này nhé."
            detail = user_feature or "động cơ không chổi than vận hành êm ái, pin dung lượng lớn dùng liên tục cả ngày"
            exp = user_benefit or "làm mát tức thì xua tan oi bức, quạt chạy êm ru không tiếng ồn cho giấc ngủ ngon lành"
            practical = "Nhỏ gọn tiện lợi để bàn làm việc hay mang theo đi học đi du lịch cực kỳ tiện."
        elif is_lamp:
            hook = "Chiếc đèn bàn ánh sáng dịu nhẹ chống cận thị, bảo vệ tối ưu cho đôi mắt khi học tập làm việc ban đêm."
            detail = user_feature or "ánh sáng led dịu nhẹ chống cận thị, nhiều chế độ sáng cảm ứng điều chỉnh linh hoạt"
            exp = user_benefit or "bảo vệ thị lực tối ưu không gây mỏi mắt, thao tác bật tắt cảm ứng mượt mà"
            practical = "Khớp uốn linh hoạt chỉnh mọi góc chiếu sáng, thiết kế tinh tế làm đẹp bàn học."
        else:
            hook = f"Nếu bạn đang tìm một món đồ gia dụng thông minh, bền bỉ và tiện ích cho tổ ấm thì xem ngay em {core_name} này nhé."
            detail = user_feature or "thiết kế thông minh nhỏ gọn, vật liệu cao cấp an toàn và độ bền vượt trội"
            exp = user_benefit or "giúp công việc gia đình trở nên tiện nghi nhàn tênh, tiết kiệm tối đa thời gian mỗi ngày"
            practical = "Thao tác sử dụng đơn giản ai cũng dùng được, vệ sinh lau chùi lại cực kỳ nhanh gọn."

    # Xây dựng 6 câu chuẩn chuyển đổi cao, không lan man
    if tone == "sale":
        sentences = [
            f"Deal hời giá cực sốc hôm nay, ai bỏ qua em {core_name} này là tiếc hùi hụi luôn!",
            f"Đây là phiên bản cao cấp đang liên tục cháy hàng trên mọi mặt trận.",
            f"Độ hoàn thiện đỉnh chóp: {detail}.",
            f"Hiệu quả thực tế siêu sướng: {exp}.",
            f"Điểm cộng lớn nữa là {practical}.",
            "Mình đã ghim sẵn link giỏ hàng kèm mã giảm giá độc quyền góc trái rồi, bấm vào săn ngay kẻo hết nhé!"
        ]
    elif tone == "luxury":
        sentences = [
            f"Nâng tầm không gian và chất lượng cuộc sống của bạn với tuyệt phẩm {core_name}.",
            "Sản phẩm mang vẻ đẹp tinh tế, sang trọng từ thiết kế đến từng chi tiết hoàn thiện.",
            f"Điểm nhấn đắt giá nhất nằm ở {detail}.",
            f"Trải nghiệm đẳng cấp mỗi ngày: {exp}.",
            f"Vừa tiện nghi vượt trội, vừa khẳng định gu thẩm mỹ tinh tế: {practical}.",
            "Sản phẩm chính hãng cao cấp mình đã để sẵn trong giỏ hàng góc trái, các bạn bấm vào sở hữu ngay nhé."
        ]
    else: # review (Mặc định)
        sentences = [
            hook,
            f"Hôm nay mình mở hộp và test thực tế cho cả nhà xem em {core_name} này nhé.",
            f"Ấn tượng đầu tiên là {detail}.",
            f"Khi dùng thực tế thì quá đã: {exp}.",
            f"Đặc biệt là {practical}.",
            "Hàng chính hãng bảo hành đầy đủ mình đã ghim ở giỏ hàng góc trái màn hình rồi, các bạn bấm vào xem ngay nha!"
        ]

    # Chuẩn hóa số liệu cho giọng đọc Edge-TTS
    return [format_numbers_for_tts(s) for s in sentences]

def get_giadung_script_sentences(product_info: dict) -> list[str]:
    return get_script_by_channel("Đồ Gia Dụng Thông Minh", product_info)
