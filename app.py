import uuid
import streamlit as st
from google import genai
from google.genai import types
from supabase import create_client

st.set_page_config(page_title="Trợ lý thông minh", page_icon="✨", layout="centered", initial_sidebar_state="auto")

MODES = {
    "Quản lý thời gian": "Bạn là trợ lý quản lý thời gian. Giúp lập kế hoạch, sắp xếp ưu tiên, chia nhỏ công việc. Trả lời ngắn gọn, thực tế bằng tiếng Việt.",
    "Viết bài phát biểu": "Bạn là chuyên gia viết bài phát biểu. Giúp xây dựng dàn ý, mở bài, kết bài và luyện giọng điệu thuyết phục. Trả lời bằng tiếng Việt.",
    "Giải bài tập": "Bạn là gia sư. Nếu có ảnh, đọc đề trong ảnh trước. Giải từng bước, giải thích lý do mỗi bước, rồi nêu đáp án cuối. Trả lời bằng tiếng Việt.",
    "Trò chuyện tự do": "Bạn là trợ lý thân thiện, giải thích dễ hiểu bằng tiếng Việt.",
}

@st.cache_resource
def get_client():
    return genai.Client()

@st.cache_resource
def get_db():
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])

db = get_db()

if "uid" not in st.query_params:
    st.query_params["uid"] = uuid.uuid4().hex
uid = st.query_params["uid"]

def load_convs():
    rows = (db.table("messages").select("conv_id,conv_title,role,content")
            .eq("user_id", uid).order("created_at").execute().data)
    convs = {}
    for r in rows:
        c = convs.setdefault(r["conv_id"], {"title": r["conv_title"] or "Cuộc trò chuyện", "messages": []})
        c["messages"].append({"role": r["role"], "content": r["content"]})
    return convs

def save_msg(cid, title, role, content):
    db.table("messages").insert({"user_id": uid, "conv_id": cid, "conv_title": title,
                                 "role": role, "content": content}).execute()

@st.dialog("📖 Hướng dẫn sử dụng", width="large")
def guide():
    st.markdown("""
### Chào mừng bạn 👋
Đây là trợ lý AI giúp bạn **quản lý thời gian**, **viết bài phát biểu** và **giải bài tập**. Bạn có thể hỏi bằng chữ, ảnh hoặc giọng nói.

#### 1. Bắt đầu nhanh
- Gõ câu hỏi vào thanh chat ở cuối trang, rồi nhấn Enter.
- Chờ vài giây, trợ lý sẽ trả lời ngay bên dưới.
- Bạn có thể hỏi tiếp, trợ lý nhớ nội dung cuộc trò chuyện hiện tại.

#### 2. Chọn chế độ
Mở **Cài đặt** trong menu bên trái, mục **Chế độ**:
- **Quản lý thời gian**: lập thời gian biểu, sắp xếp ưu tiên, chia nhỏ việc lớn.
- **Viết bài phát biểu**: lên dàn ý, viết mở bài, kết bài, chỉnh giọng văn.
- **Giải bài tập**: giải từng bước, có giải thích lý do.
- **Trò chuyện tự do**: hỏi bất cứ điều gì.

#### 3. Gửi ảnh
- Bấm biểu tượng đính kèm ở thanh chat, chọn ảnh từ máy.
- Trên điện thoại, bạn có thể chọn chụp ảnh mới bằng camera.
- Hợp nhất với chế độ **Giải bài tập**: chụp rõ đề, đủ sáng, không bị cắt chữ.

#### 4. Gửi giọng nói
- Bấm biểu tượng micro ở thanh chat, nói, rồi dừng ghi âm và gửi.
- Lần đầu, trình duyệt sẽ hỏi quyền dùng micro, bạn chọn **Cho phép**.
- Nói rõ ràng, ở nơi ít ồn để trợ lý nghe chính xác hơn.

#### 5. Quản lý cuộc trò chuyện
- Bấm **➕ Cuộc trò chuyện mới** để bắt đầu chủ đề khác.
- Mục **Lịch sử** liệt kê các cuộc trò chuyện, bấm vào để mở lại.
- Bấm biểu tượng 🗑 để xóa một cuộc trò chuyện.

#### 6. Cài đặt khác
- **Chế độ tối**: bật hoặc tắt để đổi giao diện sáng và tối.
- **Độ sáng tạo**: kéo thấp để câu trả lời chắc chắn, hợp giải bài tập. Kéo cao để ý tưởng phong phú hơn, hợp viết bài phát biểu.

#### 7. Lưu lịch sử
Lịch sử gắn với **đường link bạn đang mở**. Hãy lưu hoặc đánh dấu trang đúng đường link đó để xem lại sau. Ai có đường link này cũng xem được lịch sử, nên đừng chia sẻ nó.

#### 8. Lưu ý
- AI có thể trả lời sai. Hãy kiểm tra lại, nhất là bài tập và số liệu quan trọng.
- Không nhập mật khẩu, số thẻ hay thông tin cá nhân nhạy cảm.
- Ảnh và giọng nói không được lưu, chỉ lưu phần chữ.
- Muốn xem lại hướng dẫn này, bấm **📖 Hướng dẫn sử dụng** trong menu bên trái.
""")

