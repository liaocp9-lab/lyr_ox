import time

import streamlit as st
from streamlit.components.v1 import html as component_html

RATING_BUTTONS = [("😵 忘记", 0), ("🤔 困难", 1), ("🙂 良好", 2), ("😎 简单", 3)]
SESSION_SIZE = 20
DEFAULT_NEW_LIMIT = 5
SESSION_KEYS = ("session_deck_id", "queue", "pos", "answered", "revealed", "shown_at")

KEYBIND_JS = """
<script>
(() => {
  const doc = window.parent.document;
  if (doc.__vocabKeybindBound) return;
  doc.__vocabKeybindBound = true;
  doc.addEventListener('keydown', (e) => {
    const t = e.target;
    if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable)) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const findBtn = (txt) => [...doc.querySelectorAll('button')].find(b => b.innerText.includes(txt));
    let btn = null;
    if (e.code === 'Space') {
      e.preventDefault();
      btn = findBtn('显示答案') || findBtn('良好');
    } else if (!e.shiftKey && ['1', '2', '3', '4'].includes(e.key)) {
      const map = {'1': '忘记', '2': '困难', '3': '良好', '4': '简单'};
      btn = findBtn(map[e.key]);
    }
    if (btn) { e.preventDefault(); btn.click(); }
  });
})();
</script>
"""


def _inject_keybinds():
    component_html(KEYBIND_JS, height=0)


def _reset_session(ss):
    for k in SESSION_KEYS:
        ss.pop(k, None)


def render(service, user):
    st.header("📖 学习")
    decks = service.list_decks(user.id)
    if not decks:
        st.info("还没有词库，先去「词库」页导入一个吧。")
        return

    new_limit = getattr(user, "daily_new_limit", DEFAULT_NEW_LIMIT)
    choice = st.selectbox("选择词库", decks, format_func=lambda d: d.deck.name)
    st.caption(
        f"共 {choice.total} 词 · 已学 {choice.learned} · 待复习 {choice.due} · 每轮新词上限 {new_limit}"
    )

    ss = st.session_state
    active = ss.get("session_deck_id") == choice.deck.id and ss.get("queue") is not None

    c1, c2 = st.columns(2)
    if c1.button("开始学习", type="primary", disabled=active, use_container_width=True):
        ss.queue = service.start_session(user.id, choice.deck.id, SESSION_SIZE, new_limit)
        ss.session_deck_id = choice.deck.id
        ss.pos = 0
        ss.answered = 0
        ss.revealed = False
        ss.shown_at = None
        st.rerun()
    if c2.button("结束本轮", disabled=not active, use_container_width=True):
        _reset_session(ss)
        st.rerun()

    queue = ss.get("queue")
    if queue is None:
        return

    total = len(queue)
    pos = ss["pos"]

    if total == 0:
        st.success("当前没有到期卡片，也没有可用新词，稍后再来～")
        return

    st.progress(pos / total, text=f"{pos} / {total}")

    if pos >= total:
        st.success(f"🎉 本轮完成，共作答 {ss['answered']} 张卡片。")
        if st.button("再来一轮"):
            _reset_session(ss)
            st.rerun()
        return

    _inject_keybinds()

    item = queue[pos]
    card = item.card

    if not ss["revealed"]:
        st.markdown(f"## {card.word}")
        if card.phonetic:
            st.caption(card.phonetic)
        st.caption("空格：翻面 · 翻面后空格=良好，1~4=评分")
        if st.button("显示答案", type="primary"):
            ss.revealed = True
            ss.shown_at = time.time()
            st.rerun()
        return

    st.subheader(card.word)
    if card.phonetic:
        st.caption(card.phonetic)
    st.divider()
    st.markdown(card.definition or "_（无释义）_")
    if card.example:
        st.info(card.example)
    if card.tags:
        st.write(" ".join(f"`{t}`" for t in card.tags))

    cols = st.columns(4)
    for col, (label, rating) in zip(cols, RATING_BUTTONS, strict=True):
        if col.button(label, use_container_width=True):
            spent_ms = int((time.time() - (ss.get("shown_at") or time.time())) * 1000)
            service.submit_answer(user.id, card.id, rating, spent_ms)
            ss.answered += 1
            ss.pos += 1
            ss.revealed = False
            st.rerun()
