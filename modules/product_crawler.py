import os
import re
import json
import requests
from io import BytesIO
from PIL import Image
from urllib.parse import urlparse, unquote, parse_qs

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
    "Sec-Ch-Ua": '"Chromium";v="124", "Google Chrome";v="124"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1"
}

def clean_product_title(title: str) -> str:
    """Làm sạch tiêu đề sản phẩm, xóa các phần đuôi thương hiệu của sàn thương mại điện tử"""
    if not title:
        return ""
    # Xóa đuôi Shopee, TikTok Shop, Lazada, Tiki
    title = re.sub(r'\|\s*Shopee.*$', '', title, flags=re.IGNORECASE)
    title = re.sub(r'\|\s*TikTok.*$', '', title, flags=re.IGNORECASE)
    title = re.sub(r'-\s*Mua ngay.*$', '', title, flags=re.IGNORECASE)
    title = re.sub(r'-\s*Lazada.*$', '', title, flags=re.IGNORECASE)
    title = re.sub(r'\|\s*Tiki.*$', '', title, flags=re.IGNORECASE)
    title = re.sub(r'\[.*?\]\s*', '', title)  # Bỏ mã [Mã FREESHIP]
    title = re.sub(r'\(.*?\)\s*$', '', title) # Bỏ các ghi chú đuôi như (Có sẵn)
    title = re.sub(r'\s*#\S+', '', title)     # Bỏ hashtag #...
    title = re.sub(r'\.{2,}', '', title)      # Bỏ dấu ... ở đuôi
    title = re.sub(r'^\s*Mua\s+', '', title, flags=re.IGNORECASE) # Bỏ chữ Mua ở đầu
    title = re.sub(r'[\,\.\s\-]+$', '', title)  # Bỏ dấu phẩy/gạch nối thừa ở cuối
    title = re.sub(r'\s+', ' ', title).strip()
    return title

def search_high_res_product_images(query: str, max_results: int = 8) -> list[str]:
    """Tìm kiếm ảnh sản phẩm chất lượng cao (1024x1024+) bằng công cụ tìm kiếm hình ảnh đa tầng"""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7',
    }
    clean_query = re.sub(r'\s*#\S+', '', query or '').strip()[:90]
    url = f"https://www.bing.com/images/async?q={clean_query}&first=1&count=16&scenario=ImageBasicHover&datsrc=N_I&layout=RowBased&mmasync=1"
    try:
        res = requests.get(url, headers=headers, timeout=6)
        img_urls = re.findall(r'murl&quot;:&quot;(https?://[^&]+)&quot;', res.text)
        if not img_urls:
            img_urls = re.findall(r'src=&quot;(https?://[^&]+)&quot;', res.text)
        
        # Lọc ảnh rác, ưu tiên ảnh sản phẩm định dạng lớn
        valid_urls = []
        for u in img_urls:
            if not any(skip in u.lower() for skip in ['logo', 'icon', 'banner', 'avatar', 'gif']):
                valid_urls.append(u)
        return valid_urls[:max_results]
    except Exception:
        return []

def download_and_validate_images(image_urls: list[str], max_images: int = 5) -> tuple[list[Image.Image], list[str]]:
    """Tải và xác thực ảnh chất lượng cao (4-5 ảnh), lọc bỏ icon, ảnh lỗi"""
    valid_images = []
    valid_urls = []
    session = requests.Session()
    session.headers.update(HEADERS)

    for url in image_urls:
        if len(valid_images) >= max_images:
            break
        try:
            resp = session.get(url, timeout=8)
            if resp.status_code == 200 and len(resp.content) > 1024:
                img = Image.open(BytesIO(resp.content))
                # Chỉ lấy ảnh có kích thước đủ lớn cho video (tối thiểu 200x200)
                if img.width >= 200 and img.height >= 200:
                    valid_images.append(img.convert("RGB"))
                    valid_urls.append(url)
        except Exception:
            continue

    return valid_images, valid_urls