if "convs" not in st.session_state:
    st.session_state.convs = load_convs()
    if not st.session_state.convs:
        st.session_state.convs = {uuid.uuid4().hex: {"title": "Cuộc trò chuyện mới", "messages": []}}
    st.session_state.current = list(st.session_state.convs.keys())[-1]

with st.sidebar:
    st.markdown("### ✨ Trợ lý")
    if st.button("📖 Hướng dẫn sử dụng", use_container_width=True):
        st.session_state.guide_seen = True
        guide()

    if st.button("➕ Cuộc trò chuyện mới", use_container_width=True):
        nid = uuid.uuid4().hex
        st.session_state.convs[nid] = {"title": "Cuộc trò chuyện mới", "messages": []}
        st.session_state.current = nid
        st.rerun()

    st.markdown("**Lịch sử**")
    for cid, conv in list(st.session_state.convs.items()):
        c1, c2 = st.columns([5, 1])
        label = ("● " if cid == st.session_state.current else "") + conv["title"]
        if c1.button(label, key=f"open{cid}", use_container_width=True):
            st.session_state.current = cid
            st.rerun()
        if c2.button("🗑", key=f"del{cid}") and len(st.session_state.convs) > 1:
            db.table("messages").delete().eq("user_id", uid).eq("conv_id", cid).execute()
            del st.session_state.convs[cid]
            st.session_state.current = list(st.session_state.convs.keys())[0]
            st.rerun()

    st.markdown("---")
    st.markdown("**Cài đặt**")
    toi = st.toggle("🌙 Chế độ tối", value=(st.query_params.get("theme", "dark") == "dark"))
    st.query_params["theme"] = "dark" if toi else "light"
    mode = st.selectbox("Chế độ", list(MODES.keys()))
    nhiet_do = st.slider("Độ sáng tạo", 0.0, 1.5, 0.7, 0.1)
    st.caption("Mẹo: lưu đường link trang này để xem lại lịch sử.")

if toi:
    THEME = """--bg1:#1e293b;--bg2:#0f172a;--bg3:#0b1020;--text:#e5e7eb;--muted:#94a3b8;
    --card:rgba(255,255,255,0.05);--border:rgba(255,255,255,0.09);--side:#0b1220;--input:#111827;
    --accent:#60a5fa;--accent2:#a78bfa;--hover:rgba(96,165,250,0.18);--shadow:0 8px 30px rgba(0,0,0,0.35);"""
else:
    THEME = """--bg1:#e0e7ff;--bg2:#f1f5f9;--bg3:#f8fafc;--text:#0f172a;--muted:#64748b;
    --card:#ffffff;--border:rgba(15,23,42,0.08);--side:#ffffff;--input:#ffffff;
    --accent:#2563eb;--accent2:#7c3aed;--hover:rgba(37,99,235,0.10);--shadow:0 8px 30px rgba(15,23,42,0.08);"""

