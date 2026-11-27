import sys
from modules.ai_copywriter import detect_product_category, auto_generate_features_and_benefits, compose_muse_video_prompt
from modules.script_generator import get_script_by_channel

test_cases = [
    {
        "name": "Áo thun polo nam cổ bẻ",
        "channel": "Thời Trang & Phối Đồ",
        "expected_cat": "fashion",
        "forbidden_words": ["gấm", "áo dài", "ao dai", "dạm ngõ", "chúc tết"],
        "must_have": ["cotton", "co giãn", "form suông"]
    },
    {
        "name": "Áo sơ mi dài tay công sở",
        "channel": "Thời Trang & Phối Đồ",
        "expected_cat": "fashion",
        "forbidden_words": ["gấm", "áo dài", "ao dai", "dạm ngõ", "chúc tết"],
        "must_have": ["sơ mi", "công sở", "thanh lịch"]
    },
    {
        "name": "Quần jean ống rộng cạp cao",
        "channel": "Thời Trang & Phối Đồ",
        "expected_cat": "fashion",
        "forbidden_words": ["gấm", "áo dài", "ao dai"],
        "must_have": ["cạp cao", "hack dáng", "ống suông"]
    },
    {
        "name": "Váy dài hoa nhí dáng suông",
        "channel": "Thời Trang & Phối Đồ",
        "expected_cat": "fashion",
        "forbidden_words": ["gấm hoa", "áo dài", "ao dai"],
        "must_have": ["chiết eo", "thướt tha"]
    },
    {
        "name": "Cáp sạc dài 2m chuẩn Type C",
        "channel": "Thời Trang & Phối Đồ", # Test channel override immunity
        "expected_cat": "tech",
        "forbidden_words": ["gấm", "áo dài", "ao dai", "váy", "chiết eo"],
        "must_have": ["sạc", "pin"]
    },
    {
        "name": "Loa Bluetooth Boombox",
        "channel": "Thời Trang & Phối Đồ",
        "expected_cat": "tech",
        "forbidden_words": ["gấm", "áo dài", "thời trang"],
        "must_have": ["âm thanh", "bass"]
    },
    {
        "name": "Kem chống nắng nâng tone SPF 50+",
        "channel": "Thời Trang & Phối Đồ",
        "expected_cat": "beauty",
        "forbidden_words": ["gấm", "áo dài", "quần", "áo"],
        "must_have": ["chống nắng", "spf"]
    },
    {
        "name": "Nồi chiên không dầu 6 lít",
        "channel": "Thời Trang & Phối Đồ",
        "expected_cat": "home",
        "forbidden_words": ["gấm", "áo dài", "váy", "đầm"],
        "must_have": ["dầu mỡ", "nhiệt"]
    },
    {
        "name": "Áo Dài Châu Sa Cách Tân Gấm Hoa Nổi",
        "channel": "Thời Trang & Phối Đồ",
        "expected_cat": "fashion",
        "forbidden_words": [],
        "must_have": ["gấm hoa nổi", "cách tân", "áo dài"]
    }
]

print("=== BẮT ĐẦU KIỂM THỬ TẤT CẢ DANH MỤC SẢN PHẨM ===")
all_passed = True
for tc in test_cases:
    cat = detect_product_category(tc["name"], tc["channel"])
    feat, bene = auto_generate_features_and_benefits(tc["name"], tc["channel"])
    script = get_script_by_channel(tc["channel"], {"product_name": tc["name"], "feature": feat, "benefit": bene})
    script_str = " ".join(script).lower()
    prompt = compose_muse_video_prompt(tc["name"], feat)

    print(f"\n[Test] Sản phẩm: '{tc['name']}'")
    print(f"  -> Danh mục nhận diện: {cat} (Kỳ vọng: {tc['expected_cat']})")
    print(f"  -> Tính năng: {feat[:70]}...")
    print(f"  -> Lợi ích: {bene[:70]}...")
    print(f"  -> Prompt Muse: {prompt[:80]}...")

    if cat != tc["expected_cat"]:
        print(f"  ❌ FAILED Danh mục: kỳ vọng {tc['expected_cat']} nhưng được {cat}")
        all_passed = False

    # Check forbidden words
    for fw in tc["forbidden_words"]:
        if fw in feat.lower() or fw in bene.lower() or fw in script_str:
            print(f"  ❌ FAILED: Từ cấm '{fw}' bị xuất hiện trong nội dung!")
            all_passed = False

    # Check must have
    for mh in tc["must_have"]:
        if mh not in feat.lower() and mh not in bene.lower() and mh not in script_str:
            print(f"  ❌ FAILED: Thiếu từ khóa trọng tâm '{mh}'!")
            all_passed = False

if all_passed:
    print("\n🎉 TẤT CẢ CÁC BÀI TEST DANH MỤC ĐÃ PASS 100%! KHÔNG CÒN BỊ KẸT ÁO DÀI!")
else:
    print("\n⚠️ CÓ LỖI XẢY RA TRONG KIỂM THỬ!")
    sys.exit(1)
