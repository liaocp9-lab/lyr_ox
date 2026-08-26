from pathlib import Path

import streamlit as st

from ui import decks, profile, stats, study
from vocab.repository import SQLiteRepository
from vocab.service import StudyService

DATA_DIR = Path(__file__).resolve().parent / "data"
DATA_DIR.mkdir(exist_ok=True)

st.set_page_config(page_title="背单词", page_icon="📚", layout="centered")

service = StudyService(SQLiteRepository(str(DATA_DIR / "vocab.db")))

with st.sidebar:
    st.title("📚 背单词")
    page = st.radio("导航", ["学习", "词库", "统计", "档案"], label_visibility="collapsed")

user = st.session_state.get("user")
if user is None and page != "档案":
    st.title("📚 背单词")
    st.info("请先在「档案」页创建或选择用户。")
    st.stop()

if page == "档案":
    profile.render(service)
elif page == "词库":
    decks.render(service, user)
elif page == "学习":
    study.render(service, user)
else:
    stats.render(service, user)