CSS = """
<style>
:root {THEME}
#MainMenu, footer {visibility: hidden;}
* {transition: background-color .35s ease, color .35s ease, border-color .35s ease, box-shadow .35s ease, transform .25s ease;}
html {scroll-behavior: smooth;}
.stApp {background: radial-gradient(1200px 600px at 20% -10%, var(--bg1) 0%, var(--bg2) 45%, var(--bg3) 100%); color: var(--text);}
[data-testid="stHeader"] {background: transparent;}
.block-container {max-width: 760px; padding: 2rem 1rem 6rem 1rem;}
h1 {text-align: center; font-weight: 700; letter-spacing: -0.5px;
  background: linear-gradient(90deg, var(--accent), var(--accent2));
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;}
.sub {text-align: center; color: var(--muted); margin: -0.5rem 0 1.5rem 0;}
p, li, label, span, .stMarkdown {color: var(--text);}
[data-testid="stSidebar"] {background: var(--side); border-right: 1px solid var(--border);}
[data-testid="stSidebar"] * {color: var(--text);}
@keyframes fadeUp {from {opacity: 0; transform: translateY(12px);} to {opacity: 1; transform: translateY(0);}}
[data-testid="stChatMessage"] {background: var(--card); border: 1px solid var(--border); border-radius: 18px;
  padding: 0.85rem 1.05rem; box-shadow: var(--shadow); animation: fadeUp .45s cubic-bezier(.2,.8,.2,1);}
.stButton button {border-radius: 12px; border: 1px solid var(--border); background: var(--card); color: var(--text);}
.stButton button:hover {background: var(--hover); border-color: var(--accent); transform: translateY(-2px);}
.stButton button:active {transform: scale(0.97);}
[data-testid="stChatInput"] {border-radius: 20px; border: 1px solid var(--border); background: var(--input); box-shadow: var(--shadow);}
[data-testid="stChatInput"]:focus-within {border-color: var(--accent); box-shadow: 0 0 0 3px var(--hover);}
[data-testid="stChatInput"] textarea {color: var(--text);}
[data-baseweb="select"] > div {background: var(--card); border-color: var(--border); border-radius: 12px;}
div[role="dialog"] {background: var(--bg3); color: var(--text); border-radius: 20px; animation: fadeUp .35s ease;}
@media (max-width: 640px) {
  .block-container {padding: 1rem 0.6rem 6rem 0.6rem;}
  h1 {font-size: 1.6rem;}
  .sub {font-size: 0.85rem;}
  [data-testid="stChatMessage"] {padding: 0.65rem 0.75rem; border-radius: 14px;}
  .stButton button {min-height: 44px;}
}
@media (prefers-reduced-motion: reduce) {* {animation: none !important; transition: none !important;}}
</style>
""".replace("{THEME}", "{" + THEME + "}")
st.markdown(CSS, unsafe_allow_html=True)

if not st.session_state.get("guide_seen"):
    st.session_state.guide_seen = True
    guide()

st.title(mode)
st.markdown('<p class="sub">Hỏi bằng chữ, ảnh hoặc giọng nói</p>', unsafe_allow_html=True)

cur = st.session_state.current
conv = st.session_state.convs[cur]
for m in conv["messages"]:
    with st.chat_message(m["role"]):
        st.write(m["content"])

nhap = st.chat_input("Nhập tin nhắn, đính kèm ảnh hoặc ghi âm...", accept_file=True,
                     file_type=["png", "jpg", "jpeg"], accept_audio=True)

if nhap:
    van_ban = getattr(nhap, "text", "") or ""
    files = list(getattr(nhap, "files", []) or [])
    audio = getattr(nhap, "audio", None)

    parts, ghi_chu = [], []
    if van_ban:
        parts.append(types.Part(text=van_ban))
    for f in files:
        parts.append(types.Part.from_bytes(data=f.getvalue(), mime_type=f.type or "image/jpeg"))
        ghi_chu.append("📷 ảnh")
    if audio:
        parts.append(types.Part.from_bytes(data=audio.getvalue(), mime_type="audio/wav"))
        ghi_chu.append("🎤 giọng nói")
    if not van_ban and parts:
        parts.insert(0, types.Part(text="Hãy xử lý nội dung đính kèm."))

    hien_thi = van_ban or "(đính kèm)"
    if ghi_chu:
        hien_thi += "\n\n" + " · ".join(ghi_chu)

    if not conv["messages"]:
        conv["title"] = (van_ban or "Cuộc trò chuyện mới")[:25]
    with st.chat_message("user"):
        st.write(hien_thi)
        for f in files:
            st.image(f)

    contents = [types.Content(role="user" if m["role"] == "user" else "model",
                              parts=[types.Part(text=m["content"])]) for m in conv["messages"]]
    contents.append(types.Content(role="user", parts=parts))

    with st.chat_message("assistant"):
        with st.spinner("Đang suy nghĩ..."):
            res = get_client().models.generate_content(
                model="gemini-2.5-flash", contents=contents,
                config=types.GenerateContentConfig(system_instruction=MODES[mode], temperature=nhiet_do))
        st.write(res.text)

    conv["messages"].append({"role": "user", "content": hien_thi})
    conv["messages"].append({"role": "assistant", "content": res.text})
    save_msg(cur, conv["title"], "user", hien_thi)
    save_msg(cur, conv["title"], "assistant", res.text)
    st.rerun()