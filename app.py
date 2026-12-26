import streamlit as st
from google import genai

st.title("Chatbot của Huy")

if "chat" not in st.session_state:
    client = genai.Client()
    st.session_state.chat = client.chats.create(model="gemini-2.5-flash")
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.write(m["content"])

cau_hoi = st.chat_input("Nhập câu hỏi...")
if cau_hoi:
    st.session_state.messages.append({"role": "user", "content": cau_hoi})
    with st.chat_message("user"):
        st.write(cau_hoi)
    tra_loi = st.session_state.chat.send_message(cau_hoi)
    st.session_state.messages.append({"role": "assistant", "content": tra_loi.text})
    with st.chat_message("assistant"):
        st.write(tra_loi.text)