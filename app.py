import time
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
            st.markdown(f"**{nhan}** · {int(con // 60):02d}:{int(con % 60):02d}")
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
Đây là trợ lý AI giúp bạn **quản lý thời gian**, **viết bài phát biểu** và **giải bài tập**. Bạn có thể hỏi bằng chữ, ảnh hoặc giọng nói.

#### 1. Bắt đầu nhanh
- Gõ câu hỏi vào thanh chat ở cuối trang, rồi nhấn Enter.
- Câu trả lời hiện dần từng chữ ngay bên dưới.
- Trợ lý nhớ nội dung cuộc trò chuyện hiện tại.

#### 2. Trợ lý tự làm việc (AI agent)
Trợ lý có thể tự thao tác thay bạn, bạn chỉ cần nói:
- "Thêm việc làm bài tập toán vào danh sách."
- "Xem tôi còn việc gì chưa xong."
- "Đánh dấu việc làm bài tập toán là xong."
- "Lên kế hoạch ôn thi, thêm các việc vào danh sách rồi bật đồng hồ 25 phút."

Mỗi khi tự thao tác, trợ lý ghi một dòng 🛠 cuối câu trả lời để bạn biết nó đã làm gì.

#### 3. Chọn chế độ
Mở **Cài đặt** trong menu bên trái, mục **Chế độ**:
- **Quản lý thời gian**: lập thời gian biểu, sắp xếp ưu tiên, chia nhỏ việc lớn.
- **Viết bài phát biểu**: lên dàn ý, viết mở bài, kết bài, chỉnh giọng văn.
- **Giải bài tập**: giải từng bước, có giải thích lý do.
- **Trò chuyện tự do**: hỏi bất cứ điều gì.

#### 4. Gửi ảnh
- Bấm biểu tượng đính kèm ở thanh chat, chọn ảnh từ máy.
- Trên điện thoại, bạn có thể chụp ảnh mới bằng camera.
- Hợp nhất với chế độ **Giải bài tập**: chụp rõ đề, đủ sáng, không bị cắt chữ.

#### 5. Gửi giọng nói
- Bấm biểu tượng micro ở thanh chat, nói, rồi dừng ghi âm và gửi.
- Lần đầu, trình duyệt sẽ hỏi quyền dùng micro, bạn chọn **Cho phép**.

#### 6. Việc cần làm
- Mở mục **✅ Việc cần làm** trong menu, gõ việc mới rồi bấm **Thêm**.
- Tick vào ô vuông khi làm xong, bấm 🗑 để xóa.

#### 7. Đồng hồ Pomodoro
- Mở mục **⏱️ Pomodoro**, bấm **Học 25 phút** để tập trung, **Nghỉ 5 phút** để nghỉ ngắn.
- Giữ trang mở để đồng hồ chạy và báo khi hết giờ.

#### 8. Quản lý cuộc trò chuyện
- Bấm **➕ Cuộc trò chuyện mới** để bắt đầu chủ đề khác.
- Mục **Lịch sử** liệt kê các cuộc trò chuyện, bấm vào để mở lại, bấm 🗑 để xóa.

#### 9. Cài đặt khác
- **Chế độ tối**: đổi giao diện sáng và tối.
- **Độ sáng tạo**: kéo thấp để trả lời chắc chắn, kéo cao để ý tưởng phong phú hơn.

#### 10. Lưu lịch sử
Lịch sử và việc cần làm gắn với **đường link bạn đang mở**. Hãy lưu đúng đường link đó. Ai có link này cũng xem được dữ liệu, nên đừng chia sẻ nó.

