import time
import uuid
import streamlit as st
from google import genai
from google.genai import types
from supabase import create_client

st.set_page_config(page_title="Chatbot quản lí thời gian", page_icon="✨", layout="centered",
                   initial_sidebar_state="collapsed")

MODES = {
    "⏰ Quản lý thời gian": ("Quản lý thời gian", "Bạn là trợ lý quản lý thời gian. Giúp lập kế hoạch, sắp xếp ưu tiên, chia nhỏ công việc. Trả lời ngắn gọn, thực tế bằng tiếng Việt."),
    "🎤 Viết bài phát biểu": ("Viết bài phát biểu", "Bạn là chuyên gia viết bài phát biểu. Giúp xây dựng dàn ý, mở bài, kết bài và luyện giọng điệu thuyết phục. Trả lời bằng tiếng Việt."),
    "📚 Giải bài tập ": ("Giải bài tập", "Bạn là gia sư. Nếu có ảnh, đọc đề trong ảnh trước. Giải từng bước, giải thích lý do mỗi bước, rồi nêu đáp án cuối. Trả lời bằng tiếng Việt."),
    "💬 Trò chuyện tự do ": ("Trò chuyện tự do", "Bạn là trợ lý thân thiện, giải thích dễ hiểu bằng tiếng Việt."),
}

SUGGEST = {
    "⏰ Quản lý thời gian": ["Lập thời gian biểu học cho ngày mai", "Thêm việc ôn toán rồi bật đồng hồ 25 phút",
                     "Tôi hay trì hoãn, làm sao để tập trung?", "Xem tôi còn việc gì chưa xong"],
    "🎤 Viết bài phát biểu": ["Viết mở bài thu hút cho bài thuyết trình", "Giúp tôi lập dàn ý bài phát biểu 3 phút",
                     "Làm sao bớt run khi nói trước lớp?", "Viết lời kết ấn tượng"],
    "📚 Giải bài tập ": ["Giải phương trình x² - 5x + 6 = 0", "Giải thích định luật II Newton bằng ví dụ",
                   "Cách làm bài nghị luận xã hội", "Chụp đề bài và gửi cho mình nhé"],
    "💬 Trò chuyện tự do ": ["Kể mình nghe một điều thú vị về hàng không", "Gợi ý cách học tiếng Anh hiệu quả",
                 "Giải thích AI agent là gì", "Máy bay bay lên được nhờ đâu?"],
}

AGENT_NOTE = (
    "\nBạn là một AI agent có công cụ: them_viec (thêm việc), xem_viec (xem danh sách việc), "
    "danh_dau_xong (đánh dấu một việc đã xong theo id), bat_pomodoro (bật đồng hồ tập trung hoặc nghỉ). "
    "Chỉ dùng công cụ khi người dùng yêu cầu hoặc đồng ý. Muốn đánh dấu xong thì gọi xem_viec trước để biết id. "
    "Sau khi dùng công cụ, nói ngắn gọn bạn đã làm gì."
)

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

# ---------- Cuộc trò chuyện ----------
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

# ---------- Việc cần làm ----------
def load_todos():
    try:
        rows = (db.table("todos").select("id,text,done").eq("user_id", uid)
                .order("created_at").execute().data)
        return rows, True
    except Exception:
        return [], False

def _toggle(tid, key):
    val = st.session_state.get(key, False)
    for t in st.session_state.todos:
        if t["id"] == tid:
            t["done"] = val
    db.table("todos").update({"done": val}).eq("id", tid).eq("user_id", uid).execute()

def _delete(tid):
    st.session_state.todos = [t for t in st.session_state.todos if t["id"] != tid]
    db.table("todos").delete().eq("id", tid).eq("user_id", uid).execute()

# ---------- Pomodoro ----------
def _start_pomo(phut, nhan):
    st.session_state.pomo_total = phut * 60
    st.session_state.pomo_end = time.time() + phut * 60
    st.session_state.pomo_label = nhan
    st.session_state.pomo_done = None

