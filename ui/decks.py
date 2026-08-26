import json
from pathlib import Path

import streamlit as st

SEEDS_DIR = Path(__file__).resolve().parents[1] / "data" / "seeds"


def render(service, user):
    st.header("🗂️ 词库管理")
    owned = {d.deck.name for d in service.list_decks(user.id)}

    st.subheader("内置词库")
    seeds = sorted(SEEDS_DIR.glob("*.json"))
    if not seeds:
        st.caption("未找到内置词库文件（data/seeds/*.json）")
    for f in seeds:
        c1, c2 = st.columns([3, 1])
        try:
            meta = json.loads(f.read_text(encoding="utf-8"))
            name = str(meta.get("name", f.stem))
            count = len(meta.get("cards", []))
        except Exception:
            name, count = f.stem, 0
        c1.write(f"{name}（{count} 词）")
        already = name in owned
        if c2.button(
            "已导入" if already else "导入",
            disabled=already,
            key=f"seed_{f.stem}",
            use_container_width=True,
        ):
            try:
                deck, n = service.import_deck_file(str(f))
                st.success(f"已导入「{deck.name}」，{n} 个词条。")
                st.rerun()
            except ValueError as e:
                st.error(str(e))

    st.divider()
    st.subheader("上传词库（JSON）")
    st.caption(
        '格式：{"name": ..., "description": ..., "cards": [{"word", "phonetic", "definition", "example", "tags"}]}'
    )
    uploaded = st.file_uploader("选择 JSON 文件", type=["json"])
    if uploaded is not None and st.button("导入上传的文件"):
        try:
            data = json.loads(uploaded.getvalue().decode("utf-8"))
            deck, n = service.import_deck_data(data)
            st.success(f"已导入「{deck.name}」，{n} 个词条。")
            st.rerun()
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as e:
            st.error(f"导入失败：{e}")

    st.divider()
    st.subheader("已有词库")
    infos = service.list_decks(user.id)
    if not infos:
        st.info("暂无词库。")
        return

    for info in infos:
        with st.expander(f"**{info.deck.name}** · {info.total} 词"):
            if info.deck.description:
                st.write(info.deck.description)
            m1, m2, m3 = st.columns(3)
            m1.metric("总词数", info.total)
            m2.metric("已学", info.learned)
            m3.metric("待复习", info.due)
            cards = service.list_cards(info.deck.id)
            st.dataframe(
                [
                    {"单词": c.word, "音标": c.phonetic, "释义": c.definition, "例句": c.example}
                    for c in cards
                ],
                use_container_width=True,
                hide_index=True,
            )
            confirmed = st.checkbox("确认删除", key=f"del_confirm_{info.deck.id}")
            if st.button("删除词库", disabled=not confirmed, key=f"del_btn_{info.deck.id}"):
                service.delete_deck(info.deck.id)
                st.rerun()
