import streamlit as st


def render(service):
    st.header("👤 用户档案")
    users = service.list_users()
    current = st.session_state.get("user")

    with st.form("create_user", clear_on_submit=True):
        name = st.text_input("新建用户名")
        if st.form_submit_button("创建用户"):
            if not name.strip():
                st.warning("用户名不能为空")
            elif any(u.name == name.strip() for u in users):
                st.warning("该用户名已存在")
            else:
                st.session_state.user = service.create_user(name.strip())
                st.rerun()

    if not users:
        st.caption("创建用户后即可开始学习。")
        return

    st.divider()
    st.subheader("切换用户")
    names = [u.name for u in users]
    idx = names.index(current.name) if current and current.name in names else 0
    pick = st.selectbox("选择用户", names, index=idx, label_visibility="collapsed")
    target = next(u for u in users if u.name == pick)

    c1, c2 = st.columns(2)
    if c1.button("使用该用户", type="primary", use_container_width=True):
        st.session_state.user = target
        st.rerun()
    confirmed = c2.checkbox("确认删除", key="confirm_del_user")
    if c2.button("删除该用户", disabled=not confirmed, use_container_width=True):
        service.delete_user(target.id)
        if current and current.id == target.id:
            st.session_state.pop("user", None)
        st.rerun()

    st.divider()
    st.subheader("学习设置")
    st.caption(f"正在编辑用户：{target.name}")
    with st.form("user_settings"):
        limit = st.number_input(
            "每日新卡上限",
            min_value=0,
            max_value=100,
            value=int(target.daily_new_limit),
            help="每轮学习最多引入多少个未学过的新词，0 表示只复习旧卡",
        )
        if st.form_submit_button("保存设置"):
            service.update_user_settings(target.id, int(limit))
            if current and current.id == target.id:
                st.session_state.user = service.get_user(target.id)
            st.success("已保存")