def pomodoro():
    end = st.session_state.get("pomo_end")
    nhan = st.session_state.get("pomo_label", "Tập trung")
    if end:
        con = end - time.time()
        if con <= 0:
            st.session_state.pomo_end = None
            st.session_state.pomo_done = nhan
            st.rerun()
        else:
            tong = st.session_state.get("pomo_total", 1500)
            st.markdown(f"### {int(con // 60):02d}:{int(con % 60):02d}")
            st.caption(nhan)
            st.progress(min(max(1 - con / tong, 0.0), 1.0))
            if st.button("⏹ Dừng", key="pomo_stop", use_container_width=True):
                st.session_state.pomo_end = None
                st.rerun()
    else:
        if st.session_state.get("pomo_done"):
            st.success(f"Hết giờ: {st.session_state.pomo_done}! 🎉")
        c1, c2 = st.columns(2)
        if c1.button("Học 25 phút", key="pomo_work", use_container_width=True):
            _start_pomo(25, "Tập trung")
            st.rerun()
        if c2.button("Nghỉ 5 phút", key="pomo_break", use_container_width=True):
            _start_pomo(5, "Nghỉ ngơi")
            st.rerun()

# ---------- Công cụ cho AI agent ----------
def them_viec(noi_dung: str) -> dict:
    """Thêm một việc mới vào danh sách việc cần làm của người dùng."""
    noi_dung = (noi_dung or "").strip()
    if not noi_dung:
        return {"ket_qua": "Nội dung trống, không thêm."}
    kq = db.table("todos").insert({"user_id": uid, "text": noi_dung}).execute()
    st.session_state.todos.append({"id": kq.data[0]["id"], "text": noi_dung, "done": False})
    st.session_state.actions.append(f"đã thêm việc “{noi_dung}”")
    return {"ket_qua": "Đã thêm", "id": kq.data[0]["id"]}

def xem_viec() -> dict:
    """Xem toàn bộ danh sách việc cần làm, gồm id, nội dung và trạng thái đã xong hay chưa."""
    return {"viec": [{"id": t["id"], "noi_dung": t["text"], "da_xong": t["done"]}
                     for t in st.session_state.todos]}

def danh_dau_xong(id_viec: int) -> dict:
    """Đánh dấu một việc là đã hoàn thành, theo id lấy từ xem_viec."""
    for t in st.session_state.todos:
        if t["id"] == id_viec:
            t["done"] = True
            db.table("todos").update({"done": True}).eq("id", id_viec).eq("user_id", uid).execute()
            st.session_state.actions.append(f"đã đánh dấu xong “{t['text']}”")
            return {"ket_qua": "Đã đánh dấu xong"}
    return {"ket_qua": "Không tìm thấy việc có id này"}

def bat_pomodoro(phut: int, loai: str) -> dict:
    """Bật đồng hồ đếm ngược. phut là số phút từ 1 đến 120. loai là 'tap trung' hoặc 'nghi'."""
    phut = max(1, min(int(phut), 120))
    nhan = "Nghỉ ngơi" if "nghi" in (loai or "").lower() or "nghỉ" in (loai or "").lower() else "Tập trung"
    _start_pomo(phut, nhan)
    st.session_state.actions.append(f"đã bật đồng hồ {phut} phút ({nhan.lower()})")
    return {"ket_qua": f"Đã bật {phut} phút"}

TOOLS = [them_viec, xem_viec, danh_dau_xong, bat_pomodoro]

def go_chu(text):
    for w in text.split(" "):
        yield w + " "
        time.sleep(0.02)

@st.dialog("📖 Hướng dẫn sử dụng", width="large")
def guide():
    st.markdown("""
### Chào mừng bạn 👋
Trợ lý AI giúp bạn **quản lý thời gian**, **viết bài phát biểu** và **giải bài tập**. Hỏi bằng chữ, ảnh hoặc giọng nói.

#### 1. Bắt đầu nhanh
- Bấm một **thẻ gợi ý** hoặc gõ câu hỏi vào thanh chat ở cuối trang, rồi nhấn Enter.
- Trợ lý nhớ nội dung cuộc trò chuyện hiện tại.

#### 2. Thanh chức năng ở đầu trang
- **➕ Mới**: bắt đầu cuộc trò chuyện mới.
- **🕘 Lịch sử**: mở lại hoặc xóa các cuộc trò chuyện cũ.
- **✅ Việc**: danh sách việc cần làm, tick khi xong, bấm 🗑 để xóa.
- **⏱️ Đồng hồ**: Pomodoro, học 25 phút rồi nghỉ 5 phút.
- **⚙️ Cài đặt**: chế độ sáng tối và độ sáng tạo.
- **📖 Hướng dẫn**: mở lại bảng này.

#### 3. Chọn chế độ
Dải nút ngay dưới tiêu đề: **QUản lí thời gian**, **Viết bài phát biểu**, **Giải bài tập**, **Trò chuyện tự do**. Bấm để đổi vai trò của trợ lý.

#### 4. Trợ lý tự làm việc (AI agent)
Bạn chỉ cần nói, ví dụ:
- "Thêm việc làm bài tập toán vào danh sách."
- "Xem tôi còn việc gì chưa xong."
- "Lên kế hoạch ôn thi, thêm các việc vào danh sách rồi bật đồng hồ 25 phút."

Mỗi khi tự thao tác, trợ lý ghi một dòng 🛠 cuối câu trả lời.

#### 5. Gửi ảnh và giọng nói
- Bấm biểu tượng đính kèm ở thanh chat để gửi ảnh, trên điện thoại có thể chụp luôn.
- Bấm biểu tượng micro để ghi âm, lần đầu hãy chọn **Cho phép** micro.
- Ảnh đề bài hợp nhất với chế độ **Bài tập**: chụp rõ, đủ sáng.

#### 6. Lưu lịch sử
Dữ liệu gắn với **đường link bạn đang mở**. Hãy lưu đúng link đó. Ai có link này cũng xem được dữ liệu, nên đừng chia sẻ nó.

#### 7. Lưu ý
- AI có thể trả lời sai, hãy kiểm tra lại bài tập và số liệu quan trọng.
- Không nhập mật khẩu, số thẻ hay thông tin nhạy cảm.
- Ảnh và giọng nói không được lưu, chỉ lưu phần chữ.
""")

