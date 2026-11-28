import os
import re
import json
import requests
from io import BytesIO
from PIL import Image
from urllib.parse import urlparse, unquote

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
    title = re.sub(r'\[.*?\]\s*', '', title) # Bỏ mã [Mã FREESHIP]
    title = re.sub(r'\s+', ' ', title).strip()
    return title

def download_and_validate_images(image_urls: list[str], max_images: int = 3) -> tuple[list[Image.Image], list[str]]:
    """Tải và xác thực ảnh chất lượng cao, lọc bỏ icon, ảnh lỗi"""
    valid_images = []
    valid_urls = []
    session = requests.Session()
    session.headers.update(HEADERS)

    for url in image_urls:
        if len(valid_images) >= max_images:
            break
        try:
            resp = session.get(url, timeout=10)
            if resp.status_code == 200 and len(resp.content) > 1024:
                img = Image.open(BytesIO(resp.content))
                # Chỉ lấy ảnh có kích thước đủ lớn cho video (tối thiểu 200x200)
                if img.width >= 200 and img.height >= 200:
                    valid_images.append(img.convert("RGB"))
                    valid_urls.append(url)
        except Exception:
            continue

    return valid_images, valid_urls

def extract_from_shopee(final_url: str, html: str, session: requests.Session) -> tuple[str, list[str]]:
    """Trích xuất tên và danh sách URL ảnh từ sản phẩm Shopee"""
    title = ""
    img_urls = []

    # 1. Thử lấy item_id và shop_id từ URL để gọi API chính thức
    m = re.search(r'i\.(\d+)\.(\d+)', final_url) or re.search(r'product/(\d+)/(\d+)', final_url)
    if m:
        shop_id, item_id = m.group(1), m.group(2)
        try:
            api_url = f"https://shopee.vn/api/v4/item/get?itemid={item_id}&shopid={shop_id}"
            res_api = session.get(api_url, timeout=6)
            if res_api.status_code == 200:
                data = res_api.json().get("data", {})
                if data and "name" in data:
                    title = clean_product_title(data.get("name", ""))
                    raw_images = data.get("images", [])
                    for img_hash in raw_images:
                        img_urls.append(f"https://down-vn.img.susercontent.com/file/{img_hash}")
        except Exception:
            pass

    # 2. Nếu chưa có tiêu đề, tìm trong JSON-LD hoặc thẻ OpenGraph
    if not title:
        m_og_title = re.search(r'<meta\s+(?:property|name)=["\']og:title["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE)
        if m_og_title:
            title = clean_product_title(m_og_title.group(1))
        else:
            m_title_tag = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE)
            if m_title_tag:
                title = clean_product_title(m_title_tag.group(1))

    # 3. Trích xuất danh sách ảnh từ mã nguồn trang Shopee nếu chưa đủ
    if len(img_urls) < 3:
        # Tìm tất cả hash ảnh Shopee 32 ký tự hex
        found_hashes = re.findall(r'(?:down-vn\.img\.susercontent\.com|cf\.shopee\.vn)/file/([a-f0-9]{32})', html)
        seen = set()
        for h in found_hashes:
            if h not in seen:
                seen.add(h)
                img_urls.append(f"https://down-vn.img.susercontent.com/file/{h}")

    # OpenGraph image dự phòng
    m_og_img = re.search(r'<meta\s+(?:property|name)=["\']og:image["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE)
    if m_og_img and m_og_img.group(1) not in img_urls:
        img_urls.insert(0, m_og_img.group(1))

    return title, img_urls

def extract_from_tiktok(final_url: str, html: str) -> tuple[str, list[str]]:
    """Trích xuất tên và danh sách URL ảnh từ TikTok Shop"""
    title = ""
    img_urls = []

    # 1. Tiêu đề từ OpenGraph hoặc title tag
    m_og_title = re.search(r'<meta\s+(?:property|name)=["\']og:title["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE)
    if m_og_title:
        title = clean_product_title(m_og_title.group(1))
    else:
        m_title_tag = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE)
        if m_title_tag:
            title = clean_product_title(m_title_tag.group(1))

    # 2. Tìm ảnh từ thẻ OpenGraph
    m_og_img = re.search(r'<meta\s+(?:property|name)=["\']og:image["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE)
    if m_og_img:
        img_urls.append(m_og_img.group(1))

    # 3. Tìm khối JSON __UNIVERSAL_DATA_FOR_REHYDRATION__ của TikTok
    m_json = re.search(r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', html, re.DOTALL)
    if m_json:
        try:
            data = json.loads(m_json.group(1))
            # Quét đệ quy tìm tất cả url_list hoặc image URLs
            str_data = m_json.group(1)
            tiktok_imgs = re.findall(r'https?://[a-zA-Z0-9\.\-_]+\.(?:ibyteimg\.com|tiktokcdn\.com|byteoversea\.com)/[a-zA-Z0-9\.\-_/]+', str_data)
            for t_img in tiktok_imgs:
                if any(ext in t_img.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp', 'tplv']) and t_img not in img_urls:
                    img_urls.append(t_img)
        except Exception:
            pass

    # 4. Regex tổng quát tìm ảnh trên CDN TikTok trong HTML
    if len(img_urls) < 3:
        all_imgs = re.findall(r'https?://[a-zA-Z0-9\.\-_]+\.(?:ibyteimg\.com|tiktokcdn\.com|byteoversea\.com)/[a-zA-Z0-9\.\-_/]+', html)
        for im in all_imgs:
            if im not in img_urls and ('thumb' in im or 'tplv' in im or 'jpg' in im or 'jpeg' in im or 'png' in im or 'webp' in im):
                img_urls.append(im)

    return title, img_urls

def extract_from_generic(html: str) -> tuple[str, list[str]]:
    """Trích xuất tiêu đề và ảnh từ trang web bất kỳ (Lazada, Tiki, v.v.)"""
    title = ""
    img_urls = []

    m_title = re.search(r'<meta\s+(?:property|name)=["\']og:title["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE)
    if m_title:
        title = clean_product_title(m_title.group(1))
    else:
        m_tag = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE)
        if m_tag:
            title = clean_product_title(m_tag.group(1))

    # Thẻ ảnh OpenGraph
    for m in re.finditer(r'<meta\s+(?:property|name)=["\'](?:og:image|twitter:image)["\']\s+content=["\'](.*?)["\']', html, re.IGNORECASE):
        u = m.group(1)
        if u and u not in img_urls:
            img_urls.append(u)

    # Thẻ img src chất lượng cao
    all_img_tags = re.findall(r'<img[^>]+src=["\'](https?://[^"\']+\.(?:jpg|jpeg|png|webp)[^"\']*)["\']', html, re.IGNORECASE)
    for im in all_img_tags:
        if im not in img_urls and not any(skip in im.lower() for skip in ['logo', 'icon', 'banner', 'avatar', 'badge']):
            img_urls.append(im)

    return title, img_urls

def fetch_product_info_from_url(url: str, max_images: int = 3) -> dict:
    """
    Truy cập link sản phẩm (Shopee, TikTok Shop hoặc Web bất kỳ):
    - Tự động theo dõi link rút gọn (s.shopee.vn, vn.shp.ee, vt.tiktok.com)
    - Tự động bóc tách Tên sản phẩm
    - Tự động tải về 3 ảnh sản phẩm đẹp nhất dưới dạng PIL Image
    """
    url = url.strip()
    if not url:
        return {"success": False, "error": "Chưa nhập link sản phẩm!"}

    if not url.startswith("http://") and not url.startswith("https://"):
        url = "https://" + url

    session = requests.Session()
    session.headers.update(HEADERS)

    try:
        # Theo dõi chuyển hướng để lấy URL đích thực
        resp = session.get(url, allow_redirects=True, timeout=12)
        final_url = resp.url
        html = resp.text

        platform = "Sàn TMĐT"
        if "shopee.vn" in final_url or "shp.ee" in url or "shopee" in url.lower():
            platform = "Shopee"
            title, raw_img_urls = extract_from_shopee(final_url, html, session)
        elif "tiktok.com" in final_url or "tiktok" in url.lower():
            platform = "TikTok Shop"
            title, raw_img_urls = extract_from_tiktok(final_url, html)
        else:
            platform = "Website Sản Phẩm"
            title, raw_img_urls = extract_from_generic(html)

        # Tải và lọc các ảnh thực tế
        images, valid_urls = download_and_validate_images(raw_img_urls, max_images=max_images)

        if not title and not images:
            return {
                "success": False,
                "error": f"Không thể lấy thông tin từ link {platform}. Bạn vui lòng kiểm tra lại link sản phẩm nhé!"
            }

        return {
            "success": True,
            "platform": platform,
            "title": title or "Sản Phẩm Mới",
            "images": images,
            "image_urls": valid_urls,
            "error": ""
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Lỗi khi truy cập link: {str(e)}"
        }
