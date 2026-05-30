"""
TaskFlow Pro - Agent Management + Announcements (Moderator)
Create agents, reset passwords, toggle status, post announcements.
"""

import streamlit as st
import pandas as pd
from database.db_init import get_connection
from auth.auth_manager import (get_all_users, create_user, toggle_user_status,
                                reset_user_password, log_activity)
from services.task_service import create_announcement, get_announcements
from datetime import date, timedelta


def _get_departments():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM departments WHERE is_active=1").fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ══════════════════════════════════════════════════════════════════════════════
# AGENT MANAGEMENT
# ══════════════════════════════════════════════════════════════════════════════

def render_agent_management():
    actor_id = st.session_state["user_id"]
    depts    = _get_departments()

    tab_list, tab_create, tab_monitor = st.tabs(
        ["👥 All Users", "➕ Create User", "📊 Monitor Sessions"]
    )

    # ── User List ─────────────────────────────────────────────────
    with tab_list:
        users = get_all_users()
        st.markdown(f"**{len(users)} user(s)**")

        for u in users:
            with st.expander(
                f"{'🔴' if not u['is_active'] else '🟢'} "
                f"{u['full_name']} ({u['username']}) — {u['role'].upper()}"
            ):
                c1, c2, c3 = st.columns(3)
                c1.markdown(f"**Email:** {u['email']}")
                c2.markdown(f"**Dept:** {u['dept_name'] or '—'}")
                c3.markdown(f"**Last Login:** {str(u['last_login'] or '—')[:16]}")

                col_tog, col_rst, _ = st.columns([1,1,2])
                with col_tog:
                    lbl = "🔴 Deactivate" if u["is_active"] else "🟢 Activate"
                    if st.button(lbl, key=f"tog_{u['id']}"):
                        toggle_user_status(u["id"], actor_id)
                        st.rerun()
                with col_rst:
                    if st.button("🔑 Reset PW", key=f"rst_{u['id']}"):
                        st.session_state[f"show_reset_{u['id']}"] = True

                if st.session_state.get(f"show_reset_{u['id']}"):
                    with st.form(f"reset_pw_{u['id']}"):
                        new_pw  = st.text_input("New password", type="password")
                        conf_pw = st.text_input("Confirm password", type="password")
                        if st.form_submit_button("Set Password"):
                            if new_pw != conf_pw:
                                st.error("Passwords don't match.")
                            elif len(new_pw) < 6:
                                st.error("Minimum 6 characters.")
                            else:
                                reset_user_password(u["id"], new_pw, actor_id)
                                del st.session_state[f"show_reset_{u['id']}"]
                                st.success("Password updated.")
                                st.rerun()

    # ── Create User ───────────────────────────────────────────────
    with tab_create:
        st.subheader("Create New User")
        with st.form("create_user_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                username  = st.text_input("Username *")
                email     = st.text_input("Email *")
                full_name = st.text_input("Full Name *")
            with c2:
                role      = st.selectbox("Role", ["agent","moderator"])
                dept_id   = st.selectbox("Department",
                                         [d["id"] for d in depts],
                                         format_func=lambda x: next(d["name"] for d in depts if d["id"]==x))
                password  = st.text_input("Password *", type="password")
                conf_pw   = st.text_input("Confirm Password *", type="password")

            if st.form_submit_button("✅ Create User", use_container_width=True):
                if not all([username, email, full_name, password]):
                    st.error("All fields are required.")
                elif password != conf_pw:
                    st.error("Passwords don't match.")
                elif len(password) < 6:
                    st.error("Password must be at least 6 characters.")
                else:
                    ok, msg = create_user(username, email, password, full_name,
                                          role, dept_id, actor_id)
                    if ok:
                        st.success(f"✅ {msg}")
                    else:
                        st.error(f"❌ {msg}")

    # ── Session Monitor ───────────────────────────────────────────
    with tab_monitor:
        st.subheader("📊 Session Activity Monitor")
        conn = get_connection()
        rows = conn.execute("""
            SELECT s.*, u.full_name, u.role
            FROM session_logs s
            JOIN users u ON s.user_id=u.id
            ORDER BY s.login_at DESC LIMIT 100
        """).fetchall()
        conn.close()

        if rows:
            df = pd.DataFrame([dict(r) for r in rows])
            df["duration"] = df.apply(
                lambda r: "Active" if not r["logout_at"]
                else f"{round((pd.to_datetime(r['logout_at'])-pd.to_datetime(r['login_at'])).seconds/60,1)} min",
                axis=1
            )
            st.dataframe(
                df[["full_name","role","login_at","logout_at","duration"]].rename(columns={
                    "full_name":"User","role":"Role","login_at":"Login","logout_at":"Logout","duration":"Duration"
                }),
                use_container_width=True, hide_index=True
            )
        else:
            st.info("No session data yet.")


# ══════════════════════════════════════════════════════════════════════════════
# ANNOUNCEMENTS
# ══════════════════════════════════════════════════════════════════════════════

def render_announcements():
    actor_id = st.session_state["user_id"]
    tab_view, tab_post = st.tabs(["📢 View Announcements", "✏️ Post Announcement"])

    with tab_view:
        items = get_announcements("all")
        if not items:
            st.info("No announcements yet.")
        for a in items:
            color_map = {"info":"#3B82F6","warning":"#F59E0B","success":"#10B981","urgent":"#EF4444"}
            color = color_map.get(a["type"], "#3B82F6")
            icon  = {"info":"ℹ️","warning":"⚠️","success":"✅","urgent":"🚨"}.get(a["type"],"📢")
            st.markdown(f"""
            <div style="background:#1E293B;border-left:4px solid {color};
                        border-radius:10px;padding:1rem 1.2rem;margin:.6rem 0">
                <div style="color:{color};font-weight:700;font-size:.9rem">{icon} {a['title']}</div>
                <div style="color:#CBD5E1;margin-top:.4rem">{a['body']}</div>
                <div style="color:#64748B;font-size:.72rem;margin-top:.5rem">
                    By {a.get('author','—')} · {a['created_at'][:16]}
                    {f"· Expires {a['expires_at'][:10]}" if a['expires_at'] else ''}
                </div>
            </div>""", unsafe_allow_html=True)

    with tab_post:
        st.subheader("Post New Announcement")
        with st.form("ann_form", clear_on_submit=True):
            title       = st.text_input("Title *")
            body        = st.text_area("Message *", height=120)
            col1, col2, col3 = st.columns(3)
            with col1: atype  = st.selectbox("Type", ["info","warning","success","urgent"])
            with col2: target = st.selectbox("Target", ["all","agent","moderator"])
            with col3:
                use_expiry = st.checkbox("Set expiry date")
                expires_at = st.date_input("Expires", value=date.today()+timedelta(days=7)) if use_expiry else None

            if st.form_submit_button("📢 Post Announcement", use_container_width=True):
                if not title or not body:
                    st.error("Title and message are required.")
                else:
                    create_announcement(title, body, atype, actor_id, target,
                                        str(expires_at) if expires_at else None)
                    st.success("✅ Announcement posted!")
                    st.rerun()