# ---------- Trạng thái ----------
if "convs" not in st.session_state:
    st.session_state.convs = load_convs()
    if not st.session_state.convs:
        st.session_state.convs = {uuid.uuid4().hex: {"title": "Cuộc trò chuyện mới", "messages": []}}
    st.session_state.current = list(st.session_state.convs.keys())[-1]

if "todos" not in st.session_state:
    st.session_state.todos, st.session_state.todos_ok = load_todos()

st.session_state.actions = []

def _set_theme():
    st.query_params["theme"] = "dark" if st.session_state.get("toi") else "light"

def _suggest(text):
    st.session_state.pending = text

toi = st.query_params.get("theme", "dark") == "dark"

# ---------- Giao diện ----------
if toi:
    THEME = """--bg1:#1e293b;--bg2:#0f172a;--bg3:#0b1020;--solid:#111827;--text:#f1f5f9;--muted:#94a3b8;
    --card:rgba(255,255,255,0.06);--border:rgba(255,255,255,0.12);--input:#1f2937;
    --accent:#60a5fa;--accent2:#a78bfa;--hover:rgba(96,165,250,0.22);--shadow:0 10px 34px rgba(0,0,0,0.38);
    color-scheme:dark;"""
else:
    THEME = """--bg1:#e0e7ff;--bg2:#f1f5f9;--bg3:#f8fafc;--solid:#ffffff;--text:#0f172a;--muted:#475569;
    --card:#ffffff;--border:rgba(15,23,42,0.12);--input:#ffffff;
    --accent:#2563eb;--accent2:#7c3aed;--hover:rgba(37,99,235,0.12);--shadow:0 10px 34px rgba(15,23,42,0.10);
    color-scheme:light;"""