#### 11. Lưu ý
- AI có thể trả lời sai, hãy kiểm tra lại bài tập và số liệu quan trọng.
- Không nhập mật khẩu, số thẻ hay thông tin nhạy cảm.
- Ảnh và giọng nói không được lưu, chỉ lưu phần chữ.
- Xem lại hướng dẫn bằng nút **📖 Hướng dẫn sử dụng** trong menu bên trái.
""")

if "convs" not in st.session_state:
    st.session_state.convs = load_convs()
    if not st.session_state.convs:
        st.session_state.convs = {uuid.uuid4().hex: {"title": "Cuộc trò chuyện mới", "messages": []}}
    st.session_state.current = list(st.session_state.convs.keys())[-1]

if "todos" not in st.session_state:
    st.session_state.todos, st.session_state.todos_ok = load_todos()

st.session_state.actions = []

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
    with st.expander("✅ Việc cần làm"):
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

    with st.expander("⏱️ Pomodoro"):
        chay = "1s" if st.session_state.get("pomo_end") else None
        st.fragment(run_every=chay)(pomodoro)()

    st.markdown("---")
    st.markdown("**Cài đặt**")
    toi = st.toggle("🌙 Chế độ tối", value=(st.query_params.get("theme", "dark") == "dark"))
    st.query_params["theme"] = "dark" if toi else "light"
    mode = st.selectbox("Chế độ", list(MODES.keys()))
    nhiet_do = st.slider("Độ sáng tạo", 0.0, 1.5, 0.7, 0.1)
    st.caption("Mẹo: lưu đường link trang này để xem lại lịch sử.")

if toi:
    THEME = """--bg1:#1e293b;--bg2:#0f172a;--bg3:#0b1020;--solid:#111827;--text:#f1f5f9;--muted:#94a3b8;
    --card:rgba(255,255,255,0.06);--border:rgba(255,255,255,0.12);--side:#0b1220;--input:#1f2937;
    --accent:#60a5fa;--accent2:#a78bfa;--hover:rgba(96,165,250,0.22);--shadow:0 8px 30px rgba(0,0,0,0.35);
    color-scheme:dark;"""
else:
    THEME = """--bg1:#e0e7ff;--bg2:#f1f5f9;--bg3:#f8fafc;--solid:#ffffff;--text:#0f172a;--muted:#475569;
    --card:#ffffff;--border:rgba(15,23,42,0.12);--side:#ffffff;--input:#ffffff;
    --accent:#2563eb;--accent2:#7c3aed;--hover:rgba(37,99,235,0.12);--shadow:0 8px 30px rgba(15,23,42,0.08);
    color-scheme:light;"""

CSS = """
<style>
:root {THEME}
#MainMenu, footer {visibility: hidden;}
html {scroll-behavior: smooth;}

.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
  background: radial-gradient(1200px 600px at 20% -10%, var(--bg1) 0%, var(--bg2) 45%, var(--bg3) 100%) !important;
  color: var(--text) !important;
  transition: background .4s ease, color .4s ease;
}
[data-testid="stHeader"] {background: transparent !important;}
[data-testid="stHeader"] *, [data-testid="stExpandSidebarButton"] * {color: var(--text) !important; fill: var(--text) !important;}
.block-container {max-width: 760px; padding: 2rem 1rem 7rem 1rem;}

h1 {text-align: center; font-weight: 700; letter-spacing: -0.5px;
  background: linear-gradient(90deg, var(--accent), var(--accent2));
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;}
.sub {text-align: center; color: var(--muted) !important; margin: -0.5rem 0 1.5rem 0;}

/* Menu bên trái */
[data-testid="stSidebar"], [data-testid="stSidebarContent"] {
  background: var(--side) !important; border-right: 1px solid var(--border);
}
[data-testid="stSidebar"] *, [data-testid="stWidgetLabel"] * {color: var(--text) !important;}
[data-testid="stSidebar"] svg {fill: var(--text) !important;}
[data-testid="stCaptionContainer"] * {color: var(--muted) !important;}

/* Mục xổ xuống: Việc cần làm, Pomodoro */
[data-testid="stExpander"], [data-testid="stExpander"] details {
  background: var(--card) !important; border: 1px solid var(--border) !important; border-radius: 12px !important;
}
[data-testid="stExpander"] summary {background: transparent !important; color: var(--text) !important; border-radius: 12px;}
[data-testid="stExpander"] summary:hover {background: var(--hover) !important;}
[data-testid="stExpander"] summary * {color: var(--text) !important;}
[data-testid="stExpanderDetails"] {background: transparent !important;}
[data-testid="stForm"] {border: none !important; padding: 0 !important; background: transparent !important;}
[data-testid="stProgress"] div[role="progressbar"] > div {background: linear-gradient(90deg, var(--accent), var(--accent2)) !important;}
[data-testid="stAlert"] * {color: var(--text) !important;}

/* Ô nhập chữ */
[data-testid="stTextInput"] div[data-baseweb="base-input"], [data-baseweb="input"], [data-baseweb="input"] > div {
  background: var(--input) !important; border-color: var(--border) !important; border-radius: 12px;
}
[data-testid="stTextInput"] input, [data-baseweb="input"] input {
  background: transparent !important; color: var(--text) !important;
  -webkit-text-fill-color: var(--text) !important; caret-color: var(--text) !important;
}
[data-testid="stTextInput"] input::placeholder, [data-baseweb="input"] input::placeholder {
  color: var(--muted) !important; -webkit-text-fill-color: var(--muted) !important; opacity: 1;
}

/* Tin nhắn */
@keyframes fadeUp {from {opacity: 0; transform: translateY(12px);} to {opacity: 1; transform: translateY(0);}}
[data-testid="stChatMessage"] {
  background: var(--card) !important; border: 1px solid var(--border); border-radius: 18px;
  padding: 0.85rem 1.05rem; box-shadow: var(--shadow);
  animation: fadeUp .45s cubic-bezier(.2,.8,.2,1);
}
[data-testid="stChatMessage"] * {color: var(--text) !important;}