def extract_from_shopee_input(raw_input: str) -> tuple[str, list[str]]:
    """
    Trích xuất tên sản phẩm và ảnh từ Shopee qua nhiều lớp:
    Lớp 1: Bóc từ đoạn chia sẻ từ App Shopee ("Mua [Tên] tại Shopee...")
    Lớp 2: Quét link rút gọn (s.shopee.vn, vn.shp.ee) bằng Social Bot Pre-render engine (lấy sạch tên gốc và ảnh CDN gốc)
    Lớp 3: Bóc từ slug URL (shopee.vn/Ten-San-Pham-i.xxx.yyy)
    Lớp 4: Quét toàn bộ HTML tìm thẻ meta, OpenGraph và ảnh CDN Shopee
    """
    title = ""
    img_urls = []

    # 1. Bóc từ đoạn văn bản người dùng copy từ app Shopee
    m_share = re.search(r'Mua\s+(.*?)\s+(?:với giá|tại Shopee|giảm giá|trên Shopee|giá tốt)', raw_input, re.IGNORECASE)
    if m_share:
        cand_title = m_share.group(1).strip()
        if len(cand_title) > 3:
            title = clean_product_title(cand_title)

    # 2. Tìm link URL thực tế trong chuỗi
    m_url = re.search(r'(https?://[^\s]+)', raw_input)
    target_url = m_url.group(1) if m_url else raw_input.strip()

    # 3. Với các link rút gọn của Shopee (s.shopee.vn, vn.shp.ee...), dùng cơ chế Social Bot Fetcher
    # Shopee luôn cung cấp SSR Pre-render đầy đủ cho Twitterbot / TelegramBot mà không bị chặn captcha/bot-check
    if any(k in target_url.lower() for k in ["s.shopee.vn", "shp.ee"]):
        for bot_ua in ['Twitterbot/1.0', 'TelegramBot (like TwitterBot)']:
            try:
                res = requests.get(target_url, headers={'User-Agent': bot_ua, 'Accept-Language': 'vi-VN,vi;q=0.9'}, timeout=8)
                if res.status_code == 200 and res.text:
                    # Lấy tên đầy đủ từ meta description: "Mua [Tên sản phẩm đầy đủ] giá tốt..."
                    m_desc = re.search(r'content=["\']Mua\s+(.*?)\s+(?:giá tốt|với giá|tại Shopee)', res.text, re.IGNORECASE)
                    if m_desc and not title:
                        title = clean_product_title(m_desc.group(1))

                    if not title:
                        m_og = re.search(r'<meta\s+property=["\']og:title["\']\s+content=["\'](.*?)["\']', res.text, re.IGNORECASE)
                        if m_og:
                            title = clean_product_title(m_og.group(1))

                    # Ảnh gốc chất lượng cao từ thẻ OpenGraph
                    m_imgs = re.findall(r'<meta\s+property=["\']og:(?:square_)?image["\']\s+content=["\'](.*?)["\']', res.text, re.IGNORECASE)
                    for u in m_imgs:
                        clean_u = re.sub(r'@aspect.*$', '', u)
                        if clean_u not in img_urls:
                            img_urls.append(clean_u)

                    if title:
                        break
            except Exception:
                pass

    # 4. Nếu chưa có tên hoặc là link thông thường, theo dõi chuyển hướng
    session = requests.Session()
    session.headers.update(HEADERS)
    final_url = target_url
    html = ""
    try:
        resp = session.get(target_url, allow_redirects=True, timeout=8)
        final_url = resp.url
        html = resp.text
    except Exception:
        pass

    decoded_url = unquote(final_url)

    # 5. Nếu chưa có tiêu đề, bóc từ slug URL dạng: shopee.vn/Ten-San-Pham-i.123.456 hoặc shopee.vn/shop/Ten-San-Pham-i.123.456
    if not title:
        m_slug = re.search(r'([^\/?#]+)-i\.\d+\.\d+', decoded_url)
        if m_slug:
            title = clean_product_title(m_slug.group(1).replace('-', ' '))
        else:
            path = urlparse(decoded_url).path.strip('/')
            parts = path.split('/')
            for p in parts:
                if '-i.' in p:
                    title = clean_product_title(p.split('-i.')[0].replace('-', ' '))
                    break

    # 5b. Nếu người dùng dán cả đoạn văn bản chia sẻ kèm link (ví dụ: "Dầu gội bưởi... https://s.shopee.vn/...")
    if not title:
        text_without_url = re.sub(r'https?://\S+', '', raw_input).strip()
        clean_cand = clean_product_title(text_without_url)
        if len(clean_cand) > 3:
            title = clean_cand

    # 5c. Thử bóc từ thẻ meta OpenGraph trong HTML nếu có
    if not title and html:
        m_og_t = re.search(r'<meta\s+(?:property|name)=["\']og:title["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE)
        if m_og_t:
            cand = clean_product_title(m_og_t.group(1))
            if cand and "shopee" not in cand.lower():
                title = cand
        if not title:
            m_t_tag = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE)
            if m_t_tag:
                cand = clean_product_title(m_t_tag.group(1))
                if cand and "shopee" not in cand.lower():
                    title = cand

    # 6. Cố gắng tìm ảnh gốc trên CDN Shopee từ HTML nếu có
    if html:
        found_hashes = re.findall(r'(?:down-vn\.img\.susercontent\.com|cf\.shopee\.vn)/file/([a-f0-9]{32}|sg-[a-z0-9\-]+|vn-[a-z0-9\-]+)', html)
        seen = set(img_urls)
        for h in found_hashes:
            u = f"https://down-vn.img.susercontent.com/file/{h}"
            if u not in seen:
                seen.add(u)
                img_urls.append(u)

    return title, img_urls