CSS = """
<style>
:root {THEME}
#MainMenu, footer, [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"] {display: none !important;}
html {scroll-behavior: smooth;}

@keyframes drift {0% {background-position: 0% 0%;} 50% {background-position: 100% 60%;} 100% {background-position: 0% 0%;}}
@keyframes fadeUp {from {opacity: 0; transform: translateY(14px);} to {opacity: 1; transform: translateY(0);}}

.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
  background: radial-gradient(900px 500px at 15% -10%, var(--bg1) 0%, transparent 60%),
              radial-gradient(800px 500px at 100% 10%, var(--hover) 0%, transparent 55%),
              linear-gradient(180deg, var(--bg2) 0%, var(--bg3) 100%) !important;
  background-size: 140% 140%, 140% 140%, 100% 100% !important;
  animation: drift 24s ease-in-out infinite;
  color: var(--text) !important;
}
[data-testid="stHeader"] {background: transparent !important;}
.block-container {max-width: 780px; padding: 1.6rem 1rem 8rem 1rem;}
p, li, label, span, div {color: var(--text);}

/* Tiêu đề */
.hero {text-align: center; margin: 0.4rem 0 1.1rem 0; animation: fadeUp .6s ease;}
.hero h1 {font-size: 2.3rem; font-weight: 800; letter-spacing: -1px; margin: 0;
  background: linear-gradient(90deg, var(--accent), var(--accent2));
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;}
.hero p {color: var(--muted) !important; margin: .35rem 0 0 0; font-size: 1rem;}
.badge {display: inline-block; padding: .22rem .75rem; border-radius: 999px; font-size: .78rem; font-weight: 600;
  border: 1px solid var(--border); background: var(--card); color: var(--muted) !important; margin-bottom: .7rem;}

/* Nút chức năng */
.stButton button, [data-testid="stPopover"] button, [data-testid="stFormSubmitButton"] button {
  border-radius: 14px !important; border: 1px solid var(--border) !important;
  background: var(--card) !important; color: var(--text) !important; font-weight: 600;
  min-height: 46px; box-shadow: var(--shadow);
  transition: background .25s ease, border-color .25s ease, transform .25s ease, box-shadow .25s ease;
}
.stButton button *, [data-testid="stPopover"] button *, [data-testid="stFormSubmitButton"] button * {color: var(--text) !important;}
.stButton button:hover, [data-testid="stPopover"] button:hover, [data-testid="stFormSubmitButton"] button:hover {
  background: var(--hover) !important; border-color: var(--accent) !important; transform: translateY(-2px);
}
.stButton button:active, [data-testid="stPopover"] button:active {transform: scale(0.97);}
.st-key-toolbar [data-testid="stHorizontalBlock"] {flex-wrap: nowrap !important; gap: .55rem !important;}
.st-key-toolbar [data-testid="stColumn"] {min-width: 0 !important; flex: 1 1 0 !important;}

/* Hộp mở ra từ nút (popover) */
[data-testid="stPopoverBody"] {
  background: var(--solid) !important; border: 1px solid var(--border) !important;
  border-radius: 16px !important; box-shadow: var(--shadow); min-width: 280px;
}
[data-testid="stPopoverBody"] * {color: var(--text) !important;}
[data-testid="stCaptionContainer"] * {color: var(--muted) !important;}
[data-testid="stForm"] {border: none !important; padding: 0 !important; background: transparent !important;}
[data-testid="stProgress"] div[role="progressbar"] > div {background: linear-gradient(90deg, var(--accent), var(--accent2)) !important;}
[data-testid="stAlert"] * {color: var(--text) !important;}

/* Chọn chế độ */
[data-testid="stSegmentedControl"] button, .st-key-modes button {
  background: var(--card) !important; border: 1px solid var(--border) !important; color: var(--text) !important;
  border-radius: 12px !important; font-weight: 600; transition: all .25s ease;
}
.st-key-modes button[aria-checked="true"], .st-key-modes button[aria-pressed="true"], .st-key-modes button[kind="segmented_controlActive"] {
  background: linear-gradient(90deg, var(--accent), var(--accent2)) !important; border-color: transparent !important;
}
.st-key-modes button[aria-checked="true"] *, .st-key-modes button[aria-pressed="true"] *, .st-key-modes button[kind="segmented_controlActive"] * {color: #ffffff !important;}
.st-key-modes {margin: .9rem 0 .4rem 0;}

/* Thẻ gợi ý */
.st-key-suggest .stButton button {
  min-height: 74px; text-align: left; justify-content: flex-start; padding: .8rem 1rem;
  white-space: normal; line-height: 1.35; font-weight: 500;
}
.st-key-suggest [data-testid="stColumn"] {animation: fadeUp .6s ease;}
.welcome {text-align: center; color: var(--muted) !important; margin: 1.2rem 0 .8rem 0; font-size: .98rem; animation: fadeUp .6s ease;}

/* Ô nhập chữ */
[data-baseweb="input"], [data-baseweb="input"] > div, [data-testid="stTextInput"] div[data-baseweb="base-input"] {
  background: var(--input) !important; border-color: var(--border) !important; border-radius: 12px;
}
[data-baseweb="input"] input {background: transparent !important; color: var(--text) !important;
  -webkit-text-fill-color: var(--text) !important; caret-color: var(--text) !important;}
[data-baseweb="input"] input::placeholder {color: var(--muted) !important; -webkit-text-fill-color: var(--muted) !important; opacity: 1;}

/* Tin nhắn */
[data-testid="stChatMessage"] {
  background: var(--card) !important; border: 1px solid var(--border); border-radius: 20px;
  padding: 0.9rem 1.1rem; box-shadow: var(--shadow); animation: fadeUp .45s cubic-bezier(.2,.8,.2,1);
}
[data-testid="stChatMessage"] * {color: var(--text) !important;}
[data-testid="stChatMessage"] pre, [data-testid="stCode"], [data-testid="stCode"] pre {
  background: var(--hover) !important; border: 1px solid var(--border); border-radius: 12px; overflow-x: auto;
}
[data-testid="stChatMessage"] pre *, [data-testid="stCode"] * {
  background: transparent !important; color: var(--text) !important; -webkit-text-fill-color: var(--text) !important;
}
[data-testid="stChatMessage"] :not(pre) > code {
  background: var(--hover) !important; color: var(--text) !important; padding: 0.15em 0.4em; border-radius: 6px;
}

/* Thanh chat dưới cùng */
[data-testid="stBottom"], [data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] {background: transparent !important;}
[data-testid="stChatInput"], [data-testid="stChatInput"] > div,
[data-testid="stChatInput"] div[data-baseweb="textarea"], [data-testid="stChatInput"] div[data-baseweb="base-input"] {
  background: var(--input) !important; border-color: var(--border) !important; border-radius: 22px;
}
[data-testid="stChatInput"] {border: 1px solid var(--border); box-shadow: var(--shadow); transition: box-shadow .3s ease, border-color .3s ease;}
[data-testid="stChatInput"]:focus-within {border-color: var(--accent); box-shadow: 0 0 0 3px var(--hover);}
[data-testid="stChatInput"] textarea {background: transparent !important; color: var(--text) !important; -webkit-text-fill-color: var(--text) !important;}
[data-testid="stChatInput"] textarea::placeholder {color: var(--muted) !important; -webkit-text-fill-color: var(--muted) !important; opacity: 1;}
[data-testid="stChatInput"] button {background: transparent !important;}
[data-testid="stChatInput"] button svg {fill: var(--muted) !important; color: var(--muted) !important;}

/* Cửa sổ hướng dẫn */
[data-testid="stDialog"] {background: rgba(0,0,0,0.55) !important;}
[data-testid="stDialog"] div[role="dialog"] {
  background: var(--solid) !important; color: var(--text) !important; opacity: 1 !important;
  border-radius: 22px; border: 1px solid var(--border); animation: fadeUp .35s ease;
}
[data-testid="stDialog"] div[role="dialog"] * {color: var(--text) !important; opacity: 1 !important;}
[data-testid="stDialog"] svg {fill: var(--text) !important;}

@media (max-width: 640px) {
  .block-container {padding: 1rem .6rem 8rem .6rem;}
  .hero h1 {font-size: 1.7rem;}
  .hero p {font-size: .88rem;}
  .stButton button, [data-testid="stPopover"] button {min-height: 46px; font-size: .86rem; padding: 0 .3rem;}
  .st-key-suggest .stButton button {min-height: 64px;}
  [data-testid="stChatMessage"] {padding: .7rem .8rem; border-radius: 16px;}
}
@media (prefers-reduced-motion: reduce) {* {animation: none !important; transition: none !important;}}
</style>
""".replace("{THEME}", "{" + THEME + "}")
st.markdown(CSS, unsafe_allow_html=True)

