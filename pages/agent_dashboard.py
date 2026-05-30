"""
TaskFlow Pro - Agent Dashboard
My tasks, status updates, comments, profile, notifications.
"""

import streamlit as st
import pandas as pd
from datetime import date, timedelta
from services.task_service import (get_tasks, update_task, add_comment,
                                   get_comments, get_notifications,
                                   mark_notifications_read, get_task_stats,
                                   get_announcements)
from auth.auth_manager import log_activity, check_password, hash_password
from database.db_init import get_connection
from utils.ui_helpers import (kpi_card, status_badge, priority_badge,
                               deadline_chip, donut_chart, STATUS_COLORS)


# ══════════════════════════════════════════════════════════════════════════════
# MY TASKS
# ══════════════════════════════════════════════════════════════════════════════

def render_my_tasks():
    user_id = st.session_state["user_id"]

    # Stats strip
    stats = get_task_stats(assigned_to=user_id)
    c1,c2,c3,c4,c5 = st.columns(5)
    with c1: kpi_card("Total",      sum(stats.values()),  icon="📋", color="#3B82F6")
    with c2: kpi_card("Pending",    stats["Pending"],     icon="⏳", color="#F59E0B")
    with c3: kpi_card("In Progress",stats["In Progress"], icon="🔄", color="#3B82F6")
    with c4: kpi_card("Completed",  stats["Completed"],   icon="✅", color="#10B981")
    with c5: kpi_card("On Hold",    stats["On Hold"],     icon="⏸️", color="#8B5CF6")

    st.markdown("<br>", unsafe_allow_html=True)

    # Filters
    col1, col2, col3 = st.columns(3)
    with col1: f_status   = st.selectbox("Status", ["All","Pending","In Progress","Completed","Rejected","On Hold"])
    with col2: f_priority = st.selectbox("Priority", ["All","Low","Medium","High","Critical"])
    with col3: f_search   = st.text_input("🔎 Search")

    tasks = get_tasks(assigned_to=user_id, status=f_status, priority=f_priority,
                      search=f_search or None)

    if not tasks:
        st.info("No tasks found.")
        return

    for t in tasks:
        with st.expander(
            f"{STATUS_COLORS.get(t['status'],'') and ''}"
            f"#{t['id']} · {t['title']} "
            f"| {t['status']} | {t['priority']} "
            f"| Deadline: {t['deadline'] or '—'}"
        ):
            col_l, col_r = st.columns([3, 1])

            with col_l:
                st.markdown(f"**Description:** {t['description'] or '—'}")
                st.markdown(
                    f"{status_badge(t['status'])} {priority_badge(t['priority'])} "
                    f"{deadline_chip(t['deadline'])}",
                    unsafe_allow_html=True
                )
                if t["tags"]:
                    st.markdown(f"🏷️ **Tags:** `{t['tags']}`")

            with col_r:
                # Status update
                new_status = st.selectbox(
                    "Update Status",
                    ["Pending","In Progress","Completed","On Hold"],
                    index=["Pending","In Progress","Completed","On Hold"].index(
                        t["status"] if t["status"] in ["Pending","In Progress","Completed","On Hold"] else "Pending"
                    ),
                    key=f"st_{t['id']}"
                )
                if t["status"] != "Rejected":  # agents can't self-reject
                    if st.button("💾 Update", key=f"upd_{t['id']}", use_container_width=True):
                        update_task(t["id"], user_id, status=new_status)
                        st.success("Updated!"); st.rerun()

                # Actual hours
                actual_h = st.number_input("Actual Hours Spent",
                                            min_value=0.0, step=0.5,
                                            value=float(t["actual_hours"] or 0),
                                            key=f"ah_{t['id']}")
                if st.button("Log Hours", key=f"lh_{t['id']}", use_container_width=True):
                    update_task(t["id"], user_id, actual_hours=actual_h)
                    st.success("Hours logged!")

            # Comments
            comments = get_comments(t["id"], include_internal=False)
            if comments:
                st.markdown("**💬 Comments**")
                for c in comments:
                    st.markdown(f"""
                    <div style="background:#1E293B;border-radius:8px;padding:.5rem .8rem;
                                margin:.25rem 0;border-left:3px solid #3B82F6">
                        <span style="color:#94A3B8;font-size:.75rem"><b>{c['full_name']}</b> · {c['created_at'][:16]}</span><br>
                        <span style="color:#F1F5F9">{c['comment']}</span>
                    </div>""", unsafe_allow_html=True)

            with st.form(f"agent_comment_{t['id']}", clear_on_submit=True):
                txt = st.text_area("Add comment", key=f"act_{t['id']}")
                if st.form_submit_button("Post"):
                    if txt.strip():
                        add_comment(t["id"], user_id, txt, is_internal=False)
                        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# TODAY'S WORK
# ══════════════════════════════════════════════════════════════════════════════