_BLOCKED_TIKTOK_TITLES = {
    "security check",
    "tiktok shop",
    "tiktok",
    "tiktok - make your day",
    "just a moment",
    "access denied",
    "verify to continue",
}


def _extract_tiktok_og_info(url: str) -> tuple[str, str]:
    """Bóc tên và ảnh sản phẩm gốc từ tham số og_info trong URL chuyển hướng của TikTok Shop."""
    if not url or "og_info=" not in url:
        return "", ""
    try:
        qs = parse_qs(urlparse(url).query)
        og_raw = qs.get("og_info", [""])[0]
        if not og_raw:
            return "", ""
        og = json.loads(og_raw)
        og_title = clean_product_title(str(og.get("title") or ""))
        og_image = str(og.get("image") or "").strip()
        return og_title, og_image
    except Exception:
        return "", ""


def extract_from_tiktok_input(raw_input: str) -> tuple[str, list[str]]:
    """Trích xuất tên và danh sách URL ảnh từ TikTok Shop (bao gồm link rút gọn vt.tiktok.com)."""
    title = ""
    img_urls = []

    m_url = re.search(r'(https?://[^\s]+)', raw_input)
    target_url = m_url.group(1) if m_url else raw_input.strip()

    # 1. Thử bóc trực tiếp từ URL người dùng dán nếu đã có sẵn og_info
    og_t, og_i = _extract_tiktok_og_info(target_url)
    if og_t:
        title = og_t
    if og_i:
        img_urls.append(og_i)

    # 2. Theo dõi redirect của link rút gọn (vt.tiktok.com / vm.tiktok.com) để lấy Location chứa og_info
    session = requests.Session()
    session.headers.update(HEADERS)
    html = ""
    try:
        r_hop = session.get(target_url, allow_redirects=False, timeout=8)
        loc = r_hop.headers.get("location") or ""
        if loc:
            hop_t, hop_i = _extract_tiktok_og_info(loc)
            if hop_t and not title:
                title = hop_t
            if hop_i and hop_i not in img_urls:
                img_urls.append(hop_i)
    except Exception:
        pass

    try:
        resp = session.get(target_url, allow_redirects=True, timeout=8)
        for hist_u in [h.url for h in resp.history] + [resp.url]:
            h_t, h_i = _extract_tiktok_og_info(hist_u)
            if h_t and not title:
                title = h_t
            if h_i and h_i not in img_urls:
                img_urls.append(h_i)
        html = resp.text
    except Exception:
        pass

    # Nếu chưa lấy được từ og_info và HTML bị trống, thử với social bot header
    if (not html or "<title>" not in html.lower()) and not title:
        for bot_ua in ['facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)', 'Twitterbot/1.0']:
            try:
                bot_resp = requests.get(target_url, headers={'User-Agent': bot_ua}, timeout=8)
                if bot_resp.status_code == 200 and bot_resp.text:
                    html = bot_resp.text
                    break
            except Exception:
                pass

    if html:
        is_blocked_page = any(b in html.lower() for b in ["<title>security check</title>", "verify to continue"])
        if not is_blocked_page:
            if not title:
                m_og_title = re.search(r'<meta\s+(?:property|name)=["\']og:title["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE)
                if m_og_title:
                    cand = clean_product_title(m_og_title.group(1))
                    if cand and cand.lower() not in _BLOCKED_TIKTOK_TITLES:
                        title = cand
                else:
                    m_title_tag = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE)
                    if m_title_tag:
                        cand = clean_product_title(m_title_tag.group(1))
                        if cand and cand.lower() not in _BLOCKED_TIKTOK_TITLES:
                            title = cand

            m_og_img = re.search(r'<meta\s+(?:property|name)=["\']og:image["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE)
            if m_og_img:
                u_og = m_og_img.group(1)
                if "tts-logo" not in u_og.lower() and u_og not in img_urls:
                    img_urls.append(u_og)

            tiktok_imgs = re.findall(r'https?://[a-zA-Z0-9\.\-_]+\.(?:ibyteimg\.com|tiktokcdn\.com|byteoversea\.com)/[a-zA-Z0-9\.\-_/]+', html)
            for t_img in tiktok_imgs:
                if any(ext in t_img.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp', 'tplv']) and "tts-logo" not in t_img.lower() and t_img not in img_urls:
                    img_urls.append(t_img)

    return title, img_urls

def fetch_product_info_from_url(raw_input: str, max_images: int = 5) -> dict:
    """
    Truy cập link hoặc văn bản chia sẻ sản phẩm (Shopee, TikTok Shop hoặc Web bất kỳ):
    - Tự động nhận diện Tên sản phẩm chính xác
    - Tự động tải về bộ 4-5 ảnh sản phẩm đẹp, chất lượng cao nhất dưới dạng PIL Image
    """
    raw_input = raw_input.strip()
    if not raw_input:
        return {"success": False, "error": "Chưa nhập link hoặc thông tin sản phẩm!"}

    platform = "Sàn TMĐT"
    input_lower = raw_input.lower()
    if "shopee" in input_lower or "shp.ee" in input_lower:
        platform = "Shopee"
        title, raw_img_urls = extract_from_shopee_input(raw_input)
    elif "tiktok" in input_lower:
        platform = "TikTok Shop"
        title, raw_img_urls = extract_from_tiktok_input(raw_input)
    else:
        platform = "Sản Phẩm"
        # Thử cả 2 phương pháp
        title, raw_img_urls = extract_from_shopee_input(raw_input)
        if not title:
            title, raw_img_urls = extract_from_tiktok_input(raw_input)

    # Nếu không có link hoặc không lấy được tiêu đề, dùng trực tiếp chuỗi văn bản làm tên sản phẩm
    if not title:
        # Tách bỏ URL nếu người dùng dán kèm cả link và tên
        text_without_url = re.sub(r'https?://\S+', '', raw_input).strip()
        clean_text = clean_product_title(text_without_url if text_without_url else raw_input)
        if len(clean_text) > 3 and not clean_text.startswith("http"):
            title = clean_text

    # BƯỚC QUAN TRỌNG: Nếu chưa có đủ 3 ảnh hoặc sàn TMĐT chặn tải ảnh trực tiếp,
    # kích hoạt công cụ tìm kiếm hình ảnh sản phẩm chất lượng cao (1024x1024) dựa trên Tên sản phẩm!
    if title and len(raw_img_urls) < max_images:
        more_imgs = search_high_res_product_images(title, max_results=max_images * 2)
        for u in more_imgs:
            if u not in raw_img_urls:
                raw_img_urls.append(u)

    # Tải và lọc các ảnh thực tế
    images, valid_urls = download_and_validate_images(raw_img_urls, max_images=max_images)

    if not title and not images:
        return {
            "success": False,
            "error": f"Không thể lấy thông tin từ link {platform}. Bạn hãy dán link sản phẩm khác hoặc nhập thẳng Tên sản phẩm vào nhé!"
        }

    return {
        "success": True,
        "platform": platform,
        "title": title or "Sản Phẩm Hot Trend",
        "images": images,
        "image_urls": valid_urls,
        "error": ""
    }
