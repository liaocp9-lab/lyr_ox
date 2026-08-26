import streamlit as st

from vocab.exporter import review_logs_csv


def render(service, user):
    st.header("📊 统计复盘")
    s = service.get_stats(user.id)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("累计复习", s["total_reviews"])
    m2.metric("今日复习", s["today_reviews"])
    m3.metric("记住率", f"{s['retention']:.0%}" if s["retention"] is not None else "—")
    m4.metric("待复习", s["due_total"])

    st.subheader("近 14 天复习量")
    st.bar_chart(s["daily"])

    st.subheader("各词库进度")
    if s["decks"]:
        st.dataframe(
            [
                {"词库": i.deck.name, "总词数": i.total, "已学": i.learned, "待复习": i.due}
                for i in s["decks"]
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.caption("暂无数据")

    csv_bytes = review_logs_csv(service.repo, user.id).encode("utf-8-sig")
    st.download_button(
        "导出学习记录 CSV",
        data=csv_bytes,
        file_name=f"review_logs_{user.name}.csv",
        mime="text/csv",
    )