/* Khung code và biểu đồ chữ */
[data-testid="stChatMessage"] pre, [data-testid="stCode"], [data-testid="stCode"] pre {
  background: var(--hover) !important; border: 1px solid var(--border);
  border-radius: 12px; overflow-x: auto;
}
[data-testid="stChatMessage"] pre *, [data-testid="stCode"] * {
  background: transparent !important; color: var(--text) !important;
  -webkit-text-fill-color: var(--text) !important;
}
[data-testid="stChatMessage"] :not(pre) > code {
  background: var(--hover) !important; color: var(--text) !important;
  padding: 0.15em 0.4em; border-radius: 6px;
}

/* Nút */
.stButton button, [data-testid="stFormSubmitButton"] button {
  border-radius: 12px; border: 1px solid var(--border) !important;
  background: var(--card) !important; color: var(--text) !important;
  transition: background .25s ease, border-color .25s ease, transform .25s ease;
}
.stButton button *, [data-testid="stFormSubmitButton"] button * {color: var(--text) !important;}
.stButton button:hover, [data-testid="stFormSubmitButton"] button:hover {background: var(--hover) !important; border-color: var(--accent) !important; transform: translateY(-2px);}
.stButton button:active {transform: scale(0.97);}

/* Thanh chat dưới cùng */
[data-testid="stBottom"], [data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] {
  background: var(--bg3) !important;
}
[data-testid="stChatInput"], [data-testid="stChatInput"] > div,
[data-testid="stChatInput"] div[data-baseweb="textarea"], [data-testid="stChatInput"] div[data-baseweb="base-input"] {
  background: var(--input) !important; border-color: var(--border) !important; border-radius: 20px;
}
[data-testid="stChatInput"] {border: 1px solid var(--border); box-shadow: var(--shadow); transition: box-shadow .3s ease, border-color .3s ease;}
[data-testid="stChatInput"]:focus-within {border-color: var(--accent); box-shadow: 0 0 0 3px var(--hover);}
[data-testid="stChatInput"] textarea {background: transparent !important; color: var(--text) !important; -webkit-text-fill-color: var(--text) !important;}
[data-testid="stChatInput"] textarea::placeholder {color: var(--muted) !important; -webkit-text-fill-color: var(--muted) !important; opacity: 1;}
[data-testid="stChatInput"] button {background: transparent !important;}
[data-testid="stChatInput"] button svg {fill: var(--muted) !important; color: var(--muted) !important;}

/* Ô chọn chế độ và danh sách thả xuống */
[data-baseweb="select"] > div {background: var(--input) !important; border-color: var(--border) !important; border-radius: 12px;}
[data-baseweb="select"] * {color: var(--text) !important; -webkit-text-fill-color: var(--text) !important;}
[data-baseweb="select"] svg {fill: var(--muted) !important;}
[data-baseweb="popover"], [data-baseweb="popover"] > div, [data-baseweb="menu"], ul[role="listbox"] {
  background: var(--solid) !important; border: 1px solid var(--border); border-radius: 12px;
}
[role="option"], [data-baseweb="menu"] li {background: var(--solid) !important; color: var(--text) !important;}
[role="option"] *, [data-baseweb="menu"] li * {color: var(--text) !important;}
[role="option"]:hover, [aria-selected="true"][role="option"] {background: var(--hover) !important;}

/* Cửa sổ hướng dẫn */
[data-testid="stDialog"] {background: rgba(0,0,0,0.55) !important;}
[data-testid="stDialog"] div[role="dialog"] {
  background: var(--solid) !important; color: var(--text) !important; opacity: 1 !important;
  border-radius: 20px; border: 1px solid var(--border); animation: fadeUp .35s ease;
}
[data-testid="stDialog"] div[role="dialog"] * {color: var(--text) !important; opacity: 1 !important;}
[data-testid="stDialog"] svg {fill: var(--text) !important;}

@media (max-width: 640px) {
  .block-container {padding: 1rem 0.6rem 7rem 0.6rem;}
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
st.markdown('<p class="sub">Hỏi bằng chữ, ảnh hoặc giọng nói. Trợ lý có thể tự thêm việc và bật đồng hồ giúp bạn.</p>', unsafe_allow_html=True)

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

    tra_loi = None
    with st.chat_message("assistant"):
        try:
            with st.spinner("Đang suy nghĩ..."):
                res = get_client().models.generate_content(
                    model="gemini-2.5-flash", contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=MODES[mode] + AGENT_NOTE,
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