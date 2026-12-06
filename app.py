import os
import sys
import re
import glob
import time
import hashlib
import socket
import subprocess
import traceback
import unicodedata
from datetime import datetime, timedelta
import streamlit as st
from PIL import Image
from streamlit_paste_button import paste_image_button

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import DIRS, VOICES, DEFAULT_VOICE
from modules.script_generator import get_script_by_channel
from modules.voice_engine import create_voice_and_srt
from modules.video_engine import render_vertical_video
from modules.broll_engine import download_video_from_url, render_broll_video
from modules.ai_copywriter import (
    auto_generate_features_and_benefits,
    compose_muse_video_prompt,
    compose_post_caption,
    VIDEO_STYLES
)
from modules.character_manager import get_channel_slug
from modules.gemini_engine import (
    get_gemini_api_key,
    save_gemini_api_key,
    is_gemini_available,
    test_gemini_connection,
    generate_affiliate_content_with_gemini
)
from modules.social_manager import (
    load_social_config,
    save_social_config,
    add_tiktok_channel,
    delete_tiktok_channel,
    is_tiktok_logged_in,
    launch_tiktok_login_window,
    post_video_to_tiktok,
    fetch_facebook_pages,
    publish_facebook_reel,
    check_facebook_token_permissions,
    get_permanent_page_token,
    compose_facebook_caption,
    clean_tiktok_caption
)
from modules.product_crawler import fetch_product_info_from_url
from modules.image_enhancer import (
    generate_google_flow_prompts,
    enhance_and_uniquify_image,
    compose_pro_image_prompt,
    compose_3_pro_prompts,
    compose_5_pro_prompts,
    compose_all_pro_prompts
)
from modules.google_flow_automation import (
    is_google_flow_logged_in,
    generate_image_from_google_flow,
    generate_3_images_from_google_flow,
    generate_batch_images_from_google_flow,
    generate_video_from_google_flow
)
from modules.tunnel_manager import (
    APP_PORT,
    generate_qr_png_bytes,
    get_lan_ip,
    get_live_tunnel_provider,
    get_live_tunnel_url,
    start_online_tunnel,
    stop_online_tunnel
)
from create_sample_assets import create_product_slide, create_clean_background_slide

# Cấu hình giao diện Streamlit
st.set_page_config(
    page_title="AI Video Affiliate Studio",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS cho giao diện hiện đại phong cách TikTok / CapCut
st.markdown("""
<style>
    .main-title {
        font-size: 2.2rem;
        font-weight: 800;
        background: linear-gradient(90deg, #FE2C55, #25F4EE);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0px;
    }
    .sub-title {
        color: #888;
        font-size: 1.05rem;
        margin-bottom: 25px;
    }
    .stButton>button {
        background: linear-gradient(90deg, #FE2C55, #FF0050);
        color: white;
        font-weight: 700;
        border-radius: 8px;
        padding: 0.6rem 1.5rem;
        border: none;
        transition: 0.3s;
    }
    .stButton>button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 15px rgba(254, 44, 85, 0.4);
    }
    .paste-box {
        border: 2px dashed #25F4EE;
        padding: 15px;
        border-radius: 10px;
        background: rgba(37, 244, 238, 0.05);
        margin-bottom: 15px;
    }
    .broll-box {
        border: 2px solid #25F4EE;
        padding: 15px;
        border-radius: 10px;
        background: rgba(37, 244, 238, 0.05);
        margin-bottom: 15px;
    }
</style>
""", unsafe_allow_html=True)

# Khởi tạo session state lưu ảnh dán từ clipboard và dữ liệu nhập liệu
if "pasted_images" not in st.session_state:
    st.session_state["pasted_images"] = []
if "pasted_hashes" not in st.session_state:
    st.session_state["pasted_hashes"] = set()
if "paste_counter" not in st.session_state:
    st.session_state["paste_counter"] = 0
if "input_prod_name" not in st.session_state:
    st.session_state["input_prod_name"] = ""
if "input_prod_feat" not in st.session_state:
    st.session_state["input_prod_feat"] = ""
if "input_prod_bene" not in st.session_state:
    st.session_state["input_prod_bene"] = ""

def get_image_hash(img):
    """Tính mã băm để chống trùng lặp ảnh khi Streamlit tự động tải lại trang"""
    try:
        return hashlib.md5(img.tobytes()).hexdigest()
    except Exception:
        return str(id(img))

_APP_DIR = os.path.dirname(os.path.abspath(__file__))

# SIDEBAR: Quản lý kênh và giọng đọc
with st.sidebar:
    with st.expander("📲 Kết Nối Điện Thoại (4G / Wi-Fi)", expanded=False):
        st.markdown("**📶 1. Ở Cùng Nhà (Mạng Wi-Fi - Khuyên dùng):**")
        _lan_ip = get_lan_ip()
        _wifi_url = f"http://{_lan_ip}:{APP_PORT}"
        st.code(_wifi_url, language="text")
        _wifi_qr_bytes = generate_qr_png_bytes(_wifi_url)
        if _wifi_qr_bytes:
            st.image(_wifi_qr_bytes, caption="Quét mã QR Wi-Fi (cùng mạng nhà, nhanh & ổn định)", width=180)
        st.caption("👉 Mở Camera / Zalo quét QR trên hoặc gõ link vào trình duyệt điện thoại.")
        
        st.markdown("---")
        st.markdown("**🌐 2. Dùng 4G / Ra Ngoài Đường:**")
        qr_img_file = os.path.join(_APP_DIR, "qr_code_online.png")
        live_url = get_live_tunnel_url(_APP_DIR)
        
        if live_url:
            _provider_label = get_live_tunnel_provider(_APP_DIR)
            _prov_note = f" ({_provider_label})" if _provider_label else ""
            st.success(f"🟢 **Link 4G đang hoạt động{_prov_note}:**\n[{live_url}]({live_url})")
            st.code(live_url, language="text")
            _online_qr_bytes = generate_qr_png_bytes(live_url)
            if _online_qr_bytes:
                st.image(_online_qr_bytes, caption="Quét mã QR 4G bằng Camera / Zalo", width=180)
            elif os.path.exists(qr_img_file):
                st.image(qr_img_file, caption="Quét mã QR 4G bằng Camera / Zalo", width=180)
            if ".lhr.life" in live_url:
                st.caption("ℹ️ Link dự phòng `localhost.run` có thể tự đổi tên miền sau vài phút. Nếu không vào được hãy bấm **Làm mới QR** hoặc **Tạo lại Link 4G**.")
            col_qr_r, col_qr_s = st.columns(2)
            with col_qr_r:
                if st.button("🔄 Làm mới QR", key="btn_refresh_4g_sidebar", use_container_width=True):
                    st.rerun()
            with col_qr_s:
                if st.button("🛑 Tắt Link 4G", key="btn_stop_4g_sidebar", use_container_width=True):
                    stop_online_tunnel(_APP_DIR)
                    st.toast("🛑 Đã tắt đường hầm 4G.", icon="✅")
                    st.rerun()
        else:
            st.warning("⚪ **Đường hầm 4G hiện chưa bật** (nên link 4G cũ không mở được).")
            if st.button("🚀 Bật Link 4G & Tạo Mã QR Ngay (1 Click)", key="btn_start_4g_sidebar", type="primary", use_container_width=True):
                with st.spinner("🌐 Đang thiết lập đường link 4G bảo mật (có thể mất 5-15 giây)..."):
                    new_4g_url, provider_name, _ = start_online_tunnel(_APP_DIR, port=APP_PORT, detached=True)
                if new_4g_url:
                    st.toast(f"🎉 Đã bật link 4G thành công qua {provider_name}!", icon="🚀")
                    st.rerun()
                else:
                    st.error("❌ Không thể khởi tạo link 4G (Cloudflare & SSH đều lỗi hoặc mạng chặn tunnel). Bạn hãy dùng mã QR Wi-Fi ở trên hoặc chạy `CHAY_ONLINE_4G.bat`.")

    st.markdown("### 📱 Quản Lý Đa Kênh MXH")
    with st.expander("🌐 Kết Nối Đa Tài Khoản TikTok & Facebook", expanded=True):
        tab_soc_tt, tab_soc_fb = st.tabs(["🎵 TikTok (Đa Kênh)", "📘 Facebook (Fanpage)"])
        
        with tab_soc_tt:
            st.caption("Quản lý tài khoản TikTok độc lập (mỗi nick 1 Profile Chrome riêng biệt không bao giờ bị đá phiên):")
            soc_cfg = load_social_config()
            tt_channels = soc_cfg.get("tiktok_channels", [])
            
            for idx_ch, ch in enumerate(tt_channels):
                c_slug = ch["slug"]
                c_name = ch["name"]
                c_icon = ch.get("icon", "📱")
                is_in = is_tiktok_logged_in(c_slug)
                status_icon = "🟢 Đã kết nối" if is_in else "⚪ Chưa kết nối"
                
                with st.container(border=True):
                    col_tt_n, col_tt_act = st.columns([1.1, 1.2])
                    with col_tt_n:
                        st.markdown(f"**{c_icon} {c_name}**")
                        st.caption(f"Trạng thái: {status_icon}")
                    with col_tt_act:
                        if st.button(f"🚀 Mở Đăng Nhập", key=f"btn_login_tt_{c_slug}", use_container_width=True):
                            bpath = launch_tiktok_login_window(c_slug, c_name)
                            if bpath:
                                st.session_state[f"opened_tt_{c_slug}"] = os.path.basename(bpath)
                            st.toast(f"Đang mở Chrome cho kênh {c_name}...", icon="🚀")
                        
                        col_sub_btn1, col_sub_btn2 = st.columns(2)
                        with col_sub_btn1:
                            if st.button("🔄 Kiểm tra", key=f"btn_chk_tt_{c_slug}", use_container_width=True):
                                st.rerun()
                        with col_sub_btn2:
                            if len(tt_channels) > 1:
                                if st.button("🗑️ Xóa", key=f"btn_del_tt_{c_slug}", use_container_width=True):
                                    delete_tiktok_channel(c_slug)
                                    st.toast(f"Đã xóa kênh {c_name}!", icon="🗑️")
                                    st.rerun()

                    # Hướng dẫn chi tiết và link mở trực tiếp nếu trình duyệt chưa bật
                    st.markdown(
                        f"👉 **File đăng nhập:** Bấm đúp vào file `{os.path.join(os.path.dirname(os.path.abspath(__file__)), f'login_tiktok_{c_slug}.bat')}` trong thư mục dự án.\n\n"
                        f"[👉 **Bấm vào đây để mở trang TikTok Creator Studio**](https://www.tiktok.com/creator-center/upload)"
                    )

            with st.expander("➕ Thêm Kênh TikTok Mới", expanded=False):
                new_ch_name = st.text_input("Tên kênh mới:", placeholder="Ví dụ: TikTok Đồ Gia Dụng 02", key="input_new_tt_channel")
                new_ch_icon = st.selectbox("Biểu tượng:", ["📱", "🏠", "👗", "💄", "⚡", "🔥"], key="select_new_tt_icon")
                if st.button("➕ Thêm Kênh Này", key="btn_add_tt_channel", use_container_width=True):
                    if new_ch_name.strip():
                        add_tiktok_channel(new_ch_name.strip(), new_ch_icon)
                        st.toast(f"✅ Đã thêm kênh {new_ch_name}!", icon="🎉")
                        st.rerun()
                    else:
                        st.warning("Vui lòng nhập tên kênh!")

        with tab_soc_fb:
            st.caption("Quản lý và đăng Facebook Reels lên Fanpage qua Meta Graph API:")
            soc_cfg = load_social_config()
            fb_cfg = soc_cfg.get("facebook_config", {})
            current_fb_tok = fb_cfg.get("user_token", "")
            
            # --- CÁCH 1: KẾT NỐI NHANH BẰNG TOKEN (KHUYÊN DÙNG, DỄ NHẤT) ---
            st.markdown("#### ⚡ Cách 1: Kết Nối Trực Tiếp (Đơn Giản Nhất — 30 Giây)")
            st.markdown(
                """
                1. Mở [👉 **Graph API Explorer**](https://developers.facebook.com/tools/explorer/)
                2. Tại mục **User or Page**: Chọn trực tiếp **Fanpage của bạn** (Ví dụ: `HReview`).
                3. Tích chọn các quyền: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`.
                4. Bấm **Generate Access Token** -> Copy mã Token dán vào ô bên dưới:
                """
            )
            input_fb_tok = st.text_input(
                "Mã Meta Access Token:",
                value=current_fb_tok,
                placeholder="Dán mã Token bắt đầu bằng EAAG... hoặc EAA... vào đây",
                key="input_fb_user_token",
                help="Dán mã token lấy từ Graph API Explorer vào đây rồi bấm 'Lưu & Kết Nối Fanpage'"
            )
            
            col_fb_b1, col_fb_b2 = st.columns([1.5, 1.0])
            with col_fb_b1:
                if st.button("⚡ Lưu & Kết Nối Fanpage", key="btn_save_and_fetch_fb", type="primary", use_container_width=True):
                    cleaned_tok = input_fb_tok.strip()
                    if not cleaned_tok:
                        st.warning("⚠️ Vui lòng dán mã Token (bắt đầu bằng EAA...) vào ô trên trước nhé!")
                    else:
                        with st.spinner("Đang kết nối Facebook Graph API..."):
                            ok, pages, msg = fetch_facebook_pages(cleaned_tok)
                        if ok:
                            fb_cfg["saved_pages"] = pages
                            fb_cfg["user_token"] = cleaned_tok
                            soc_cfg["facebook_config"] = fb_cfg
                            save_social_config(soc_cfg)
                            st.toast("✅ Đã kết nối Fanpage thành công!", icon="🎉")
                            st.rerun()
                        else:
                            st.error(f"❌ {msg}")
            
            with col_fb_b2:
                if current_fb_tok or fb_cfg.get("saved_pages"):
                    if st.button("🗑️ Xóa Token", key="btn_clear_fb_token", use_container_width=True):
                        fb_cfg["user_token"] = ""
                        fb_cfg["saved_pages"] = []
                        soc_cfg["facebook_config"] = fb_cfg
                        save_social_config(soc_cfg)
                        if "input_fb_user_token" in st.session_state:
                            st.session_state["input_fb_user_token"] = ""
                        st.toast("🗑️ Đã xóa sạch token Facebook!", icon="✨")
                        st.rerun()
            
            saved_pages = fb_cfg.get("saved_pages", [])
            if saved_pages:
                st.markdown(f"**Danh sách Fanpage đã kết nối ({len(saved_pages)}):**")
                for p in saved_pages:
                    p_tok = p.get("access_token", current_fb_tok)
                    has_perm, status_code, _ = check_facebook_token_permissions(p_tok)
                    if has_perm:
                        st.success(f"🟢 **{p['name']}** (`ID: {p['id']}`) — ✅ Sẵn sàng đăng Reels")
                    elif status_code == "expired":
                        st.error(f"🔴 **{p['name']}** (`ID: {p['id']}`) — ⏳ Token đã HẾT HẠN (Session Expired)! Bạn hãy dán token mới bên trên và bấm Lưu.")
                    elif status_code == "missing_perm":
                        st.warning(f"⚠️ **{p['name']}** (`ID: {p['id']}`) — ❌ Thiếu quyền `pages_manage_posts`")
                    else:
                        st.warning(f"⚠️ **{p['name']}** (`ID: {p['id']}`) — ❌ Token không hợp lệ hoặc lỗi mạng")
            else:
                st.info("⚪ Chưa có Fanpage nào được kết nối.")
                
            # --- CÁCH 2: KÍCH HOẠT TOKEN VĨNH VIỄN QUA APP ID & SECRET ---
            st.markdown("---")
            with st.expander("♾️ Cách 2: Tự Động Kích Hoạt Token VĨNH VIỄN (Bằng App ID & App Secret)"):
                st.markdown(
                    """
                    > **Lưu ý quan trọng**: Để Meta cấp Token vĩnh viễn, bạn **bắt buộc phải có đủ 3 thông tin**:
                    > 1. **Mã Token tạm thời** (để Meta xác định tài khoản Facebook nào đang cấp quyền).
                    > 2. **App ID & App Secret** (để Meta cấp phép cho ứng dụng của bạn dùng vĩnh viễn).
                    """
                )
                perm_token_val = input_fb_tok.strip() or current_fb_tok.strip()
                perm_token_input = st.text_input(
                    "1️⃣ Mã Token tạm thời (lấy từ Graph API Explorer):",
                    value=perm_token_val,
                    placeholder="Dán mã EAAG... hoặc EAA... vào đây",
                    key="input_perm_token_direct"
                )
                perm_app_id = st.text_input(
                    "2️⃣ App ID (ID ứng dụng Meta):",
                    value=fb_cfg.get("app_id", ""),
                    placeholder="Ví dụ: 123456789012345",
                    key="input_perm_app_id"
                )
                perm_app_secret = st.text_input(
                    "3️⃣ App Secret (Khóa bí mật của ứng dụng):",
                    value=fb_cfg.get("app_secret", ""),
                    type="password",
                    placeholder="Chuỗi ký tự bí mật trong Cài đặt ứng dụng Meta",
                    key="input_perm_app_secret"
                )
                
                if st.button("🚀 Kích Hoạt Token Fanpage Vĩnh Viễn", key="btn_activate_perm_fb", use_container_width=True):
                    tok_to_use = perm_token_input.strip() or input_fb_tok.strip() or current_fb_tok.strip()
                    app_id_to_use = perm_app_id.strip()
                    app_secret_to_use = perm_app_secret.strip()
                    
                    if not tok_to_use:
                        st.warning("⚠️ Bạn chưa nhập **Mã Token tạm thời ở ô số 1️⃣**! Hãy mở [Graph API Explorer](https://developers.facebook.com/tools/explorer/) bấm Generate Token rồi dán vào ô 1️⃣ nhé.")
                    elif not app_id_to_use:
                        st.warning("⚠️ Bạn chưa nhập **App ID ở ô số 2️⃣**!")
                    elif not app_secret_to_use:
                        st.warning("⚠️ Bạn chưa nhập **App Secret ở ô số 3️⃣**!")
                    else:
                        with st.spinner("Đang kích hoạt Token Vĩnh Viễn từ Meta..."):
                            ok, pages, msg = get_permanent_page_token(tok_to_use, app_id_to_use, app_secret_to_use)
                        if ok:
                            fb_cfg["saved_pages"] = pages
                            fb_cfg["app_id"] = app_id_to_use
                            fb_cfg["app_secret"] = app_secret_to_use
                            if pages and pages[0].get("access_token"):
                                fb_cfg["user_token"] = pages[0]["access_token"]
                            soc_cfg["facebook_config"] = fb_cfg
                            save_social_config(soc_cfg)
                            st.success(f"{msg}")
                            st.balloons()
                            st.rerun()
                        else:
                            st.error(f"❌ {msg}")

    st.markdown("---")
    st.markdown("### ⚙️ Cấu Hình Kênh")
    cur_ch = st.session_state.get("current_channel", "Đồ Gia Dụng")
    ch_idx = 0
    if "Thời Trang" in cur_ch:
        ch_idx = 1
    elif "Mỹ Phẩm" in cur_ch:
        ch_idx = 2

    channel = st.selectbox(
        "🎯 Chọn Kênh TikTok / Reels:",
        ["🏠 Đồ Gia Dụng", "👗 Thời Trang Nữ", "💄 Mỹ Phẩm"],
        index=ch_idx
    )
    clean_channel_name = channel.split(" ", 1)[1]
    
    # Tự động cập nhật lại khi người dùng đổi Kênh ở thanh bên
    if "current_channel" not in st.session_state:
        st.session_state["current_channel"] = clean_channel_name
    elif st.session_state["current_channel"] != clean_channel_name:
        st.session_state["current_channel"] = clean_channel_name
        curr_name = st.session_state.get("input_prod_name", "").strip()
        if curr_name:
            first_img = st.session_state["pasted_images"][0] if st.session_state.get("pasted_images") else None
            res = generate_affiliate_content_with_gemini(curr_name, clean_channel_name, image_input=first_img)
            st.session_state["input_prod_feat"] = res["feature"]
            st.session_state["input_prod_bene"] = res["benefit"]
            st.session_state["script_content"] = "\n".join(res["script_sentences"])
            st.session_state["muse_prompt_content"] = res["muse_prompt"]
            st.session_state["post_caption"] = res.get("post_caption", "")
            st.session_state["script_counter"] = st.session_state.get("script_counter", 0) + 1
        st.rerun()
    
    st.markdown("---")
    voice_choice = st.radio(
        "🎙️ Chọn Giọng Đọc AI:",
        ["Nữ - Hoài My (Ngọt ngào, tự nhiên)", "Nam - Nam Minh (Trầm ấm, uy tín)"],
        index=0
    )
    selected_voice = VOICES["nu_hoaimy"] if "Hoài My" in voice_choice else VOICES["nam_namminh"]
    voice_speed = st.slider(
        "⚡ Tốc Độ Đọc AI:",
        min_value=0.80,
        max_value=1.50,
        value=1.15,
        step=0.05,
        format="%.2fx",
        help="Mặc định 1.15x (nhanh hơn một chút, nhịp review TikTok cuốn hút). Kéo sang phải để đọc nhanh hơn hoặc về 1.00x để đọc bình thường."
    )
    
    st.markdown("---")
    st.markdown("### 🔌 Kết Nối Công Cụ AI Tự Động")
    with st.container(border=True):
        gf_conn = is_google_flow_logged_in()

        if gf_conn:
            st.markdown("🟢 **Google Flow (Ảnh & Video):** `Đã kết nối` ✅")
        else:
            st.markdown("⚪ **Google Flow (Ảnh & Video):** `Chưa kết nối` ❌")
            st.caption("Bấm đúp file `login_google_flow.bat` để đăng nhập 1 lần.")

        if st.button("🔄 Kiểm Tra Lại Kết Nối", key="btn_recheck_tools_sidebar", use_container_width=True):
            st.rerun()

    st.markdown("---")
    st.markdown("### 🧠 Bộ Não AI (Google Gemini)")
    gemini_key = get_gemini_api_key()
    has_gemini = bool(gemini_key)
    if has_gemini:
        st.success("🟢 **Google Gemini AI ĐANG BẬT!**\n\nAI thật tự động đọc hiểu bản chất sản phẩm, viết kịch bản sáng tạo chuyển đổi cao.")
    else:
        st.info("🟡 **Đang dùng bộ máy tối ưu cục bộ**\n\nNhập Gemini API Key bên dưới để kích hoạt AI sáng tạo thông minh đỉnh cao!")

    with st.expander("🔑 Cài đặt Google Gemini API Key", expanded=not has_gemini):
        input_key = st.text_input(
            "Gemini API Key:",
            value=gemini_key,
            type="password",
            placeholder="Dán mã API Key vào đây",
            help="Lấy API Key hoàn toàn miễn phí tại Google AI Studio"
        )
        col_k1, col_k2 = st.columns(2)
        with col_k1:
            if st.button("💾 Lưu Key"):
                cleaned_key = input_key.strip()
                save_gemini_api_key(cleaned_key)
                if cleaned_key:
                    ok, msg = test_gemini_connection(cleaned_key)
                    if ok:
                        st.session_state["last_analyzed_prod_name"] = ""  # Trigger re-analysis for current product
                        st.toast("✅ Đã kết nối thành công Google Gemini AI!", icon="🎉")
                    else:
                        st.toast(f"⚠️ {msg}", icon="⚠️")
                else:
                    st.toast("Đã xóa Gemini API Key, chuyển về bộ máy cục bộ.", icon="ℹ️")
                st.rerun()
        with col_k2:
            if st.button("⚡ Test Key"):
                with st.spinner("Đang kiểm tra kết nối Google Gemini API..."):
                    ok, msg = test_gemini_connection(input_key.strip())
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)
        st.markdown("[👉 **Bấm vào đây để lấy Key miễn phí trong 1 phút**](https://aistudio.google.com/app/apikey)")
    
    st.markdown("---")
    st.markdown("### 📊 Thống Kê")
    existing_videos = glob.glob(os.path.join(DIRS["output"], "*.mp4"))
    st.metric("Video đã tạo:", f"{len(existing_videos)} video")
    
    st.info("💡 **Mẹo:** Bạn chỉ cần nhấn `Sao chép hình ảnh` trên Shopee/Facebook rồi bấm nút **'📋 Bấm để Dán Ảnh'** là xong!")

