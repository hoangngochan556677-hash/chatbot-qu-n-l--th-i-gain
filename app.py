import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="Trợ lý thông minh", page_icon="🗓️", layout="wide")

st.markdown("""
<style>
#MainMenu, footer {visibility: hidden;}
.block-container {max-width: 800px; padding-top: 2rem;}
h1 {text-align: center; font-weight: 600; letter-spacing: -0.5px; color: #1f2937;}
.sub {text-align: center; color: #6b7280; margin-bottom: 2rem;}
@keyframes fadeUp {
  from {opacity: 0; transform: translateY(8px);}
  to {opacity: 1; transform: translateY(0);}
}
[data-testid="stChatMessage"] {animation: fadeUp 0.35s ease-out; border-radius: 12px;}
[data-testid="stSidebar"] {background: #f8fafc;}
.stButton button {border-radius: 8px; transition: all 0.2s ease;}
.stButton button:hover {transform: translateY(-1px);}
</style>
""", unsafe_allow_html=True)

MODES = {
    "Quản lý thời gian": "Bạn là trợ lý quản lý thời gian. Giúp lập kế hoạch, sắp xếp ưu tiên, chia nhỏ công việc. Trả lời ngắn gọn, thực tế bằng tiếng Việt.",
    "Viết bài phát biểu": "Bạn là chuyên gia viết bài phát biểu. Giúp xây dựng dàn ý, mở bài, kết bài và luyện giọng điệu thuyết phục. Trả lời bằng tiếng Việt.",
    "Giải bài tập": "Bạn là gia sư. Khi nhận đề bài, hãy giải từng bước rõ ràng, giải thích lý do mỗi bước, rồi nêu đáp án cuối. Nếu có ảnh, đọc đề trong ảnh trước. Trả lời bằng tiếng Việt.",
    "Trò chuyện tự do": "Bạn là trợ lý thân thiện, giải thích dễ hiểu bằng tiếng Việt.",
}

@st.cache_resource
def get_client():
    return genai.Client()

if "convs" not in st.session_state:
    st.session_state.convs = {1: {"title": "Cuộc trò chuyện 1", "messages": []}}
    st.session_state.current = 1
    st.session_state.counter = 1
    st.session_state.k = 0

with st.sidebar:
    st.header("Menu")
    if st.button("➕ Cuộc trò chuyện mới", use_container_width=True):
        st.session_state.counter += 1
        n = st.session_state.counter
        st.session_state.convs[n] = {"title": f"Cuộc trò chuyện {n}", "messages": []}
        st.session_state.current = n
        st.rerun()

    st.subheader("Chế độ")
    mode = st.selectbox("Chọn chế độ", list(MODES.keys()), label_visibility="collapsed")

    st.subheader("Đính kèm")
    k = st.session_state.k
    anh_chup = st.camera_input("Chụp ảnh", key=f"cam{k}")
    anh_tai = st.file_uploader("Hoặc tải ảnh lên", type=["png", "jpg", "jpeg"], key=f"up{k}")
    giong_noi = st.audio_input("Ghi âm giọng nói", key=f"aud{k}")

    st.subheader("Lịch sử")
    for cid, conv in list(st.session_state.convs.items()):
        c1, c2 = st.columns([5, 1])
        label = ("● " if cid == st.session_state.current else "") + conv["title"]
        if c1.button(label, key=f"open{cid}", use_container_width=True):
            st.session_state.current = cid
            st.rerun()
        if c2.button("🗑", key=f"del{cid}") and len(st.session_state.convs) > 1:
            del st.session_state.convs[cid]
            st.session_state.current = list(st.session_state.convs.keys())[0]
            st.rerun()

st.title(mode)
st.markdown('<p class="sub">Trợ lý AI giúp bạn làm việc hiệu quả hơn</p>', unsafe_allow_html=True)

conv = st.session_state.convs[st.session_state.current]
for m in conv["messages"]:
    with st.chat_message(m["role"]):
        st.write(m["content"])

cau_hoi = st.chat_input("Nhập tin nhắn...")
if not cau_hoi and giong_noi:
    cau_hoi = "(tin nhắn giọng nói)"

if cau_hoi:
    anh = anh_chup or anh_tai
    parts = [types.Part(text=cau_hoi)]
    ghi_chu = []
    if anh:
        parts.append(types.Part.from_bytes(data=anh.getvalue(), mime_type=anh.type or "image/jpeg"))
        ghi_chu.append("📷 đã gửi ảnh")
    if giong_noi:
        parts.append(types.Part.from_bytes(data=giong_noi.getvalue(), mime_type="audio/wav"))
        ghi_chu.append("🎤 đã gửi giọng nói")
    hien_thi = cau_hoi + ("\n\n" + " · ".join(ghi_chu) if ghi_chu else "")

    if not conv["messages"]:
        conv["title"] = cau_hoi[:25]
    with st.chat_message("user"):
        st.write(hien_thi)

    contents = [
        types.Content(
            role="user" if m["role"] == "user" else "model",
            parts=[types.Part(text=m["content"])],
        )
        for m in conv["messages"]
    ]
    contents.append(types.Content(role="user", parts=parts))

    with st.chat_message("assistant"):
        with st.spinner("Đang suy nghĩ..."):
            res = get_client().models.generate_content(
                model="gemini-2.5-flash",
                contents=contents,
                config=types.GenerateContentConfig(system_instruction=MODES[mode]),
            )
        st.write(res.text)

    conv["messages"].append({"role": "user", "content": hien_thi})
    conv["messages"].append({"role": "assistant", "content": res.text})
    st.session_state.k += 1
    st.rerun()