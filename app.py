import streamlit as st
from google import genai

st.set_page_config(page_title="Trợ lý quản lý thời gian", page_icon="🗓️", layout="centered")

st.markdown("""
<style>
#MainMenu, footer, header {visibility: hidden;}
.block-container {max-width: 720px; padding-top: 3rem;}
h1 {font-weight: 600; letter-spacing: -0.5px; color: #1f2937;}
.sub {color: #6b7280; margin-bottom: 1.5rem;}
</style>
""", unsafe_allow_html=True)

st.title("Trợ lý quản lý thời gian")
st.markdown('<p class="sub">Lập kế hoạch, sắp xếp ưu tiên và dùng thời gian hiệu quả hơn.</p>', unsafe_allow_html=True)

if "chat" not in st.session_state:
    client = genai.Client()
    st.session_state.chat = client.chats.create(
        model="gemini-2.5-flash",
        config={"system_instruction": "Bạn là trợ lý quản lý thời gian. Trả lời ngắn gọn, rõ ràng, thực tế bằng tiếng Việt."},
    )
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.write(m["content"])

cau_hoi = st.chat_input("Bạn cần sắp xếp việc gì hôm nay?")
if cau_hoi:
    st.session_state.messages.append({"role": "user", "content": cau_hoi})
    with st.chat_message("user"):
        st.write(cau_hoi)
    tra_loi = st.session_state.chat.send_message(cau_hoi)
    st.session_state.messages.append({"role": "assistant", "content": tra_loi.text})
    with st.chat_message("assistant"):
        st.write(tra_loi.text)