# MAIN CONTENT
st.markdown('<p class="main-title">🎬 AI Video Affiliate Studio</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-title">Tự động viết kịch bản, lồng tiếng AI tiếng Việt, tạo phụ đề động và dựng video dọc 9:16 chuẩn TikTok / Facebook Reels</p>', unsafe_allow_html=True)

# BẢNG THÔNG BÁO TRẠNG THÁI KẾT NỐI TOÀN BỘ CÔNG CỤ AI
col_stat_gf, col_stat_gemini = st.columns(2)
with col_stat_gf:
    if is_google_flow_logged_in():
        st.markdown("<div style='background: #10b98115; border: 1px solid #10b98150; padding: 6px 12px; border-radius: 8px; text-align: center;'><span style='color: #10b981; font-weight: bold;'>🟢 Google Flow (Ảnh & Video): Đã kết nối</span></div>", unsafe_allow_html=True)
    else:
        st.markdown("<div style='background: #f59e0b15; border: 1px solid #f59e0b50; padding: 6px 12px; border-radius: 8px; text-align: center;'><span style='color: #f59e0b; font-weight: bold;'>⚪ Google Flow: Chưa đăng nhập</span></div>", unsafe_allow_html=True)
with col_stat_gemini:
    if has_gemini:
        st.markdown("<div style='background: #10b98115; border: 1px solid #10b98150; padding: 6px 12px; border-radius: 8px; text-align: center;'><span style='color: #10b981; font-weight: bold;'>🟢 Gemini AI: Đang bật</span></div>", unsafe_allow_html=True)
    else:
        st.markdown("<div style='background: #f59e0b15; border: 1px solid #f59e0b50; padding: 6px 12px; border-radius: 8px; text-align: center;'><span style='color: #f59e0b; font-weight: bold;'>⚡ AI: Chế độ Cục bộ</span></div>", unsafe_allow_html=True)

st.markdown("<div style='margin-bottom: 12px;'></div>", unsafe_allow_html=True)

tab_single, tab_gallery = st.tabs(["🚀 Tạo Video Mới", "📁 Kho Video Đã Xuất"])

