import uuid
import streamlit as st
from google import genai
from google.genai import types
from supabase import create_client

st.set_page_config(page_title="Trợ lý thông minh", page_icon="✨", layout="centered", initial_sidebar_state="auto")

st.markdown("""
<style>
#MainMenu, footer {visibility: hidden;}
.stApp {background: radial-gradient(1200px 600px at 20% -10%, #1e293b 0%, #0f172a 45%, #0b1020 100%); color: #e5e7eb;}
[data-testid="stHeader"] {background: transparent;}
.block-container {max-width: 760px; padding: 2rem 1rem 6rem 1rem;}
h1 {text-align: center; font-weight: 700; letter-spacing: -0.5px;
  background: linear-gradient(90deg, #60a5fa, #a78bfa);
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;}
.sub {text-align: center; color: #94a3b8; margin: -0.5rem 0 1.5rem 0;}
[data-testid="stSidebar"] {background: #0b1220; border-right: 1px solid rgba(255,255,255,0.06);}
[data-testid="stSidebar"] * {color: #e2e8f0;}
@keyframes fadeUp {from {opacity: 0; transform: translateY(10px);} to {opacity: 1; transform: translateY(0);}}
[data-testid="stChatMessage"] {background: rgba(255,255,255,0.045); border: 1px solid rgba(255,255,255,0.06);
  border-radius: 16px; padding: 0.8rem 1rem; animation: fadeUp 0.35s ease-out;}
.stButton button {border-radius: 10px; border: 1px solid rgba(255,255,255,0.1);
  background: rgba(255,255,255,0.05); transition: all 0.2s ease;}
.stButton button:hover {background: rgba(96,165,250,0.18); border-color: #60a5fa; transform: translateY(-1px);}
[data-testid="stChatInput"] {border-radius: 18px; border: 1px solid rgba(255,255,255,0.12); background: #111827;}
@media (max-width: 640px) {
  .block-container {padding: 1rem 0.6rem 6rem 0.6rem;}
  h1 {font-size: 1.6rem;}
  .sub {font-size: 0.85rem;}
  [data-testid="stChatMessage"] {padding: 0.6rem 0.7rem; border-radius: 14px;}
  .stButton button {min-height: 44px;}
}
</style>
""", unsafe_allow_html=True)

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

# Mã người dùng nằm trong đường link, mở lại link đó là thấy lại lịch sử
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

if "convs" not in st.session_state:
    st.session_state.convs = load_convs()
    if not st.session_state.convs:
        st.session_state.convs = {uuid.uuid4().hex: {"title": "Cuộc trò chuyện mới", "messages": []}}
    st.session_state.current = list(st.session_state.convs.keys())[-1]

with st.sidebar:
    st.markdown("### ✨ Trợ lý")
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
    mode = st.selectbox("Chế độ", list(MODES.keys()))
    nhiet_do = st.slider("Độ sáng tạo", 0.0, 1.5, 0.7, 0.1)
    st.caption("Mẹo: lưu đường link trang này để xem lại lịch sử.")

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