# ---------- Đầu trang ----------
st.markdown(
    '<div class="hero"><span class="badge">✨ AI Agent · Hỗ trợ học tập </span>'
    '<h1>Trợ lý thông minh</h1>'
    '<p>Lập kế hoạch, luyện nói và giải bài tập. Hỏi bằng chữ, ảnh hoặc giọng nói.</p></div>',
    unsafe_allow_html=True,
)

with st.container(key="toolbar"):
    r1 = st.columns(3)
    r2 = st.columns(3)

    if r1[0].button("➕ Mới", use_container_width=True, help="Cuộc trò chuyện mới"):
        nid = uuid.uuid4().hex
        st.session_state.convs[nid] = {"title": "Cuộc trò chuyện mới", "messages": []}
        st.session_state.current = nid
        st.rerun()

    with r1[1].popover("🕘 Lịch sử", use_container_width=True):
        st.markdown("**Các cuộc trò chuyện**")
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

    with r1[2].popover("✅ Việc", use_container_width=True):
        st.markdown("**Việc cần làm**")
        if not st.session_state.todos_ok:
            st.caption("Chưa tạo bảng todos trong Supabase.")
        else:
            with st.form("add_todo", clear_on_submit=True):
                moi = st.text_input("Việc mới", placeholder="Thêm việc cần làm...", label_visibility="collapsed")
                them = st.form_submit_button("Thêm", use_container_width=True)
            if them and moi.strip():
                kq = db.table("todos").insert({"user_id": uid, "text": moi.strip()}).execute()
                st.session_state.todos.append({"id": kq.data[0]["id"], "text": moi.strip(), "done": False})
                st.rerun()
            if not st.session_state.todos:
                st.caption("Chưa có việc nào.")
            for t in st.session_state.todos:
                a, b = st.columns([6, 1])
                key = f"td{t['id']}_{int(t['done'])}"
                nhan = f"~~{t['text']}~~" if t["done"] else t["text"]
                a.checkbox(nhan, value=t["done"], key=key, on_change=_toggle, args=(t["id"], key))
                b.button("🗑", key=f"tdd{t['id']}", on_click=_delete, args=(t["id"],))

    with r2[0].popover("⏱️ Đồng hồ", use_container_width=True):
        st.markdown("**Pomodoro**")
        chay = "1s" if st.session_state.get("pomo_end") else None
        st.fragment(run_every=chay)(pomodoro)()

    with r2[1].popover("⚙️ Cài đặt", use_container_width=True):
        st.markdown("**Cài đặt**")
        st.toggle("🌙 Chế độ tối", value=toi, key="toi", on_change=_set_theme)
        st.slider("Độ sáng tạo", 0.0, 1.5, 0.7, 0.1, key="temp")

    if r2[2].button("📖 Hướng dẫn", use_container_width=True):
        st.session_state.guide_seen = True
        guide()

