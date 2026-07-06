import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st

from app.responder import answer

st.set_page_config(page_title="Katılım Bankacılığı Chatbot", page_icon="💬", layout="centered")

st.title("💬 Katılım Bankacılığı Kampanya Chatbot'u")
st.caption("Yerel LLM (Qwen2.5-7B, Ollama) ile çalışır — hiçbir veri dışarı çıkmaz. Sorular gerçek kampanya verisinden yanıtlanır.")

with st.expander("Örnek sorular"):
    st.markdown(
        "- Kuveyt Türk'ün taşıt finansmanı kâr payı oranı ne?\n"
        "- Ziraat Katılım mı daha avantajlı, Kuveyt Türk mü, kart kampanyalarında?\n"
        "- Albaraka'nın ihtiyaç finansmanı kampanyaları neler?\n"
        "- Vakıf Katılım'ın yatırım ürünü kampanyaları neler?"
    )

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Bankalar veya kampanyalar hakkında bir soru sorun..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Düşünüyorum..."):
            try:
                cevap = answer(prompt)
            except Exception as e:
                cevap = f"Bir hata oluştu: {e}"
        st.markdown(cevap)
    st.session_state.messages.append({"role": "assistant", "content": cevap})
