import streamlit as st
import requests
import os

API_URL = st.secrets.get("API_URL")
API_KEY = st.secrets.get("APP_API_KEY")

# Общий заголовок для всех запросов
HEADERS = {"x-api-key": API_KEY}

st.set_page_config(
    page_title="Python Doc Agent",
    page_icon="🐍",
    layout="centered"
)

st.markdown("""
<style>
.source-chip {
    display: inline-block;
    font-size: 11px;
    padding: 2px 8px;
    border-radius: 6px;
    background: #e8f0fe;
    color: #1a56db;
    margin: 2px 0;
    text-decoration: none;
}
</style>
""", unsafe_allow_html=True)

# --- Sidebar ---
with st.sidebar:
    st.markdown("### 🐍 Python Doc Agent")
    st.caption("Отвечаю по официальной документации Python")
    st.divider()

    st.markdown("**Статус**")
    st.success("Готов к работе")
    st.divider()

    if st.button("🗑 Очистить чат", use_container_width=True):
        st.session_state.messages = []
        st.session_state.summary = ""
        st.rerun()

    st.divider()
    if st.session_state.get("summary"):
        with st.expander("Сжатая история"):
            st.caption(st.session_state.summary)

# --- Session state ---
if "messages" not in st.session_state:
    st.session_state.messages = []
if "summary" not in st.session_state:
    st.session_state.summary = ""

# --- Заголовок ---
st.markdown("## Python Doc Agent")
st.caption("Задавай вопросы — найду ответ в официальной документации")

# --- История ---
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant" and msg.get("sources"):
            for src in msg["sources"]:
                st.markdown(
                    f'<a class="source-chip" href="{src}" target="_blank">🔗 {src}</a>',
                    unsafe_allow_html=True
                )

# --- Ввод ---
if question := st.chat_input("Задай вопрос по Python..."):
    st.session_state.messages.append({
        "role": "user",
        "content": question
    })
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Ищу в документации..."):
            try:
                response = requests.post(
                    f"{API_URL}/api/ask",
                    json={
                        "question": question,
                        "history": [
                            {"role": m["role"], "content": m["content"]}
                            for m in st.session_state.messages[:-1]
                        ],
                        "summary": st.session_state.summary
                    },
                    headers=HEADERS
                )

                if response.status_code == 200:
                    data = response.json()
                    answer = data["answer"]
                    sources = data.get("sources", [])
                    contexts = data.get("contexts", [])
                    answer_source = data.get("answer_source", "general")

                    st.markdown(answer)

                    # Откуда ответ
                    if answer_source == "documentation":
                        st.success("Ответ из документации docs.python.org")
                    else:
                        st.info("Ответ из общих знаний модели")

                    # Источники и фрагменты
                    if sources:
                        with st.expander("Источники и фрагменты"):
                            for i, (src, ctx) in enumerate(zip(sources, contexts)):
                                st.markdown(f"**Источник {i+1}:** [{src}]({src})")
                                st.caption(ctx[:300] + "..." if len(ctx) > 300 else ctx)
                                st.divider()

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": answer,
                        "sources": sources,
                        "contexts": contexts,
                        "answer_source": answer_source,
                        "question": question  # сохраняем для RAGAS
                    })

                    st.session_state.summary = data.get("summary", "")
                else:
                    error = response.json().get("detail", "Неизвестная ошибка")
                    st.error(f"Ошибка: {error}")

            except Exception as e:
                st.error(f"Не удалось подключиться к серверу")


last_msg = st.session_state.messages[-1] if st.session_state.messages else None

if last_msg and last_msg["role"] == "assistant" and last_msg.get("contexts"):
    if st.button("Оценить качество ответа", use_container_width=True):
        with st.spinner("RAGAS оценивает..."):
            try:
                eval_response = requests.post(
                    f"{API_URL}/api/evaluate",
                    json={
                        "question": last_msg["question"],
                        "answer": last_msg["content"],
                        "contexts": last_msg["contexts"]
                    },
                    headers=HEADERS
                )
                if eval_response.status_code == 200:
                    scores = eval_response.json()
                    st.markdown("**Оценка RAGAS**")
                    col1, col2, col3 = st.columns(3)

                    def score_color(val):
                        if val >= 0.7:
                            return "🟢"
                        elif val >= 0.4:
                            return "🟡"
                        return "🔴"

                    col1.metric(
                        f"{score_color(scores['faithfulness'])} Faithfulness",
                        scores["faithfulness"],
                        help="Не галлюцинирует ли модель"
                    )
                    col2.metric(
                        f"{score_color(scores['answer_relevancy'])} Relevancy",
                        scores["answer_relevancy"],
                        help="Отвечает ли на вопрос"
                    )
                    col3.metric(
                        f"{score_color(scores['context_precision'])} Precision",
                        scores["context_precision"],
                        help="Релевантен ли найденный контекст"
                    )
                else:
                    st.error(eval_response.json().get("detail", "Ошибка оценки"))
            except Exception:
                st.error("Не удалось подключиться к серверу")

#streamlit run streamlit_app.py