with st.container(key="modes"):
    chon = st.segmented_control("Chế độ", list(MODES.keys()), default=list(MODES.keys())[0],
                                key="mode_sel", label_visibility="collapsed")
chon = chon or list(MODES.keys())[0]
mode_name, mode_prompt = MODES[chon]
nhiet_do = st.session_state.get("temp", 0.7)

if not st.session_state.get("guide_seen"):
    st.session_state.guide_seen = True
    guide()

# ---------- Hội thoại ----------
cur = st.session_state.current
conv = st.session_state.convs[cur]
pending = st.session_state.pop("pending", None)

for m in conv["messages"]:
    with st.chat_message(m["role"]):
        st.write(m["content"])

if not conv["messages"] and not pending:
    st.markdown(f'<p class="welcome">Bạn đang ở chế độ <b>{mode_name}</b>. Thử một gợi ý bên dưới nhé:</p>',
                unsafe_allow_html=True)
    with st.container(key="suggest"):
        gy = SUGGEST[chon]
        for i in range(0, len(gy), 2):
            cols = st.columns(2)
            for j, col in enumerate(cols):
                if i + j < len(gy):
                    col.button(gy[i + j], key=f"gy{chon}{i + j}", use_container_width=True,
                               on_click=_suggest, args=(gy[i + j],))
nhap = st.chat_input("Nhập tin nhắn, đính kèm ảnh hoặc ghi âm...", accept_file="multiple",
                     file_type=["png", "jpg", "jpeg", "jfif", "webp"], accept_audio=True)
van_ban, files, audio = "", [], None
if nhap:
    van_ban = getattr(nhap, "text", "") or ""
    files = list(getattr(nhap, "files", []) or [])
    audio = getattr(nhap, "audio", None)
elif pending:
    van_ban = pending

if van_ban or files or audio:
    parts, ghi_chu = [], []
    if van_ban:
        parts.append(types.Part(text=van_ban))
    for f in files:
        duoi = f.name.lower().split(".")[-1]
        mime = {"png": "image/png", "webp": "image/webp"}.get(duoi, "image/jpeg")
        parts.append(types.Part.from_bytes(data=f.getvalue(), mime_type=mime))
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

    tra_loi = None
    with st.chat_message("assistant"):
        try:
            with st.spinner("Đang suy nghĩ..."):
                res = get_client().models.generate_content(
                    model="gemini-2.5-flash", contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=mode_prompt + AGENT_NOTE,
                        temperature=nhiet_do,
                        tools=TOOLS,
                    ),
                )
            tra_loi = res.text or "Mình đã làm xong."
            st.write_stream(go_chu(tra_loi))
            if st.session_state.actions:
                tra_loi += "\n\n🛠 *Trợ lý " + "; ".join(st.session_state.actions) + ".*"
        except Exception:
            st.error("Có lỗi khi gọi AI. Bạn thử gửi lại sau ít giây nhé.")

    if tra_loi:
        conv["messages"].append({"role": "user", "content": hien_thi})
        conv["messages"].append({"role": "assistant", "content": tra_loi})
        save_msg(cur, conv["title"], "user", hien_thi)
        save_msg(cur, conv["title"], "assistant", tra_loi)
        st.rerun()