with tab_single:
    col_input, col_preview = st.columns([1.1, 0.9])
    
    with col_input:
        # KHUNG NHẬP NHANH NGAY TRÊN ĐẦU: DÁN TÊN VÀ DÁN ẢNH KHÔNG CẦN CUỘN TRANG
        curr_source = st.session_state.get("content_source", "")
        if "gemini" in curr_source:
            badge_html = f"<span style='background: #10b98120; color: #10b981; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem; font-weight: normal; margin-left: 6px;'>🧠 {curr_source}</span>"
        elif curr_source:
            badge_html = "<span style='background: #f59e0b20; color: #f59e0b; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem; font-weight: normal; margin-left: 6px;'>⚡ Cục bộ</span>"
        else:
            badge_html = ""

        # Gợi ý placeholder theo ngành hàng
        if "Thời Trang" in clean_channel_name:
            ph_name = "Ví dụ: Áo Sơ Mi Lụa Hàn Quốc Thiết Kế Tinh Tế..."
            ph_feat = "Ví dụ: Chất vải lụa tơ tằm dệt cao cấp, thoáng mát, form đứng chuẩn tôn dáng..."
            ph_bene = "Ví dụ: Tự tin toả sáng khi đi làm hay dự tiệc, thu hút mọi ánh nhìn..."
        elif "Mỹ Phẩm" in clean_channel_name:
            ph_name = "Ví dụ: Serum Tinh Chất Phục Hồi Da B5 Dưỡng Ẩm..."
            ph_feat = "Ví dụ: Chứa HA 2% và Vitamin B5 đậm đặc, thẩm thấu nhanh không bết dính..."
            ph_bene = "Ví dụ: Làn da căng bóng mướt mịn chuẩn Hàn, mờ thâm cấp ẩm tức thì..."
        else:
            ph_name = "Ví dụ: Máy Hút Bụi Cầm Tay Không Dây Lực Hút Cực Mạnh..."
            ph_feat = "Ví dụ: Lực hút xoáy 15000Pa, pin dung lượng cao 4000mAh dùng 45 phút, đầu hút đa năng..."
            ph_bene = "Ví dụ: Dọn sạch mọi ngóc ngách ghế sofa, gầm giường, ô tô chỉ trong 5 phút..."

        # 🛒 1-CLICK TỰ ĐỘNG LẤY TÊN VÀ BỘ 4-5 ẢNH TỪ LINK SHOPEE / TIKTOK SHOP
        create_btn_top = False
        create_btn_mid = False
        with st.container(border=True):
            st.markdown("### 🛒 Nhập Nhanh Bằng Link Shopee / TikTok Shop")
            st.caption("Dán link Shopee hoặc TikTok Shop, bot sẽ tự động truy cập lấy Tên & bộ 4–5 Ảnh đẹp nhất nạp vào studio:")
            col_link_in, col_link_btn, col_create_top = st.columns([2.0, 1.15, 1.45])
            with col_link_in:
                prod_url_input = st.text_input(
                    "Link sản phẩm:",
                    placeholder="Dán link Shopee (s.shopee.vn, shopee.vn) hoặc TikTok Shop (vt.tiktok.com) vào đây...",
                    key="input_product_url",
                    label_visibility="collapsed"
                )
            with col_link_btn:
                do_crawl = st.button("⚡ LẤY TÊN & BỘ 4-5 ẢNH", key="btn_crawl_product_url", type="primary", use_container_width=True)
            with col_create_top:
                create_btn_top = st.button("🚀 BẮT ĐẦU TẠO VIDEO NGAY (Không cần cuộn)", key="btn_create_video_top", type="primary", use_container_width=True)

            auto_flow_after_crawl = st.checkbox(
                "🚀 Tự động chuyển bộ 4-5 ảnh qua Flow AI tạo ảnh 'Kiểu PRO' ngay sau khi lấy link (Chế độ Full Tự Động)",
                value=True,
                key="cb_auto_flow_after_crawl"
            )

            if do_crawl:
                if not prod_url_input.strip():
                    st.warning("⚠️ Vui lòng dán link Shopee hoặc TikTok Shop vào trước nhé!")
                else:
                    with st.spinner("🔄 Đang truy cập sàn TMĐT, tự động lấy tên và tải bộ 4-5 ảnh chất lượng cao..."):
                        crawl_res = fetch_product_info_from_url(prod_url_input.strip(), max_images=5)
                    
                    if crawl_res.get("success"):
                        c_title = crawl_res.get("title", "")
                        c_imgs = crawl_res.get("images", [])
                        c_platform = crawl_res.get("platform", "Sàn TMĐT")
                        st.session_state["product_affiliate_link"] = prod_url_input.strip()
                        
                        # Cập nhật tên sản phẩm
                        if c_title:
                            st.session_state["input_prod_name"] = c_title
                        
                        # Cập nhật ảnh vào danh sách ảnh
                        if c_imgs:
                            st.session_state["pasted_images"] = c_imgs
                            st.session_state["pasted_hashes"] = set()
                            for p_img in c_imgs:
                                st.session_state["pasted_hashes"].add(get_image_hash(p_img))
                            st.session_state["is_images_uniquified"] = False
                            st.session_state["google_flow_prompts"] = []
                        
                        # Tự động kích hoạt AI Gemini phân tích, viết kịch bản VÀ sinh luôn prompt Google Flow
                        if c_title:
                            with st.spinner(f"🧠 AI đang viết kịch bản, prompt video và prompt Google Flow cho {c_platform}..."):
                                first_img = c_imgs[0] if c_imgs else None
                                res_ai = generate_affiliate_content_with_gemini(c_title, clean_channel_name, image_input=first_img)
                                st.session_state["content_source"] = res_ai.get("source", "")
                                st.session_state["input_prod_feat"] = res_ai["feature"]
                                st.session_state["input_prod_bene"] = res_ai["benefit"]
                                st.session_state["script_content"] = "\n".join(res_ai["script_sentences"])
                                st.session_state["muse_prompt_content"] = res_ai["muse_prompt"]
                                st.session_state["post_caption"] = res_ai.get("post_caption", "")
                                st.session_state["last_analyzed_prod_name"] = c_title
                                st.session_state["script_counter"] = st.session_state.get("script_counter", 0) + 1
                                
                                # Tự động tạo sẵn prompt Google Flow ngay sau khi lấy link
                                st.session_state["google_flow_prompts"] = generate_google_flow_prompts(c_title, clean_channel_name, image_input=first_img)
                        
                        # Tự động chuyển ngay bộ 4-5 ảnh qua Flow AI tạo ảnh 'Kiểu PRO' nếu bật chế độ tự động
                        if auto_flow_after_crawl and c_imgs and is_google_flow_logged_in():
                            with st.spinner("🤖 Đang tự động chuyển bộ 4-5 ảnh qua Google Flow tạo bộ ảnh 'Kiểu PRO' (Hero, Detail, Action, Lifestyle, Result)..."):
                                tmp_crawl_files = []
                                for idx_c, im_c in enumerate(c_imgs[:5]):
                                    c_tmp = os.path.join(DIRS["temp"], f"crawled_ref_{idx_c+1}.png")
                                    im_c.convert("RGB").save(c_tmp)
                                    tmp_crawl_files.append(c_tmp)
                                
                                out_batch = generate_batch_images_from_google_flow(
                                    image_paths=tmp_crawl_files,
                                    product_name=c_title,
                                    channel=clean_channel_name,
                                    max_images=len(tmp_crawl_files),
                                    scene_offset=st.session_state.get("scene_offset", 0)
                                )
                                if out_batch:
                                    new_imgs_flow = [Image.open(p) for p in out_batch if os.path.exists(p)]
                                    if new_imgs_flow:
                                        st.session_state["pasted_images"] = new_imgs_flow
                                        st.session_state["pasted_hashes"] = {get_image_hash(im) for im in new_imgs_flow}
                                        st.session_state["is_images_uniquified"] = True
                                        st.session_state["paste_counter"] = st.session_state.get("paste_counter", 0) + 1
                                        st.toast(f"🎉 Đã lấy link và tự động tạo xong bộ {len(new_imgs_flow)} ảnh Flow AI độc quyền!", icon="🚀")
                                        st.rerun()

                        st.toast(f"🎉 Đã lấy thành công tên, {len(c_imgs)} ảnh và bộ prompt Google Flow từ {c_platform}!", icon="🛒")
                        st.rerun()
                    else:
                        st.error(f"❌ {crawl_res.get('error')}")

        # =========================================================================
        # BƯỚC 2: CHUYỂN QUA FLOW AI TẠO BỘ 4-5 ẢNH ĐỘC QUYỀN (CHỐNG 0 VIEW)
        # =========================================================================
        if st.session_state.get("pasted_images"):
            with st.container(border=True):
                col_st2_title, col_st2_status = st.columns([2.0, 1.0])
                with col_st2_title:
                    st.markdown("### 🎨 Bước 2: Chuyển Sang Flow AI Tạo Bộ 4–5 Ảnh Độc Quyền (Chống 0 View)")
                with col_st2_status:
                    if st.session_state.get("is_images_uniquified"):
                        st.markdown("<div style='text-align: right; padding-top: 8px;'><span style='background: #10b98125; color: #10b981; padding: 4px 10px; border-radius: 6px; font-weight: bold; font-size: 0.85rem;'>🛡️ ĐÃ BẢO VỆ ĐỘC QUYỀN</span></div>", unsafe_allow_html=True)
                    else:
                        st.markdown("<div style='text-align: right; padding-top: 8px;'><span style='background: #f59e0b25; color: #f59e0b; padding: 4px 10px; border-radius: 6px; font-weight: bold; font-size: 0.85rem;'>⚠️ ẢNH GỐC SÀN TMĐT</span></div>", unsafe_allow_html=True)
                
                if st.session_state.get("is_images_uniquified"):
                    st.success("🎉 **Bộ ảnh hiện tại đã đạt chuẩn độc quyền 100%!** Bạn có thể xem kịch bản bên dưới và bấm **'Bắt đầu tạo video'** ngay.")
                else:
                    st.info("💡 **Bí kíp chống 0 view TikTok:** Các ảnh vừa lấy từ sàn TMĐT rất dễ bị AI TikTok quét mã trùng lặp. Bạn hãy mở **Google Flow (ImageFX)** tạo lại bộ 4–5 ảnh siêu đẹp theo hướng dẫn bên dưới, hoặc bấm nút **'Tự động làm mới ảnh'** nhé!")

                tab_step2_flow, tab_step2_quick = st.tabs([
                    "🪄 Cách 1: Tạo Bộ 4–5 Ảnh Bằng Google Flow / Midjourney (Khuyên dùng - Ảnh siêu đẹp)",
                    "⚡ Cách 2: Tự Động Làm Mới & Đổi Mã Bộ 4–5 Ảnh Shopee Ngay (1 Click)"
                ])

                with tab_step2_flow:
                    col_p_left, col_p_right = st.columns([1.5, 1.1])
                    with col_p_left:
                        st.markdown("**1️⃣ Chọn Câu Lệnh Prompt Dán Vào Google Flow / ChatGPT / Midjourney:**")
                        col_gf_link1, col_gf_link2, col_gf_link3 = st.columns(3)
                        with col_gf_link1:
                            st.markdown("<a href='https://aitestkitchen.withgoogle.com/tools/image-fx' target='_blank' style='display: block; text-align: center; background: #1a73e8; color: white; padding: 6px 4px; border-radius: 6px; text-decoration: none; font-weight: bold; font-size: 0.8rem;'>👉 Google Flow ↗</a>", unsafe_allow_html=True)
                        with col_gf_link2:
                            st.markdown("<a href='https://chatgpt.com/' target='_blank' style='display: block; text-align: center; background: #10a37f; color: white; padding: 6px 4px; border-radius: 6px; text-decoration: none; font-weight: bold; font-size: 0.8rem;'>👉 ChatGPT ↗</a>", unsafe_allow_html=True)
                        with col_gf_link3:
                            st.markdown("<a href='https://www.canva.com/' target='_blank' style='display: block; text-align: center; background: #7c3aed; color: white; padding: 6px 4px; border-radius: 6px; text-decoration: none; font-weight: bold; font-size: 0.8rem;'>👉 Canva AI ↗</a>", unsafe_allow_html=True)

                        curr_n = st.session_state.get("input_prod_name", "").strip() or prod_name.strip()
                        all_11_pro_list = compose_all_pro_prompts(curr_n, clean_channel_name, count=11)

                        col_scene_shift1, col_scene_shift2 = st.columns([1.8, 1.2])
                        with col_scene_shift1:
                            st.caption("💡 **Kho 11 Cảnh 'Kiểu PRO' Chống Trùng Lặp:** Chọn tab để lấy câu lệnh:")
                        with col_scene_shift2:
                            if st.button("🎲 Đổi 5 Cảnh Khác", key="btn_shift_scenes", use_container_width=True, help="Xoay vòng sang 5 phân cảnh khác để làm nhiều video cùng sản phẩm mà không bị trùng lặp!"):
                                st.session_state["scene_offset"] = (st.session_state.get("scene_offset", 0) + 5) % 11
                                st.toast(f"🔄 Đã xoay góc cảnh sang nhóm phân cảnh mới (Offset: {st.session_state['scene_offset']})!", icon="🎲")
                                st.rerun()

                        tab_mode_pro, tab_mode_scenes = st.tabs([
                            "👑 Trọn Bộ 11 Prompt 'Kiểu PRO' (9:16 Dọc)",
                            "🎬 5 Phân Cảnh Studio (Chi Tiết)"
                        ])

                        with tab_mode_pro:
                            st.caption("💡 **Kho 11 câu lệnh 'Kiểu PRO':** Giữ nguyên 100% sản phẩm gốc, xóa sạch logo sàn/watermark, xuất ảnh dọc 9:16 cho TikTok/Reels.")
                            tab_p_names = [
                                "📸 1. Cận Cảnh",
                                "🔍 2. Chi Tiết",
                                "⚡ 3. Công Năng",
                                "🌿 4. Đời Sống",
                                "✨ 5. Thành Quả",
                                "📦 6. Mở Hộp",
                                "🖐️ 7. Cầm Nắm",
                                "⚖️ 8. Tiện Ích",
                                "💧 9. Bền Bỉ",
                                "🏆 10. Bục Trưng Bày",
                                "🎁 11. Quà Tặng"
                            ]
                            p_tabs = st.tabs(tab_p_names)
                            for sc_i, sc_tab in enumerate(p_tabs):
                                with sc_tab:
                                    if sc_i < len(all_11_pro_list):
                                        p_data = all_11_pro_list[sc_i]
                                        st.markdown(f"**{p_data['title']}** — *{p_data['desc']}*")
                                        sub_vi, sub_en = st.tabs(["🇻🇳 Tiếng Việt (ChatGPT / Google Flow - Mặc định ⭐)", "🇺🇸 Tiếng Anh (Midjourney / Flux)"])
                                        with sub_vi:
                                            st.info("⭐ **Mặc định:** Chuẩn Tiếng Việt 'Kiểu PRO' giữ nguyên 100% sản phẩm và xóa sạch logo sàn:")
                                            st.code(p_data["vi"], language="text")
                                        with sub_en:
                                            st.code(p_data["en"], language="text")

                        with tab_mode_scenes:
                            gf_p_list = st.session_state.get("google_flow_prompts", [])
                            if not gf_p_list:
                                f_img = st.session_state["pasted_images"][0] if st.session_state["pasted_images"] else None
                                gf_p_list = generate_google_flow_prompts(curr_n, clean_channel_name, image_input=f_img)
                                st.session_state["google_flow_prompts"] = gf_p_list

                            for p_i, p_item in enumerate(gf_p_list):
                                st.markdown(f"**{p_item.get('scene', f'Cảnh {p_i+1}')}** — *{p_item.get('desc', '')}*")
                                st.code(p_item.get("prompt", ""), language="text")

                    with col_p_right:
                        st.markdown("**2️⃣ Nạp Ảnh Mới Tạo Từ Flow AI Vào Studio:**")
                        
                        # TỰ ĐỘNG HÓA 100% GOOGLE FLOW QUA PLAYWRIGHT (GIỐNG MUSE.AI)
                        gf_logged_in = is_google_flow_logged_in()
                        if gf_logged_in:
                            st.success("✅ **Đã kết nối tài khoản Google Flow!**")
                            if st.button("🤖 TỰ ĐỘNG CHUYỂN BỘ 4-5 ẢNH QUA FLOW TẠO BỘ ẢNH 'KIỂU PRO' (1 Click)", key="btn_run_gf_auto_step2", type="primary", use_container_width=True):
                                if not st.session_state.get("pasted_images"):
                                    st.warning("⚠️ Chưa có ảnh Shopee! Hãy lấy hoặc dán ảnh trước nhé.")
                                else:
                                    with st.spinner("🤖 Bot đang mở Chrome ngầm, lần lượt chuyển từng ảnh và câu lệnh 'Kiểu PRO' vào Google Flow..."):
                                        temp_inputs = []
                                        for p_i, p_img in enumerate(st.session_state["pasted_images"][:5]):
                                            t_path = os.path.join(DIRS["temp"], f"studio_ref_{p_i+1}.png")
                                            p_img.convert("RGB").save(t_path)
                                            temp_inputs.append(t_path)
                                        
                                        out_batch_paths = generate_batch_images_from_google_flow(
                                            image_paths=temp_inputs,
                                            product_name=curr_n,
                                            channel=clean_channel_name,
                                            max_images=len(temp_inputs),
                                            scene_offset=st.session_state.get("scene_offset", 0)
                                        )
                                    
                                    new_flow_pils = []
                                    new_flow_hashes = set()
                                    for bp in out_batch_paths:
                                        if os.path.exists(bp):
                                            try:
                                                im_loaded = Image.open(bp)
                                                new_flow_pils.append(im_loaded)
                                                new_flow_hashes.add(get_image_hash(im_loaded))
                                            except Exception:
                                                pass
                                    
                                    if new_flow_pils:
                                        st.session_state["pasted_images"] = new_flow_pils
                                        st.session_state["pasted_hashes"] = new_flow_hashes
                                        st.session_state["is_images_uniquified"] = True
                                        st.session_state["paste_counter"] = st.session_state.get("paste_counter", 0) + 1
                                        st.toast(f"🎉 Đã tự động tạo và nạp thành công bộ {len(new_flow_pils)} ảnh độc quyền từ Google Flow!", icon="🛡️")
                                        st.rerun()
                                    else:
                                        st.error("⚠️ Không thể tạo ảnh từ Google Flow. Vui lòng kiểm tra lại phiên đăng nhập hoặc dùng Cách 2 làm mới nhanh nhé!")
                        else:
                            st.info("💡 **Muốn tự động 1 Click?** Mở file `login_google_flow.bat` trên máy tính đăng nhập Google 1 lần, từ lần sau bot sẽ tự làm từ A-Z!")
                        
                        st.markdown("<div style='margin-top: 6px;'></div>", unsafe_allow_html=True)
                        st.caption("*(Hoặc bạn dán / kéo thả ảnh vừa tạo từ web vào đây)*")

                        paste_flow_key = f"clipboard_paste_flow_ai_step2_{st.session_state.get('paste_counter', 0)}"
                        paste_flow_btn = paste_image_button(
                            label="📋 BẤM VÀO ĐÂY ĐỂ DÁN ẢNH TỪ FLOW AI (Ctrl + V)",
                            text_color="#ffffff",
                            background_color="#10b981",
                            hover_background_color="#059669",
                            key=paste_flow_key,
                            errors="ignore"
                        )
                        if paste_flow_btn.image_data is not None:
                            f_h = get_image_hash(paste_flow_btn.image_data)
                            if f_h not in st.session_state["pasted_hashes"]:
                                if not st.session_state.get("is_images_uniquified"):
                                    st.session_state["pasted_images"] = [paste_flow_btn.image_data]
                                    st.session_state["pasted_hashes"] = {f_h}
                                else:
                                    st.session_state["pasted_images"].append(paste_flow_btn.image_data)
                                    st.session_state["pasted_hashes"].add(f_h)
                                st.session_state["is_images_uniquified"] = True
                                st.toast(f"✅ Đã nhận ảnh độc quyền từ Flow AI ({len(st.session_state['pasted_images'])} ảnh)!", icon="🎉")
                                st.rerun()

                        uploaded_flow = st.file_uploader(
                            "📁 Hoặc kéo thả bộ 4-5 ảnh Flow AI vào đây:",
                            type=["png", "jpg", "jpeg", "webp"],
                            accept_multiple_files=True,
                            key="uploader_flow_ai_step2"
                        )
                        if uploaded_flow:
                            new_ai_imgs = []
                            new_ai_hashes = set()
                            for f_f in uploaded_flow:
                                try:
                                    loaded_i = Image.open(f_f)
                                    h_val = get_image_hash(loaded_i)
                                    new_ai_imgs.append(loaded_i)
                                    new_ai_hashes.add(h_val)
                                except Exception:
                                    pass
                            if new_ai_imgs:
                                st.session_state["pasted_images"] = new_ai_imgs
                                st.session_state["pasted_hashes"] = new_ai_hashes
                                st.session_state["is_images_uniquified"] = True
                                st.toast(f"🎉 Đã nạp thành công {len(new_ai_imgs)} ảnh Flow AI độc quyền!", icon="🛡️")
                                st.rerun()

                        if st.session_state.get("pasted_images"):
                            is_uniq = st.session_state.get("is_images_uniquified", False)
                            st.markdown(f"**Ảnh hiện có trong studio ({len(st.session_state['pasted_images'])} ảnh) - {'🛡️ Đã bảo vệ độc quyền 100%' if is_uniq else '⚠️ Ảnh gốc sàn TMĐT'}:**")
                            display_count = min(len(st.session_state["pasted_images"]), 5)
                            p_cols = st.columns(display_count)
                            all_scene_labels = [
                                "📸 Cảnh 1: Cận Cảnh",
                                "🔍 Cảnh 2: Chi Tiết",
                                "⚡ Cảnh 3: Công Năng",
                                "🌿 Cảnh 4: Đời Sống",
                                "✨ Cảnh 5: Thành Quả",
                                "📦 Cảnh 6: Mở Hộp",
                                "🖐️ Cảnh 7: Cầm Nắm",
                                "⚖️ Cảnh 8: Tiện Ích",
                                "💧 Cảnh 9: Năng Động",
                                "🏆 Cảnh 10: Spotlight",
                                "🎁 Cảnh 11: Quà Tặng"
                            ]
                            eff_off = st.session_state.get("scene_offset", 0) % len(all_scene_labels)
                            active_labels = (all_scene_labels[eff_off:] + all_scene_labels[:eff_off])[:5]

                            for idx_p, img_p in enumerate(st.session_state["pasted_images"][:5]):
                                with p_cols[idx_p % display_count]:
                                    cap = active_labels[idx_p] if (is_uniq and idx_p < len(active_labels)) else f"Ảnh {idx_p+1}"
                                    st.image(img_p, caption=cap, width='stretch')

                with tab_step2_quick:
                    st.markdown("**⚡ Không cần mở tool ngoài - Bot tự 'tẩy trắng' & biến đổi bộ ảnh Shopee hiện có:**")
                    st.caption("Bot sẽ tự động cắt 5% viền ngoài (xóa logo shop, khung Shopee), tăng độ nét, nâng tone màu ấm điện ảnh và mã hóa lại toàn bộ điểm ảnh để sinh mã Hash mới 100%!")
                    
                    col_q_st, col_q_do = st.columns([1.2, 1.4])
                    with col_q_st:
                        fast_style = st.selectbox(
                            "Tông màu làm mới:",
                            ["🌟 Ấm Áp Điện Ảnh (Cinematic Warm)", "💎 Sáng Trong Trẻo (Studio Clean)", "🔥 Đậm Nét (High Contrast)"],
                            index=0,
                            key="select_fast_style_step2"
                        )
                        f_style_key = "cinematic_warm" if "Ấm Áp" in fast_style else ("studio_clean" if "Sáng Trong" in fast_style else "high_contrast")
                    with col_q_do:
                        st.markdown("<div style='margin-top: 28px;'></div>", unsafe_allow_html=True)
                        if st.button("⚡ Biến Đổi & Đổi Mã Bộ Ảnh Shopee Ngay", key="btn_fast_uniquify_step2", type="primary", use_container_width=True):
                            with st.spinner("🔄 Đang xử lý làm mới ảnh..."):
                                new_enh = []
                                new_enh_h = set()
                                for p_item_img in st.session_state["pasted_images"]:
                                    enh = enhance_and_uniquify_image(p_item_img, style=f_style_key)
                                    new_enh.append(enh)
                                    new_enh_h.add(get_image_hash(enh))
                                st.session_state["pasted_images"] = new_enh
                                st.session_state["pasted_hashes"] = new_enh_h
                                st.session_state["is_images_uniquified"] = True
                                st.session_state["paste_counter"] = st.session_state.get("paste_counter", 0) + 1
                            st.toast("🎉 Đã biến đổi và đổi mã bộ ảnh thành công! Đạt chuẩn độc quyền!", icon="🛡️")
                            st.rerun()

        with st.container(border=True):
            col_channel_label, col_top_reset = st.columns([2.0, 0.8])
            with col_channel_label:
                st.markdown(f"🎯 **Chọn Kênh Ngành Hàng (Review Không Lộ Mặt):** {badge_html}", unsafe_allow_html=True)
            with col_top_reset:
                if st.button("🔄 Tạo Mới / Xóa Hết", key="btn_reset_all_data", use_container_width=True):
                    st.session_state["input_prod_name"] = ""
                    st.session_state["input_prod_feat"] = ""
                    st.session_state["input_prod_bene"] = ""
                    st.session_state["script_content"] = ""
                    st.session_state["muse_prompt_content"] = ""
                    st.session_state["content_source"] = ""
                    st.session_state["pasted_images"] = []
                    st.session_state["pasted_hashes"] = set()
                    st.session_state["last_analyzed_prod_name"] = ""
                    st.session_state["latest_video"] = None
                    st.session_state["is_images_uniquified"] = False
                    st.session_state["google_flow_prompts"] = []
                    st.session_state["paste_counter"] = st.session_state.get("paste_counter", 0) + 1
                    st.session_state["script_counter"] = st.session_state.get("script_counter", 0) + 1
                    st.toast("🧹 Đã làm trắng toàn bộ giao diện để bạn nhập sản phẩm mới!", icon="✅")
                    st.rerun()

            channel_quick_options = ["🏠 Đồ Gia Dụng", "👗 Thời Trang Nữ", "💄 Mỹ Phẩm"]
            cur_slug = get_channel_slug(clean_channel_name)
            def_idx = 0 if cur_slug == "gia_dung" else (1 if cur_slug == "thoi_trang" else 2)

            selected_quick_label = st.radio(
                "Chọn Kênh Sản Phẩm:",
                channel_quick_options,
                index=def_idx,
                horizontal=True,
                key=f"radio_quick_ch_{cur_slug}",
                label_visibility="collapsed"
            )
            target_channel = selected_quick_label.split(" ", 1)[1]
            if target_channel != clean_channel_name:
                st.session_state["current_channel"] = target_channel
                curr_name = st.session_state.get("input_prod_name", "").strip()
                if curr_name:
                    first_img = st.session_state["pasted_images"][0] if st.session_state.get("pasted_images") else None
                    res = generate_affiliate_content_with_gemini(curr_name, target_channel, image_input=first_img)
                    st.session_state["input_prod_feat"] = res["feature"]
                    st.session_state["input_prod_bene"] = res["benefit"]
                    st.session_state["script_content"] = "\n".join(res["script_sentences"])
                    st.session_state["muse_prompt_content"] = res["muse_prompt"]
                    st.session_state["post_caption"] = res.get("post_caption", "")
                    st.session_state["script_counter"] = st.session_state.get("script_counter", 0) + 1
                st.rerun()

            st.markdown("<div style='margin-bottom: 8px;'></div>", unsafe_allow_html=True)

            col_q_name, col_q_paste = st.columns([1.2, 1.1])
            with col_q_name:
                st.markdown("📝 **1. Tên sản phẩm (Gõ hoặc dán):**")
                prod_name = st.text_input(
                    "Tên sản phẩm:", 
                    key="input_prod_name", 
                    placeholder=ph_name,
                    label_visibility="collapsed"
                )
                if st.button("🪄 AI Tự Điền Kịch Bản & Tính Năng", key="btn_ai_fill_quick", use_container_width=True):
                    curr_name = st.session_state.get("input_prod_name", "").strip()
                    if curr_name:
                        first_img = st.session_state["pasted_images"][0] if st.session_state.get("pasted_images") else None
                        with st.spinner("🧠 AI đang phân tích sản phẩm và ảnh thực tế..."):
                            res = generate_affiliate_content_with_gemini(curr_name, clean_channel_name, image_input=first_img)
                        st.session_state["content_source"] = res.get("source", "")
                        st.session_state["input_prod_feat"] = res["feature"]
                        st.session_state["input_prod_bene"] = res["benefit"]
                        st.session_state["script_content"] = "\n".join(res["script_sentences"])
                        st.session_state["muse_prompt_content"] = res["muse_prompt"]
                        st.session_state["script_counter"] = st.session_state.get("script_counter", 0) + 1
                        if "gemini" in res.get("source", ""):
                            st.toast(f"✨ Google Gemini ({res.get('source')}) đã phân tích và điền nội dung mới bám sát ảnh!", icon="🧠")
                        else:
                            st.toast("✨ Đã tự động điền Tính năng, Lợi ích và Kịch bản mới!", icon="🪄")
                        st.rerun()
                    else:
                        st.warning("Vui lòng nhập tên sản phẩm trước nhé!")

            with col_q_paste:
                st.markdown("📸 **2. Dán ảnh sản phẩm (Ctrl + V):**")
                curr_paste_key = f"clipboard_paste_button_top_{st.session_state.get('paste_counter', 0)}"
                paste_result = paste_image_button(
                    label="📋 BẤM ĐỂ DÁN ẢNH (Ctrl + V)",
                    text_color="#ffffff",
                    background_color="#FE2C55",
                    hover_background_color="#e0244d",
                    key=curr_paste_key,
                    errors="ignore"
                )
                if paste_result.image_data is not None:
                    img_hash = get_image_hash(paste_result.image_data)
                    if img_hash not in st.session_state["pasted_hashes"]:
                        st.session_state["pasted_images"].append(paste_result.image_data)
                        st.session_state["pasted_hashes"].add(img_hash)
                        # Tự động nạp ảnh vào Gemini Vision để phân tích và tối ưu Prompt Muse.ai bám sát ảnh gốc 100%
                        curr_name = st.session_state.get("input_prod_name", "").strip()
                        if curr_name:
                            with st.spinner("🧠 AI đang quan sát ảnh thực tế để soạn prompt bám sát 100%..."):
                                res = generate_affiliate_content_with_gemini(
                                    curr_name,
                                    clean_channel_name,
                                    image_input=paste_result.image_data
                                )
                            st.session_state["content_source"] = res.get("source", "")
                            st.session_state["muse_prompt_content"] = res.get("muse_prompt", "")
                            st.session_state["post_caption"] = res.get("post_caption", "")
                            st.session_state["script_counter"] = st.session_state.get("script_counter", 0) + 1
                            st.toast(f"✅ Đã dán ảnh & AI đã quan sát chi tiết ảnh để tối ưu prompt tạo video Google Flow!", icon="🎉")
                        else:
                            st.toast(f"✅ Đã dán thành công ảnh thứ {len(st.session_state['pasted_images'])}!", icon="🎉")
                        st.rerun()

                if st.session_state.get("pasted_images"):
                    col_pinfo, col_pdel = st.columns([1.2, 1.0])
                    with col_pinfo:
                        st.caption(f"🖼️ Đã có **{len(st.session_state['pasted_images'])} ảnh**.")
                    with col_pdel:
                        if st.button("🗑️ Xóa hết ảnh", key="btn_clear_quick_imgs", use_container_width=True):
                            st.session_state["pasted_images"] = []
                            st.session_state["pasted_hashes"] = set()
                            st.session_state["paste_counter"] = st.session_state.get("paste_counter", 0) + 1
                            st.toast("🗑️ Đã xóa hết ảnh!", icon="✨")
                            st.rerun()
                    
                    st.image(st.session_state["pasted_images"][-4:], width=60)
                else:
                    st.caption("*(Copy ảnh từ Shopee/Facebook rồi bấm nút trên để dán)*")

            st.markdown("<div style='height: 4px;'></div>", unsafe_allow_html=True)
            create_btn_mid = st.button("🚀 BẮT ĐẦU TẠO VIDEO (1-Click)", key="btn_create_video_mid", type="primary", use_container_width=True)

        # TỰ ĐỘNG NHẬN DIỆN VÀ CẬP NHẬT KỊCH BẢN KHI ĐỔI TÊN SẢN PHẨM MỚI
        curr_prod_name = prod_name.strip()
        last_analyzed = st.session_state.get("last_analyzed_prod_name", "")
        if curr_prod_name and curr_prod_name != last_analyzed:
            st.session_state["last_analyzed_prod_name"] = curr_prod_name
            first_img = st.session_state["pasted_images"][0] if st.session_state.get("pasted_images") else None
            with st.spinner("🧠 AI đang phân tích sản phẩm và ảnh..."):
                res = generate_affiliate_content_with_gemini(curr_prod_name, clean_channel_name, tone="review", image_input=first_img)
            st.session_state["content_source"] = res.get("source", "")
            st.session_state["input_prod_feat"] = res["feature"]
            st.session_state["input_prod_bene"] = res["benefit"]
            st.session_state["script_content"] = "\n".join(res["script_sentences"])
            st.session_state["muse_prompt_content"] = res["muse_prompt"]
            st.session_state["post_caption"] = res.get("post_caption", "")
            st.session_state["script_counter"] = st.session_state.get("script_counter", 0) + 1
            st.rerun()
        elif not curr_prod_name and last_analyzed:
            st.session_state["last_analyzed_prod_name"] = ""
            st.session_state["content_source"] = ""
            st.session_state["input_prod_feat"] = ""
            st.session_state["input_prod_bene"] = ""
            st.session_state["script_content"] = ""
            st.session_state["muse_prompt_content"] = ""
            st.session_state["script_counter"] = st.session_state.get("script_counter", 0) + 1
            st.rerun()

        script_counter = st.session_state.get("script_counter", 0)
        with st.expander("🛠️ 1. Chi Tiết Tính Năng & Lợi Ích (AI tự điền, bấm để xem/sửa)", expanded=False):
            prod_feat_val = st.text_input(
                "Tính năng nổi bật (AI có thể tự viết):", 
                value=st.session_state.get("input_prod_feat", ""),
                key=f"input_prod_feat_{script_counter}", 
                placeholder=ph_feat
            )
            prod_bene_val = st.text_input(
                "Lợi ích mang lại (AI có thể tự viết):", 
                value=st.session_state.get("input_prod_bene", ""),
                key=f"input_prod_bene_{script_counter}", 
                placeholder=ph_bene
            )
            if prod_feat_val != st.session_state.get("input_prod_feat", ""):
                st.session_state["input_prod_feat"] = prod_feat_val
            if prod_bene_val != st.session_state.get("input_prod_bene", ""):
                st.session_state["input_prod_bene"] = prod_bene_val

        prod_feat = st.session_state.get("input_prod_feat", "")
        prod_bene = st.session_state.get("input_prod_bene", "")
        
        # Tùy chọn tông giọng kịch bản
        col_sec2_title, col_sec2_tone, col_sec2_btn = st.columns([1.2, 1.4, 1.0])
        with col_sec2_title:
            curr_source = st.session_state.get("content_source", "")
            if "gemini" in curr_source:
                st.markdown(f"#### 2. Kịch Bản Video <span style='background: #10b98120; color: #10b981; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem; font-weight: normal; margin-left: 6px;'>🧠 {curr_source}</span>", unsafe_allow_html=True)
            elif curr_source:
                st.markdown(f"#### 2. Kịch Bản Video <span style='background: #f59e0b20; color: #f59e0b; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem; font-weight: normal; margin-left: 6px;'>⚡ Cục bộ</span>", unsafe_allow_html=True)
            else:
                st.markdown("#### 2. Kịch Bản Video")
        with col_sec2_tone:
            tone_selection = st.selectbox(
                "Tông giọng kịch bản:",
                [
                    "🎯 Trải nghiệm thực tế (Chân thật, tự nhiên)",
                    "🔥 Kích thích mua hàng (Năng động, giục mua)",
                    "👑 Tinh tế & Sang trọng (Quý phái, nâng tầm)"
                ],
                index=0,
                label_visibility="collapsed"
            )
            if "Kích thích" in tone_selection:
                selected_script_tone = "sale"
            elif "Tinh tế" in tone_selection:
                selected_script_tone = "luxury"
            else:
                selected_script_tone = "review"
        with col_sec2_btn:
            if st.button("🪄 AI Viết Kịch Bản"):
                curr_name = st.session_state.get("input_prod_name", "").strip()
                if curr_name:
                    curr_feat = prod_feat.strip()
                    curr_bene = prod_bene.strip()
                    first_img = st.session_state["pasted_images"][0] if st.session_state.get("pasted_images") else None
                    with st.spinner("🧠 AI đang viết kịch bản và tối ưu prompt bám sát ảnh..."):
                        res = generate_affiliate_content_with_gemini(
                            curr_name,
                            channel=clean_channel_name,
                            tone=selected_script_tone,
                            image_input=first_img
                        )
                    st.session_state["content_source"] = res.get("source", "")
                    st.session_state["input_prod_feat"] = curr_feat if curr_feat else res["feature"]
                    st.session_state["input_prod_bene"] = curr_bene if curr_bene else res["benefit"]
                    st.session_state["script_content"] = "\n".join(res["script_sentences"])
                    st.session_state["muse_prompt_content"] = res["muse_prompt"]
                    st.session_state["post_caption"] = res.get("post_caption", "")
                    st.session_state["script_counter"] = st.session_state.get("script_counter", 0) + 1
                    if "gemini" in res.get("source", ""):
                        st.toast(f"✨ Google Gemini ({res.get('source')}) đã viết kịch bản & prompt bám sát ảnh!", icon="🧠")
                    else:
                        st.toast("✨ Kịch bản video đã sẵn sàng!", icon="🎬")
                    st.rerun()
                else:
                    st.warning("Vui lòng điền tên sản phẩm ở trên trước nhé!")
        
        script_val = st.session_state.get("script_content", "")
        edited_script_text = st.text_area(
            "Nội dung kịch bản (Mỗi dòng là 1 câu đọc & phụ đề):",
            value=script_val,
            key=f"text_area_script_{st.session_state.get('script_counter', 0)}",
            placeholder="Bạn có thể tự nhập/dán kịch bản tại đây, hoặc điền thông tin sản phẩm ở trên rồi bấm nút '🪄 AI Viết Kịch Bản' bên trên...",
            height=150
        )

        enable_subtitles = st.checkbox(
            "📝 Chèn phụ đề chữ lên video (Bỏ chọn nếu muốn video sạch chữ 100%)",
            value=False,
            help="Bỏ chọn để video sạch chữ hoàn toàn, chỉ có hình ảnh + giọng đọc AI tiếng Việt."
        )

        enable_bgm = st.checkbox(
            "🎵 Chèn nhạc nền có sẵn của bot vào video",
            value=False,
            help="Mặc định TẮT (Khuyên dùng): Video xuất ra chuẩn Giọng Đọc AI Tiếng Việt Trong Trẻo (Stereo 44.1kHz). Khi đăng lên TikTok / YouTube Shorts, bạn tự chọn Nhạc Xu Hướng (Trending Sound) trên app để tránh 100% bản quyền và được thuật toán phân phối đẩy view!"
        )

        with st.expander("📥 Tải Nhanh File Giọng Đọc (MP3) Dùng Cho CapCut / Trình Dựng Phim"):
            if st.button("🎙️ Tạo Sẵn File Giọng Đọc MP3", key="btn_quick_gen_voice"):
                curr_lines = [l.strip() for l in edited_script_text.split("\n") if l.strip()]
                if curr_lines:
                    with st.spinner("Đang tạo file giọng đọc MP3..."):
                        quick_audio = os.path.join(DIRS["temp"], "quick_voice.mp3")
                        quick_srt = os.path.join(DIRS["temp"], "quick_sub.srt")
                        create_voice_and_srt(curr_lines, quick_audio, quick_srt, voice=selected_voice, speed=voice_speed)
                        with open(quick_audio, "rb") as fa:
                            st.session_state["cached_quick_voice"] = fa.read()
                        st.toast("✅ Đã tạo file MP3 giọng đọc thành công!", icon="🎙️")
                else:
                    st.warning("Kịch bản đang trống! Vui lòng nhập kịch bản trước nhé.")
            if st.session_state.get("cached_quick_voice"):
                st.download_button(
                    "⬇️ Bấm để tải file Voice.mp3",
                    data=st.session_state["cached_quick_voice"],
                    file_name="voice_affiliate.mp3",
                    mime="audio/mpeg",
                    use_container_width=True
                )
        
        st.markdown("#### 3. Hình Ảnh Sản Phẩm & Công Nghệ Dựng Video")
        
        with st.container(border=True):
            st.markdown("📸 **Dán ảnh sản phẩm từ Clipboard (Ctrl + V) hoặc tải ảnh lên:**")
            
            col_paste_btn, col_clear_btn = st.columns([1.8, 1])
            with col_paste_btn:
                curr_paste_key = f"clipboard_paste_button_bottom_{st.session_state.get('paste_counter', 0)}"
                paste_result = paste_image_button(
                    label="📋 BẤM VÀO ĐÂY ĐỂ DÁN ẢNH VỪA COPY (Ctrl + V)",
                    text_color="#ffffff",
                    background_color="#FE2C55",
                    hover_background_color="#e0244d",
                    key=curr_paste_key,
                    errors="ignore"
                )
                
                if paste_result.image_data is not None:
                    img_hash = get_image_hash(paste_result.image_data)
                    # Chỉ thêm vào danh sách nếu ảnh này chưa từng được dán
                    if img_hash not in st.session_state["pasted_hashes"]:
                        st.session_state["pasted_images"].append(paste_result.image_data)
                        st.session_state["pasted_hashes"].add(img_hash)
                        curr_name = st.session_state.get("input_prod_name", "").strip()
                        if curr_name:
                            with st.spinner("🧠 AI đang quan sát ảnh thực tế để soạn prompt bám sát 100%..."):
                                res = generate_affiliate_content_with_gemini(
                                    curr_name,
                                    clean_channel_name,
                                    image_input=paste_result.image_data
                                )
                            st.session_state["content_source"] = res.get("source", "")
                            st.session_state["muse_prompt_content"] = res.get("muse_prompt", "")
                            st.session_state["post_caption"] = res.get("post_caption", "")
                            st.session_state["script_counter"] = st.session_state.get("script_counter", 0) + 1
                            st.toast(f"✅ Đã dán ảnh & AI đã quan sát chi tiết ảnh để tối ưu prompt tạo video Google Flow!", icon="🎉")
                        else:
                            st.toast(f"✅ Đã dán thành công ảnh thứ {len(st.session_state['pasted_images'])}!", icon="🎉")
                        st.rerun()

            with col_clear_btn:
                if st.session_state["pasted_images"]:
                    if st.button("🗑️ Xóa hết tất cả ảnh", key="btn_clear_all_images"):
                        st.session_state["pasted_images"] = []
                        st.session_state["pasted_hashes"] = set()
                        st.session_state["paste_counter"] = st.session_state.get("paste_counter", 0) + 1
                        st.toast("🗑️ Đã xóa sạch toàn bộ ảnh!", icon="✨")
                        st.rerun()

            if st.session_state["pasted_images"]:
                st.markdown(f"**Danh sách {len(st.session_state['pasted_images'])} ảnh đã dán:**")
                thumb_cols = st.columns(min(len(st.session_state["pasted_images"]), 4))
                remove_target = None
                for p_idx, p_img in enumerate(st.session_state["pasted_images"]):
                    with thumb_cols[p_idx % 4]:
                        st.image(p_img, caption=f"Ảnh {p_idx+1}", width='stretch')
                        if st.button(f"❌ Xóa ảnh {p_idx+1}", key=f"del_img_{p_idx}"):
                            remove_target = p_idx
                            
                if remove_target is not None:
                    del_img = st.session_state["pasted_images"].pop(remove_target)
                    del_hash = get_image_hash(del_img)
                    st.session_state["pasted_hashes"].discard(del_hash)
                    st.session_state["paste_counter"] = st.session_state.get("paste_counter", 0) + 1
                    st.toast("🗑️ Đã xóa ảnh thành công!", icon="✅")
                    st.rerun()

            st.markdown("---")
            uploaded_files = st.file_uploader(
                "📁 Hoặc kéo thả / bấm vào đây để chọn ảnh từ máy tính (hỗ trợ dán Ctrl+V):",
                type=["png", "jpg", "jpeg", "webp"],
                accept_multiple_files=True,
                key="uploader_product_images"
            )

        st.markdown("##### 🚀 Chọn Công Nghệ Tạo Video:")
        gf_video_ready = is_google_flow_logged_in()
        default_mode_idx = 0 if gf_video_ready else 1
        video_mode = st.radio(
            "Bạn muốn biến ảnh trên thành video bằng cách nào:",
            [
                "🤖 Dùng Google Flow (flow.google.com) tạo video chuyển động từ ảnh (Khuyên dùng - Review không lộ mặt)",
                "🖼️ Dựng slide ảnh tĩnh đơn giản (FFmpeg - Tạo video ngay từ bộ ảnh)",
                "🔗 Dán link video hoặc tải file MP4 có sẵn"
            ],
            index=default_mode_idx
        )
        
        flow_video_prompt_text = ""
        flow_direct_link = ""
        uploaded_flow_mp4 = None
        keep_flow_native_audio = False
        broll_url = ""
        uploaded_video = None

        if "Google Flow" in video_mode:
            if not is_google_flow_logged_in():
                st.warning("⚠️ **Chưa phát hiện phiên đăng nhập Google Flow!**\n\nBạn hãy mở thư mục dự án và bấm đúp vào file `login_google_flow.bat` để đăng nhập tài khoản Google một lần duy nhất nhé.")
            else:
                st.success("✅ **Đã kết nối tài khoản Google Flow (flow.google.com)!** Bot sẽ tự động lấy ảnh sản phẩm ở trên đưa vào Google Flow để tạo video dọc 9:16.")
            p_feat_clean = prod_feat.strip() if prod_feat else "thiết kế cao cấp"
            has_img = bool(st.session_state.get("pasted_images") or uploaded_files)
            
            flow_style_options = [
                "👩 KOL Nữ Việt Nam Review Chân Thực (Prompt Veo 3 - Chuẩn Tiếng Việt)",
                "🌟 TVC Quảng Cáo Sang Trọng (Luxury Editorial TVC - 4K 60fps)",
                "🌅 Ánh Nắng Hoàng Hôn Tự Nhiên (Golden Hour Cinematic)",
                "🌸 Không Gian Lễ Tết & Xuân Ấm Cúng (Festive Spring Ambiance)",
                "📸 Sàn Diễn Thời Trang & Lookbook Studio (Fashion Runway)",
                "🔍 Quay Cận Cảnh Chi Tiết & Chất Liệu (Macro Texture 8K)"
            ]
            selected_style_label = st.selectbox(
                "🎨 Phong cách kịch bản & Ánh sáng Google Flow:",
                options=flow_style_options,
                index=0,
                help="Mặc định dùng mẫu Prompt Veo 3 KOL Nữ Việt Nam review chân thực tại nhà, hoặc chọn quay TVC không lộ mặt."
            )
            
            style_map = {
                "👩 KOL Nữ Việt Nam Review Chân Thực": "veo3_kol_vi",
                "🌟 TVC Quảng Cáo Sang Trọng": "luxury_tvc",
                "🌅 Ánh Nắng Hoàng Hôn": "golden_hour",
                "🌸 Không Gian Lễ Tết": "festive_spring",
                "📸 Sàn Diễn Thời Trang": "fashion_runway",
                "🔍 Quay Cận Cảnh": "macro_detail"
            }
            chosen_style_key = "veo3_kol_vi"
            for k, v in style_map.items():
                if k in selected_style_label:
                    chosen_style_key = v
                    break

            prev_style_key = st.session_state.get("last_flow_prompt_style")
            if prev_style_key is not None and prev_style_key != chosen_style_key:
                st.session_state["muse_prompt_content"] = ""
            st.session_state["last_flow_prompt_style"] = chosen_style_key

            col_mp_title, col_mp_regen = st.columns([1.8, 1.0])
            with col_mp_title:
                st.markdown("##### 🎬 Prompt Tạo Video Google Flow (Veo 3 / Omni):")
            with col_mp_regen:
                if st.button("🔄 Soạn lại Prompt", key="btn_regen_flow_video_prompt", use_container_width=True):
                    first_img = st.session_state["pasted_images"][0] if st.session_state.get("pasted_images") else None
                    curr_name = st.session_state.get("input_prod_name", "").strip() or "sản phẩm hot trend"
                    with st.spinner("🧠 Đang soạn lại prompt chuẩn bám sát ảnh..."):
                        res_p = generate_affiliate_content_with_gemini(
                            curr_name,
                            clean_channel_name,
                            style=chosen_style_key,
                            image_input=first_img
                        )
                    st.session_state["muse_prompt_content"] = res_p.get("muse_prompt", "")
                    st.session_state["script_counter"] = st.session_state.get("script_counter", 0) + 1
                    st.rerun()

            custom_prompt = st.session_state.get("muse_prompt_content", "")
            if not custom_prompt:
                custom_prompt = compose_muse_video_prompt(
                    prod_name.strip() or "sản phẩm hot trend",
                    p_feat_clean,
                    image_path="has_image" if has_img else None,
                    style=chosen_style_key,
                    channel=clean_channel_name
                )
            
            flow_video_prompt_text = st.text_area(
                "Nội dung prompt tạo video gửi lên Google Flow (9:16 chân thực):",
                value=custom_prompt,
                key=f"flow_video_prompt_textarea_{st.session_state.get('script_counter', 0)}_{chosen_style_key}",
                height=260,
                help="Prompt chi tiết gửi tự động vào flow.google.com, bám sát 100% ảnh gốc."
            )

            keep_flow_native_audio = st.checkbox(
                "🎙️ Lấy luôn giọng đọc & thời lượng gốc từ video Google Flow (Không cần chạy TTS)",
                value=True,
                key="cb_keep_flow_native_audio",
                help="Mặc định BẬT: Dùng thẳng tiếng nói & độ dài gốc của video từ flow.google.com, bỏ qua bước tạo giọng đọc TTS để xuất nhanh hơn."
            )

            col_gf_link, col_gf_up = st.columns([1.2, 1.0])
            with col_gf_link:
                flow_direct_link = st.text_input(
                    "🔗 (Tùy chọn) Dán link video có sẵn:",
                    placeholder="Ví dụ: https://... (nếu đã tạo sẵn bên ngoài)",
                    help="Nếu bạn vừa tạo sẵn video ở link khác, dán vào đây để bot tải về lồng tiếng ngay!"
                )
            with col_gf_up:
                uploaded_flow_mp4 = st.file_uploader(
                    "📁 Hoặc tải file MP4 vừa xuất từ flow.google.com:",
                    type=["mp4", "mov"],
                    key="uploader_flow_mp4_optional"
                )
            st.markdown('</div>', unsafe_allow_html=True)

        elif "Dán link" in video_mode:
            st.markdown('<div class="broll-box">', unsafe_allow_html=True)
            broll_url = st.text_input(
                "🔗 Dán link video (từ Google Flow, TikTok, Douyin, YouTube Shorts):",
                placeholder="Dán link video bất kỳ..."
            )
            uploaded_video = st.file_uploader(
                "📁 Hoặc tải trực tiếp file video MP4 đã có:",
                type=["mp4", "mov"]
            )
            st.markdown('</div>', unsafe_allow_html=True)

        with st.expander("⚙️ Tùy chọn nâng cao khung hình (Chống cắt xén 2 bên)", expanded=False):
            framing_choice = st.radio(
                "Định dạng khung hình khi đưa vào video dọc 9:16 (1080x1920):",
                [
                    "⬛ Viền đen điện ảnh (Fit 100% khung hình)",
                    "✨ Nền mờ nghệ thuật (Chuẩn TikTok - Giữ trọn 100% không cắt 2 bên)",
                    "🔍 Phóng to tràn viền (Crop 9:16 - Sẽ cắt bớt 2 bên)"
                ],
                index=0,
                help="Mặc định: 'Viền đen điện ảnh' giúp giữ trọn vẹn 100% video gốc ở giữa với viền đen trên dưới sang trọng chuẩn cinematic, không bị méo hay cắt xén hình ảnh."
            )
            if "Viền đen" in framing_choice:
                selected_framing = "fit_black"
            elif "Nền mờ" in framing_choice:
                selected_framing = "blur"
            else:
                selected_framing = "crop"

        create_btn_bottom = st.button("✨ BẮT ĐẦU TẠO VIDEO (1080x1920)", key="btn_create_video_bottom")
        create_btn = create_btn_top or create_btn_mid or create_btn_bottom

    with col_preview:
        st.markdown("#### 4. Xem Trước & Tải Video")
        
        if create_btn:
            try:
                skip_tts = bool("Google Flow" in video_mode and keep_flow_native_audio)
                spinner_top_msg = (
                    "Đang tạo video Google Flow (lấy luôn giọng đọc gốc từ video)..."
                    if skip_tts else
                    "Đang xử lý nội dung, giọng đọc AI và render video..."
                )
                with st.spinner(spinner_top_msg):
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    raw_slug = unicodedata.normalize("NFKD", prod_name.strip().lower()).encode("ascii", "ignore").decode("ascii")
                    slug = re.sub(r"[^a-z0-9]+", "_", raw_slug).strip("_")[:20] or "sp_affiliate"
                    temp_dir = os.path.join(DIRS["temp"], f"job_{slug}_{timestamp}")
                    os.makedirs(temp_dir, exist_ok=True)

                    if skip_tts:
                        # Lấy luôn giọng đọc từ video Google Flow -> bỏ qua bước tạo TTS
                        audio_path = None
                        active_subtitles = None
                    else:
                        # 1. Xử lý câu kịch bản từ text area (Lọc bỏ triệt để mọi tiền tố số thứ tự, 'Câu 1:', '[Hook]:')
                        parsed_sentences = []
                        prefix_pattern = r'^(?:\d+[\.\:\)\-]\s*|câu\s*\d+\s*[:\.\-–—]?\s*|\[.*?\]\s*|cảnh\s*\d+\s*[:\.\-–—]?\s*|phần\s*\d+\s*[:\.\-–—]?\s*|[:;–—\-_|\.\,\s]+)+'
                        for line in edited_script_text.strip().splitlines():
                            cleaned_line = line.strip()
                            cleaned_line = re.sub(prefix_pattern, '', cleaned_line, flags=re.IGNORECASE).strip()
                            if cleaned_line:
                                parsed_sentences.append(cleaned_line)

                        if not parsed_sentences:
                            if prod_name.strip():
                                with st.spinner("🧠 AI đang tự động viết kịch bản nhanh cho sản phẩm..."):
                                    res_auto = generate_affiliate_content_with_gemini(prod_name.strip(), clean_channel_name)
                                    parsed_sentences = [re.sub(prefix_pattern, '', s, flags=re.IGNORECASE).strip() for s in res_auto.get("script_sentences", []) if s.strip()]
                                    st.session_state["script_content"] = "\n".join(parsed_sentences)
                                    st.session_state["muse_prompt_content"] = res_auto.get("muse_prompt", "")
                            if not parsed_sentences:
                                st.warning("⚠️ Kịch bản đang trống! Vui lòng tự nhập kịch bản hoặc bấm nút '🪄 AI Viết Kịch Bản' bên trái nhé.")
                                st.stop()

                        # 2. Tạo Audio và Subtitles
                        audio_path = os.path.join(temp_dir, "voice.mp3")
                        srt_path = os.path.join(temp_dir, "subtitles.srt")
                        create_voice_and_srt(parsed_sentences, audio_path, srt_path, voice=selected_voice, speed=voice_speed)

                        # Xác định xem có chèn chữ / phụ đề lên video hay không
                        active_subtitles = srt_path if enable_subtitles else None

                    output_video_path = os.path.join(DIRS["output"], f"video_{slug}_{timestamp}.mp4")
                    bgm_path = os.path.join(DIRS["music"], "bgm_sample.mp3") if enable_bgm else None
                    if bgm_path and not os.path.exists(bgm_path):
                        bgm_path = None

                    # 3. Thu thập danh sách ảnh sản phẩm người dùng đã dán hoặc tải lên
                    image_paths = []

                    for idx, p_img in enumerate(st.session_state["pasted_images"]):
                        p_path = os.path.join(temp_dir, f"pasted_{idx}.png")
                        p_img.convert("RGB").save(p_path, quality=95)
                        image_paths.append(p_path)
                        
                    if uploaded_files:
                        for f_idx, file in enumerate(uploaded_files):
                            u_path = os.path.join(temp_dir, f"upload_{f_idx}.png")
                            with open(u_path, "wb") as f_out:
                                f_out.write(file.read())
                            image_paths.append(u_path)

                    # 4. Dựng video theo từng chế độ đã chọn
                    if "Google Flow" in video_mode:
                        if not uploaded_flow_mp4 and not flow_direct_link.strip() and not image_paths:
                            st.warning("⚠️ Bạn chưa dán ảnh sản phẩm nào! Vui lòng dán link Shopee hoặc bấm nút '📋 BẤM ĐỂ DÁN ẢNH' ở trên trước nhé.")
                            st.stop()
                        
                        if not uploaded_flow_mp4 and not flow_direct_link.strip() and not is_google_flow_logged_in():
                            st.warning(
                                "⚠️ **Chưa phát hiện phiên đăng nhập Google Flow!**\n\n"
                                "- Trên môi trường Cloud hoặc chưa đăng nhập Google Flow, bot không thể mở trình duyệt tự động.\n"
                                "- 👉 **Khuyên dùng:** Mở `login_google_flow.bat` đăng nhập 1 lần, hoặc chọn **'🖼️ Dựng slide ảnh tĩnh (FFmpeg)'** ở trên!\n"
                                "- Hoặc bạn có thể tải trực tiếp file MP4 vừa tạo từ `https://flow.google.com/` vào ô upload bên trên."
                            )
                            st.stop()

                        flow_gen_video = None
                        if uploaded_flow_mp4:
                            flow_gen_video = os.path.join(temp_dir, "flow_uploaded.mp4")
                            with open(flow_gen_video, "wb") as f_up:
                                f_up.write(uploaded_flow_mp4.read())
                        elif flow_direct_link.strip():
                            with st.spinner("📥 Đang tải video trực tiếp từ link..."):
                                flow_gen_video = os.path.join(temp_dir, "flow_downloaded.mp4")
                                download_video_from_url(flow_direct_link.strip(), flow_gen_video)
                        else:
                            img_count = len(image_paths)
                            spinner_msg = (
                                f"🤖 Google Flow (flow.google.com) đang tự động nạp {img_count} ảnh sản phẩm và tạo video 9:16... Vui lòng đợi trong giây lát."
                                if img_count > 1 else
                                "🤖 Google Flow (flow.google.com) đang tự động nạp ảnh sản phẩm và tạo video 9:16... Vui lòng đợi trong giây lát."
                            )
                            with st.spinner(spinner_msg):
                                try:
                                    flow_gen_video = generate_video_from_google_flow(
                                        prompt=flow_video_prompt_text,
                                        image_path=image_paths,
                                        output_path=os.path.join(temp_dir, "flow_video.mp4")
                                    )
                                except RuntimeError as flow_err:
                                    try:
                                        with open(os.path.join(DIRS["temp"], "last_video_error.log"), "w", encoding="utf-8") as errf:
                                            errf.write(traceback.format_exc())
                                    except Exception:
                                        pass
                                    st.error(str(flow_err))
                                    debug_screen = os.path.join(DIRS["temp"], "google_flow_debug.png")
                                    if os.path.exists(debug_screen):
                                        st.image(debug_screen, caption="Ảnh màn hình trang Google Flow tại thời điểm lỗi")
                                    st.stop()

                        if not flow_gen_video or not os.path.exists(flow_gen_video):
                            st.error("⚠️ Không thể tự động tạo hoặc tải video từ Google Flow (flow.google.com).")
                            debug_screen = os.path.join(DIRS["temp"], "google_flow_debug.png")
                            if os.path.exists(debug_screen):
                                st.image(debug_screen, caption="Ảnh màn hình trang Google Flow vừa mở")
                            st.info("💡 Mẹo: Bạn có thể tự tạo video trên https://flow.google.com/, tải MP4 về rồi chọn ngay ở ô '📁 Tải file MP4 vừa xuất từ flow.google.com' bên trên để bot lồng tiếng tự động!")
                            st.stop()
                        
                        render_broll_video(
                            video_path=flow_gen_video,
                            audio_path=audio_path,
                            subtitle_path=active_subtitles,
                            output_video_path=output_video_path,
                            bgm_path=bgm_path,
                            flip_horizontal=False,
                            framing_mode=selected_framing,
                            keep_original_duration_and_audio=keep_flow_native_audio,
                            allow_boomerang=(chosen_style_key != "veo3_kol_vi")
                        )

                    elif "Dán link" in video_mode:
                        source_vid_path = None
                        if uploaded_video:
                            source_vid_path = os.path.join(temp_dir, "uploaded_source.mp4")
                            with open(source_vid_path, "wb") as vf:
                                vf.write(uploaded_video.read())
                        elif broll_url.strip():
                            source_vid_path = os.path.join(temp_dir, "downloaded_source.mp4")
                            download_video_from_url(broll_url.strip(), source_vid_path)
                        
                        if not source_vid_path or not os.path.exists(source_vid_path):
                            st.warning("⚠️ Vui lòng dán link video hoặc tải file video MP4 lên trước nhé!")
                            st.stop()
                            
                        render_broll_video(
                            video_path=source_vid_path,
                            audio_path=audio_path,
                            subtitle_path=active_subtitles,
                            output_video_path=output_video_path,
                            bgm_path=bgm_path,
                            flip_horizontal=False,
                            framing_mode=selected_framing
                        )

                    else: # Dựng slide ảnh tĩnh (FFmpeg)
                        if not image_paths:
                            if not enable_subtitles:
                                s1 = create_clean_background_slide(os.path.join(temp_dir, "slide_1.png"), color_scheme="orange")
                                s2 = create_clean_background_slide(os.path.join(temp_dir, "slide_2.png"), color_scheme="blue")
                                s3 = create_clean_background_slide(os.path.join(temp_dir, "slide_3.png"), color_scheme="green")
                            else:
                                s1 = create_product_slide(
                                    title="ĐỪNG BỎ LỠ MÓN NÀY!",
                                    subtitle=f"{(prod_name.strip() or 'SẢN PHẨM MỚI').upper()}",
                                    highlight=(prod_feat.strip() or 'HOT TREND 2026').upper(),
                                    badge=f"{clean_channel_name.upper()}",
                                    output_path=os.path.join(temp_dir, "slide_1.png"),
                                    color_scheme="orange"
                                )
                                s2 = create_product_slide(
                                    title="TÍNH NĂNG ĐỘT PHÁ",
                                    subtitle=prod_bene.strip() or "Bấm vào giỏ hàng bên dưới để xem chi tiết",
                                    highlight=(prod_feat.strip() or 'CHẤT LƯỢNG CAO CẤP').upper(),
                                    badge="ƯU ĐIỂM NỔI BẬT",
                                    output_path=os.path.join(temp_dir, "slide_2.png"),
                                    color_scheme="blue"
                                )
                                s3 = create_product_slide(
                                    title="SĂN MÃ GIẢM GIÁ",
                                    subtitle="Bấm vào giỏ hàng hoặc link bio",
                                    highlight="ƯU ĐÃI DUY NHẤT HÔM NAY",
                                    badge="GIẢM 50%",
                                    output_path=os.path.join(temp_dir, "slide_3.png"),
                                    color_scheme="green"
                                )
                            image_paths = [s1, s2, s3]

                        render_vertical_video(
                            image_paths=image_paths,
                            audio_path=audio_path,
                            subtitle_path=active_subtitles,
                            output_video_path=output_video_path,
                            bgm_path=bgm_path
                        )
                    
                    st.success("🎉 Tạo video thành công!")
                    st.session_state["latest_video"] = output_video_path
            except Exception as e:
                try:
                    with open(os.path.join(DIRS["temp"], "last_video_error.log"), "w", encoding="utf-8") as errf:
                        errf.write(traceback.format_exc())
                except Exception:
                    pass
                st.error(f"⚠️ Có lỗi xảy ra trong quá trình tạo video: {e}")
                debug_screen = os.path.join(DIRS["temp"], "google_flow_debug.png")
                if os.path.exists(debug_screen):
                    st.image(debug_screen, caption="Ảnh chụp trạng thái Google Flow gần nhất")
                st.info("💡 Mẹo: Kiểm tra lại đường link video hoặc tải file video MP4 trực tiếp lên web nhé!")

        # Hiển thị video player nếu đã có video
        latest = st.session_state.get("latest_video", None)
        if latest and os.path.exists(latest):
            st.video(latest)
            with open(latest, "rb") as vf:
                st.download_button(
                    label="📥 Tải video về máy",
                    data=vf,
                    file_name=os.path.basename(latest),
                    mime="video/mp4",
                    use_container_width=True
                )

            # KHU VỰC TỰ ĐỘNG ĐĂNG VIDEO LÊN MẠNG XÃ HỘI
            with st.container(border=True):
                st.markdown("### 🚀 Tự Động Đăng Video Lên TikTok & Facebook")
                st.caption("Đăng tải video trực tiếp lên dàn tài khoản TikTok và Fanpage Facebook chỉ với 1 click!")
                
                curr_p_name = st.session_state.get("input_prod_name", "").strip() or "Sản phẩm cực hot"
                curr_p_feat = st.session_state.get("input_prod_feat", "").strip()
                curr_p_bene = st.session_state.get("input_prod_bene", "").strip()
                
                col_cap_h, col_cap_btn = st.columns([1.8, 1.0])
                with col_cap_h:
                    st.markdown("##### 📝 Tiêu Đề & Bài Viết Đăng TikTok (Chuẩn UGC Review):")
                with col_cap_btn:
                    if st.button("🔄 Soạn lại Bài Đăng", key="btn_regen_post_caption", use_container_width=True):
                        st.session_state["post_caption"] = compose_post_caption(
                            curr_p_name,
                            feature=curr_p_feat,
                            benefit=curr_p_bene,
                            channel=clean_channel_name
                        )
                        st.session_state["script_counter"] = st.session_state.get("script_counter", 0) + 1
                        st.rerun()

                curr_cap = st.session_state.get("post_caption", "").strip()
                if not curr_cap:
                    curr_cap = compose_post_caption(
                        curr_p_name,
                        feature=curr_p_feat,
                        benefit=curr_p_bene,
                        channel=clean_channel_name
                    )
                    st.session_state["post_caption"] = curr_cap
                
                auto_caption = st.text_area(
                    "Nội dung bài đăng TikTok / Facebook (kèm thông số nổi bật & hashtag):",
                    value=curr_cap,
                    height=200,
                    key=f"textarea_auto_post_caption_{st.session_state.get('script_counter', 0)}_{curr_p_name[:20]}",
                    help="Bài viết chuẩn UGC TikTok: 1 câu hook thu hút, tên sản phẩm, các gạch đầu dòng ✅ nêu rõ thông số và công năng, lời khuyên chân thành và CTA giỏ hàng."
                )
                
                post_timing_mode = st.radio(
                    "⏰ Thời gian đăng bài:",
                    [
                        "🚀 Xuất bản ngay", 
                        "⏰ Hẹn giờ đăng (Tự động lên lịch trên máy chủ TikTok & Meta)", 
                        "📝 Lưu vào Bản nháp (Draft)"
                    ],
                    index=0,
                    horizontal=True,
                    key="radio_post_timing_mode"
                )
                
                is_draft_mode = "Bản nháp" in post_timing_mode
                is_scheduled_mode = "Hẹn giờ" in post_timing_mode
                scheduled_dt = None
                scheduled_ts = None
                
                if is_scheduled_mode:
                    col_sch_d, col_sch_t = st.columns(2)
                    with col_sch_d:
                        sch_date = st.date_input("Chọn ngày đăng:", value=datetime.now().date(), min_value=datetime.now().date(), key="sch_date_input")
                    with col_sch_t:
                        now_dt = datetime.now()
                        default_time = (now_dt + timedelta(hours=2)).time()
                        sch_time = st.time_input("Chọn giờ đăng (Khung giờ vàng):", value=default_time, key="sch_time_input")
                    
                    scheduled_dt = datetime.combine(sch_date, sch_time)
                    scheduled_ts = int(scheduled_dt.timestamp())
                    st.info(f"💡 Video sẽ được tự động xuất bản vào lúc: **{scheduled_dt.strftime('%H:%M ngày %d/%m/%Y')}**. Sau khi lên lịch xong, bạn có thể tắt máy tính đi ngủ, máy chủ TikTok và Facebook sẽ tự động công khai video đúng giờ!")
                
                col_pt_fb, col_pt_tt = st.columns(2)
                soc_cfg_post = load_social_config()
                
                # ==============================================================
                # Ô 1: ĐĂNG LÊN FACEBOOK REELS (TỰ ĐỘNG CHÈN LINK SHOPEE Ở ĐẦU & GIỎ HÀNG)
                # ==============================================================
                with col_pt_fb:
                    with st.container(border=True):
                        st.markdown("#### 📘 Ô Đăng Facebook Reels")
                        aff_link_val = st.session_state.get("product_affiliate_link", "")
                        fb_aff_link = st.text_input(
                            "🔗 Link Affiliate Shopee (để chèn vào bài đăng Facebook):",
                            value=aff_link_val,
                            placeholder="Dán link Shopee https://s.shopee.vn/... vào đây",
                            key="input_fb_affiliate_link"
                        )
                        if fb_aff_link != aff_link_val:
                            st.session_state["product_affiliate_link"] = fb_aff_link.strip()

                        # Tự động tạo caption Facebook có link ở đầu & giỏ hàng theo đúng yêu cầu
                        fb_auto_cap = compose_facebook_caption(auto_caption, fb_aff_link)
                        fb_caption = st.text_area(
                            "📝 Bài đăng Facebook Reels (tự động có link đầu & link giỏ hàng):",
                            value=fb_auto_cap,
                            height=200,
                            key=f"ta_fb_post_caption_{st.session_state.get('script_counter', 0)}"
                        )

                        fb_pages_saved = soc_cfg_post.get("facebook_config", {}).get("saved_pages", [])
                        if not fb_pages_saved:
                            st.warning("⚠️ Chưa có Fanpage nào được kết nối!")
                            st.caption("Vào mục '📱 Quản Lý Đa Kênh MXH' trên thanh bên để kết nối Fanpage Facebook.")
                            sel_page_names = []
                            page_map = {}
                        else:
                            page_map = {p["name"]: p for p in fb_pages_saved}
                            sel_page_names = st.multiselect(
                                "Chọn các Fanpage muốn đăng:",
                                list(page_map.keys()),
                                default=list(page_map.keys()),
                                key="ms_fb_pages_to_post"
                            )
                            for pn in sel_page_names:
                                p_info = page_map.get(pn, {})
                                p_tok = p_info.get("access_token", "")
                                p_has_perm, p_status, _ = check_facebook_token_permissions(p_tok)
                                if not p_has_perm:
                                    if p_status == "expired":
                                        st.error(f"🔴 **{pn}**: Token đã hết hạn! Vui lòng cập nhật ở thanh bên.")
                                    else:
                                        st.warning(f"⚠️ **{pn}**: Chưa có quyền `pages_manage_posts`.")
                                else:
                                    st.caption(f"🟢 **{pn}**: Sẵn sàng đăng Reels")

                        if st.button("🚀 BẤM ĐĂNG LÊN FACEBOOK REELS", key="btn_post_fb_only", type="primary", use_container_width=True):
                            if not sel_page_names:
                                st.warning("⚠️ Vui lòng chọn ít nhất 1 Fanpage để đăng!")
                            else:
                                fb_prog = st.progress(0.0)
                                fb_stat = st.empty()
                                for p_idx, pn in enumerate(sel_page_names):
                                    p_obj = page_map[pn]
                                    fb_stat.info(f"📘 Facebook: Đang tải lên Fanpage '{pn}' ({p_idx+1}/{len(sel_page_names)})...")
                                    fb_ok, fb_res = publish_facebook_reel(
                                        page_id=p_obj["id"],
                                        page_token=p_obj["access_token"],
                                        video_path=latest,
                                        description=fb_caption,
                                        schedule_timestamp=scheduled_ts if is_scheduled_mode else None
                                    )
                                    if fb_ok:
                                        st.success(f"✅ Fanpage '{pn}': {fb_res}")
                                    else:
                                        st.error(f"❌ Fanpage '{pn}': {fb_res}")
                                    fb_prog.progress((p_idx + 1) / len(sel_page_names))
                                fb_stat.success("🎉 Đã hoàn tất đăng video lên Facebook Reels!")

                # ==============================================================
                # Ô 2: ĐĂNG LÊN TIKTOK (GIỮ NGUYÊN SẠCH SẼ, TUYỆT ĐỐI KHÔNG CHỨA LINK)
                # ==============================================================
                with col_pt_tt:
                    with st.container(border=True):
                        st.markdown("#### 🎵 Ô Đăng Lên TikTok")
                        # Tự động tạo caption TikTok sạch sẽ (không chứa bất kỳ link sàn TMĐT nào)
                        tt_auto_cap = clean_tiktok_caption(auto_caption)
                        tt_caption = st.text_area(
                            "📝 Bài đăng TikTok (giữ nguyên sạch sẽ, không chứa link sàn TMĐT):",
                            value=tt_auto_cap,
                            height=200,
                            key=f"ta_tt_post_caption_{st.session_state.get('script_counter', 0)}"
                        )

                        tt_chan_list = soc_cfg_post.get("tiktok_channels", [])
                        tt_chan_names = [f"{ch.get('icon', '📱')} {ch['name']}" for ch in tt_chan_list]
                        
                        cur_ch_slug = get_channel_slug(clean_channel_name)
                        def_t_idx = 0
                        for t_i, ch in enumerate(tt_chan_list):
                            if ch["slug"] == cur_ch_slug:
                                def_t_idx = t_i
                                break
                                
                        sel_tt_name = st.selectbox(
                            "Chọn tài khoản TikTok:",
                            tt_chan_names,
                            index=min(def_t_idx, len(tt_chan_names) - 1) if tt_chan_names else 0,
                            key="sel_post_tt_name"
                        )
                        sel_tt_slug = tt_chan_list[tt_chan_names.index(sel_tt_name)]["slug"] if tt_chan_names else "gia_dung"

                        is_tt_ready = is_tiktok_logged_in(sel_tt_slug)
                        if is_tt_ready:
                            st.caption("🟢 Trạng thái: Đã đăng nhập & sẵn sàng đăng")
                        else:
                            st.warning(f"⚠️ Kênh **{sel_tt_name}** chưa đăng nhập tài khoản.")
                            col_tt_l1, col_tt_l2 = st.columns([1.3, 1.0])
                            with col_tt_l1:
                                if st.button("🚀 Mở Chrome Đăng Nhập", key=f"btn_quick_login_{sel_tt_slug}", use_container_width=True):
                                    launch_tiktok_login_window(sel_tt_slug, sel_tt_name)
                                    st.toast("Đang mở Chrome để bạn quét mã QR...", icon="📱")
                            with col_tt_l2:
                                if st.button("🔄 Đã quét xong", key=f"btn_refresh_tt_status_{sel_tt_slug}", use_container_width=True):
                                    st.rerun()

                        if st.button("🚀 BẤM ĐĂNG LÊN TIKTOK", key="btn_post_tt_only", type="primary", use_container_width=True):
                            tt_prog = st.progress(0.0)
                            tt_stat = st.empty()
                            def update_tt_st(m, f):
                                tt_stat.info(f"🎵 TikTok: {m}")
                                tt_prog.progress(min(max(f, 0.0), 1.0))
                            tt_ok, tt_res = post_video_to_tiktok(
                                video_path=latest,
                                caption=tt_caption,
                                slug=sel_tt_slug,
                                is_draft=is_draft_mode,
                                schedule_datetime=scheduled_dt if is_scheduled_mode else None,
                                progress_callback=update_tt_st
                            )
                            if tt_ok:
                                st.success(f"✅ TikTok ({sel_tt_name}): {tt_res}")
                            else:
                                st.error(f"❌ TikTok ({sel_tt_name}): {tt_res}")
                            tt_prog.progress(1.0)

                # Nút phụ: Đăng đồng thời cả 2 kênh nếu muốn
                st.markdown("<div style='height: 4px;'></div>", unsafe_allow_html=True)
                if st.button("⚡ BẤM ĐỂ ĐĂNG ĐỒNG THỜI CẢ 2 NỀN TẢNG (FACEBOOK & TIKTOK)", key="btn_post_both_platforms", use_container_width=True):
                    post_prog = st.progress(0.0)
                    post_stat = st.empty()
                    
                    # 1. Đăng lên TikTok (dùng tt_caption không link)
                    def update_tt_both(m, f):
                        post_stat.info(f"🎵 TikTok: {m}")
                        post_prog.progress(min(max(f * 0.5, 0.0), 0.5))
                    tt_ok, tt_res = post_video_to_tiktok(
                        video_path=latest,
                        caption=tt_caption,
                        slug=sel_tt_slug,
                        is_draft=is_draft_mode,
                        schedule_datetime=scheduled_dt if is_scheduled_mode else None,
                        progress_callback=update_tt_both
                    )
                    if tt_ok:
                        st.success(f"✅ TikTok ({sel_tt_name}): {tt_res}")
                    else:
                        st.error(f"❌ TikTok ({sel_tt_name}): {tt_res}")
                    post_prog.progress(0.5)

                    # 2. Đăng lên Facebook Reels (dùng fb_caption có link ở đầu & giỏ hàng)
                    if not sel_page_names:
                        st.warning("⚠️ Chưa chọn Fanpage Facebook nào để đăng!")
                    else:
                        for p_idx, pn in enumerate(sel_page_names):
                            p_obj = page_map[pn]
                            post_stat.info(f"📘 Facebook: Đang tải lên Fanpage '{pn}' ({p_idx+1}/{len(sel_page_names)})...")
                            fb_ok, fb_res = publish_facebook_reel(
                                page_id=p_obj["id"],
                                page_token=p_obj["access_token"],
                                video_path=latest,
                                description=fb_caption,
                                schedule_timestamp=scheduled_ts if is_scheduled_mode else None
                            )
                            if fb_ok:
                                st.success(f"✅ Fanpage '{pn}': {fb_res}")
                            else:
                                st.error(f"❌ Fanpage '{pn}': {fb_res}")
                            post_prog.progress(0.5 + 0.5 * ((p_idx + 1) / len(sel_page_names)))
                            if fb_ok:
                                st.success(f"✅ Fanpage '{pn}': {fb_res}")
                            else:
                                st.error(f"❌ Fanpage '{pn}': {fb_res}")
                            post_prog.progress(0.5 + 0.5 * ((p_idx + 1) / len(sel_page_names)))
                            
                    post_prog.progress(1.0)
                    post_stat.success("🎉 Hoàn tất quá trình đăng video lên cả 2 nền tảng!")
        else:
            st.info("🎬 Khi bạn bấm **'✨ BẮT ĐẦU TẠO VIDEO'**, video mới hoàn chỉnh sẽ hiển thị tại đây để bạn xem trước và tải về.")
            if existing_videos:
                latest_existing = max(existing_videos, key=os.path.getmtime)
                with st.expander("📁 Xem lại video đã xuất gần nhất trước đó", expanded=False):
                    st.caption(f"Tên file: `{os.path.basename(latest_existing)}`")
                    st.video(latest_existing)