def render_daily_work():
    user_id = st.session_state["user_id"]
    today   = date.today()

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("#### 📅 Today's Due Tasks")
        tasks_today = [t for t in get_tasks(assigned_to=user_id)
                       if t["deadline"] and str(t["deadline"])[:10] == str(today)]
        if tasks_today:
            for t in tasks_today:
                st.markdown(
                    f"- **#{t['id']}** {t['title']} "
                    f"{priority_badge(t['priority'])} {status_badge(t['status'])}",
                    unsafe_allow_html=True
                )
        else:
            st.info("Nothing due today! 🎉")

    with col2:
        st.markdown("#### ⏰ Upcoming (next 7 days)")
        upcoming = [
            t for t in get_tasks(assigned_to=user_id)
            if t["deadline"]
            and today < pd.to_datetime(t["deadline"]).date() <= today + timedelta(days=7)
            and t["status"] not in ("Completed","Rejected")
        ]
        if upcoming:
            for t in upcoming:
                st.markdown(
                    f"- **#{t['id']}** {t['title']} — *{t['deadline'][:10]}* "
                    f"{priority_badge(t['priority'])}",
                    unsafe_allow_html=True
                )
        else:
            st.info("No upcoming deadlines in 7 days.")

    # Announcements for agents
    st.markdown("---")
    st.markdown("#### 📢 Announcements")
    items = get_announcements("agent")
    if not items:
        st.info("No announcements.")
    for a in items:
        color_map = {"info":"#3B82F6","warning":"#F59E0B","success":"#10B981","urgent":"#EF4444"}
        color = color_map.get(a["type"],"#3B82F6")
        st.markdown(f"""
        <div style="background:#1E293B;border-left:4px solid {color};
                    border-radius:10px;padding:.8rem 1rem;margin:.4rem 0">
            <b style="color:{color}">{a['title']}</b><br>
            <span style="color:#CBD5E1">{a['body']}</span>
            <div style="color:#64748B;font-size:.7rem;margin-top:.3rem">{a['created_at'][:16]}</div>
        </div>""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# NOTIFICATIONS
# ══════════════════════════════════════════════════════════════════════════════

def render_notifications():
    user_id = st.session_state["user_id"]
    notifs  = get_notifications(user_id)

    col1, col2 = st.columns([3, 1])
    col1.markdown(f"#### 🔔 Notifications ({len([n for n in notifs if not n['is_read']])} unread)")
    if col2.button("Mark all read"):
        mark_notifications_read(user_id)
        st.rerun()

    if not notifs:
        st.info("No notifications.")
        return

    for n in notifs:
        bg   = "#1E293B" if n["is_read"] else "#172554"
        bdr  = "#1E293B" if n["is_read"] else "#3B82F6"
        dot  = "" if n["is_read"] else "🔵 "
        st.markdown(f"""
        <div style="background:{bg};border-left:3px solid {bdr};
                    border-radius:8px;padding:.6rem .9rem;margin:.3rem 0">
            <b style="color:#F1F5F9">{dot}{n['title']}</b><br>
            <span style="color:#CBD5E1;font-size:.85rem">{n['message']}</span>
            <div style="color:#64748B;font-size:.7rem">{n['created_at'][:16]}</div>
        </div>""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# PROFILE
# ══════════════════════════════════════════════════════════════════════════════

def render_agent_profile():
    user_id = st.session_state["user_id"]
    conn    = get_connection()
    user    = dict(conn.execute(
        "SELECT u.*, d.name as dept_name FROM users u LEFT JOIN departments d ON u.department_id=d.id WHERE u.id=?",
        (user_id,)
    ).fetchone())
    conn.close()

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("#### 👤 Profile Info")
        st.markdown(f"**Full Name:** {user['full_name']}")
        st.markdown(f"**Username:** {user['username']}")
        st.markdown(f"**Email:** {user['email']}")
        st.markdown(f"**Department:** {user['dept_name'] or '—'}")
        st.markdown(f"**Role:** {user['role'].upper()}")
        st.markdown(f"**Last Login:** {str(user['last_login'] or '—')[:16]}")

        st.markdown("---")
        st.markdown("#### ✏️ Update Phone")
        with st.form("update_phone"):
            new_phone = st.text_input("Phone", value=user["phone"] or "")
            if st.form_submit_button("Update"):
                conn = get_connection()
                conn.execute("UPDATE users SET phone=? WHERE id=?", (new_phone, user_id))
                conn.commit(); conn.close()
                st.success("Phone updated!")

    with col2:
        st.markdown("#### 🔑 Change Password")
        with st.form("change_pw"):
            old_pw  = st.text_input("Current Password", type="password")
            new_pw  = st.text_input("New Password", type="password")
            conf_pw = st.text_input("Confirm New Password", type="password")
            if st.form_submit_button("Change Password"):
                if not check_password(old_pw, user["password_hash"]):
                    st.error("Current password is incorrect.")
                elif new_pw != conf_pw:
                    st.error("New passwords don't match.")
                elif len(new_pw) < 6:
                    st.error("Minimum 6 characters.")
                else:
                    conn = get_connection()
                    conn.execute("UPDATE users SET password_hash=? WHERE id=?",
                                 (hash_password(new_pw), user_id))
                    conn.commit(); conn.close()
                    log_activity(user_id, "CHANGE_PASSWORD", "user", user_id, "Self password change")
                    st.success("✅ Password changed successfully!")

        st.markdown("---")
        st.markdown("#### 📜 My Activity")
        conn = get_connection()
        rows = conn.execute("""
            SELECT action, entity_type, details, created_at
            FROM activity_logs WHERE user_id=?
            ORDER BY created_at DESC LIMIT 20
        """, (user_id,)).fetchall()
        conn.close()
        if rows:
            df = pd.DataFrame([dict(r) for r in rows])
            st.dataframe(df.rename(columns={
                "action":"Action","entity_type":"Type","details":"Details","created_at":"Time"
            }), use_container_width=True, hide_index=True)

import pandas as pd  # needed for date comparison