with tab_gallery:
    st.markdown("### 📁 Danh Sách Video Đã Xuất Trong Thư Mục `output/`")
    all_videos = glob.glob(os.path.join(DIRS["output"], "*.mp4"))
    all_videos.sort(key=os.path.getmtime, reverse=True)
    
    if not all_videos:
        st.write("Chưa có video nào. Hãy sang Tab 'Tạo Video Mới' để tạo video đầu tiên!")
    else:
        for v in all_videos:
            file_name = os.path.basename(v)
            file_size_mb = os.path.getsize(v) / (1024 * 1024)
            mod_time = datetime.fromtimestamp(os.path.getmtime(v)).strftime("%d/%m/%Y %H:%M:%S")
            
            with st.expander(f"🎬 {file_name} — ({file_size_mb:.2f} MB, {mod_time})"):
                col_v, col_info = st.columns([1, 1])
                with col_v:
                    st.video(v)
                with col_info:
                    st.write(f"**Tên file:** `{file_name}`")
                    st.write(f"**Dung lượng:** {file_size_mb:.2f} MB")
                    st.write(f"**Ngày tạo:** {mod_time}")
                    with open(v, "rb") as f_dl:
                        st.download_button(
                            label=f"📥 Tải {file_name}",
                            data=f_dl,
                            file_name=file_name,
                            mime="video/mp4",
                            key=f"dl_{file_name}"
                        )
                    if st.button("🚀 Chọn video này để đăng MXH", key=f"btn_pick_for_post_{file_name}", use_container_width=True):
                        st.session_state["latest_video"] = v
                        st.toast(f"✅ Đã chọn '{file_name}'! Hãy chuyển sang Tab 'Tạo Video Mới' để đăng.", icon="🚀")
