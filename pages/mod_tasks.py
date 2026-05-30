"""
TaskFlow Pro - Task Management (Moderator)
Full CRUD for tasks: create, edit, assign, delete, comment.
"""

import streamlit as st
import pandas as pd
from datetime import date, timedelta
from services.task_service import (create_task, update_task, delete_task,
                                   get_tasks, get_task, add_comment, get_comments)
from auth.auth_manager import get_all_users, log_activity
from database.db_init import get_connection
from utils.ui_helpers import status_badge, priority_badge, deadline_chip


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_agents():
    return [u for u in get_all_users() if u["role"] == "agent" and u["is_active"]]


def _get_departments():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM departments WHERE is_active=1").fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Main render ───────────────────────────────────────────────────────────────

def render_task_management():
    user_id = st.session_state["user_id"]

    tab_list, tab_create = st.tabs(["📋 All Tasks", "➕ Create Task"])

    # ══════════════════════════════════════════════════════════════
    # TAB 1 – Task List
    # ══════════════════════════════════════════════════════════════
    with tab_list:
        # Filters
        with st.expander("🔍 Filters", expanded=True):
            fc1, fc2, fc3, fc4, fc5 = st.columns(5)
            agents = _get_agents()
            agent_map = {0: "All Agents"} | {a["id"]: a["full_name"] for a in agents}

            with fc1: filter_agent  = st.selectbox("Agent",    list(agent_map.keys()),
                                                    format_func=lambda x: agent_map[x])
            with fc2: filter_status = st.selectbox("Status",
                                                    ["All","Pending","In Progress","Completed","Rejected","On Hold"])
            with fc3: filter_prio   = st.selectbox("Priority", ["All","Low","Medium","High","Critical"])
            with fc4: filter_from   = st.date_input("From", value=date.today()-timedelta(days=30))
            with fc5: filter_to     = st.date_input("To",   value=date.today())
            search = st.text_input("🔎 Search by title / description")

        tasks = get_tasks(
            assigned_to=filter_agent if filter_agent else None,
            status=filter_status, priority=filter_prio,
            date_from=filter_from, date_to=filter_to,
            search=search or None,
        )

        st.markdown(f"**{len(tasks)} task(s) found**")

        if not tasks:
            st.info("No tasks match the current filters.")
            return

        # Table header
        hdr = st.columns([1, 4, 3, 2, 2, 2, 2])
        for col, label in zip(hdr, ["ID", "Title", "Agent", "Status", "Priority", "Deadline", "Action"]):
            col.markdown(f"**{label}**")
        st.markdown("---")

        for t in tasks:
            cols = st.columns([1, 4, 3, 2, 2, 2, 2])
            cols[0].markdown(f"`#{t['id']}`")
            cols[1].markdown(t["title"])
            cols[2].markdown(t["agent_name"] or "—")
            cols[3].markdown(status_badge(t["status"]), unsafe_allow_html=True)
            cols[4].markdown(priority_badge(t["priority"]), unsafe_allow_html=True)
            cols[5].markdown(deadline_chip(t["deadline"]), unsafe_allow_html=True)

            with cols[6]:
                if st.button("✏️", key=f"edit_{t['id']}", help="Edit"):
                    st.session_state["edit_task_id"] = t["id"]
                    st.rerun()

        # ── Edit Task Dialog ─────────────────────────────────────
        if "edit_task_id" in st.session_state:
            _render_edit_task(st.session_state["edit_task_id"], agents, user_id)

    # ══════════════════════════════════════════════════════════════
    # TAB 2 – Create Task
    # ══════════════════════════════════════════════════════════════
    with tab_create:
        _render_create_task(user_id)


def _render_create_task(user_id):
    agents = _get_agents()
    depts  = _get_departments()

    st.subheader("Create New Task")
    with st.form("create_task_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        with c1:
            title       = st.text_input("Title *", placeholder="Task title")
            agent_id    = st.selectbox("Assign To *", [a["id"] for a in agents],
                                       format_func=lambda x: next(a["full_name"] for a in agents if a["id"]==x))
            priority    = st.selectbox("Priority", ["Medium","Low","High","Critical"])
            deadline    = st.date_input("Deadline", value=date.today()+timedelta(days=7))
        with c2:
            description     = st.text_area("Description", height=120)
            dept_id         = st.selectbox("Department", [d["id"] for d in depts],
                                           format_func=lambda x: next(d["name"] for d in depts if d["id"]==x))
            estimated_hours = st.number_input("Estimated Hours", min_value=0.5, step=0.5, value=4.0)
            tags            = st.text_input("Tags (comma-separated)", placeholder="bug, urgent, backend")

        internal_notes = st.text_area("Internal Notes (not visible to agent)")

        submitted = st.form_submit_button("🚀 Create Task", use_container_width=True)
        if submitted:
            if not title:
                st.error("Title is required.")
            elif not agents:
                st.error("No agents available.")
            else:
                tid = create_task(
                    title=title, description=description,
                    assigned_to=agent_id, assigned_by=user_id,
                    priority=priority, deadline=str(deadline),
                    department_id=dept_id,
                    estimated_hours=estimated_hours,
                    tags=tags, internal_notes=internal_notes
                )
                st.success(f"✅ Task #{tid} created and assigned!")


def _render_edit_task(task_id, agents, user_id):
    task = get_task(task_id)
    if not task:
        return

    with st.expander(f"✏️ Editing Task #{task_id}: {task['title']}", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            new_title  = st.text_input("Title",    value=task["title"],    key="et_title")
            new_status = st.selectbox("Status",
                ["Pending","In Progress","Completed","Rejected","On Hold"],
                index=["Pending","In Progress","Completed","Rejected","On Hold"].index(task["status"]),
                key="et_status")
            new_prio   = st.selectbox("Priority",
                ["Low","Medium","High","Critical"],
                index=["Low","Medium","High","Critical"].index(task["priority"]),
                key="et_prio")
            new_agent  = st.selectbox("Assign To",
                [a["id"] for a in agents],
                index=next((i for i, a in enumerate(agents) if a["id"]==task["assigned_to"]), 0),
                format_func=lambda x: next((a["full_name"] for a in agents if a["id"]==x), "—"),
                key="et_agent")
        with col2:
            new_desc    = st.text_area("Description", value=task["description"] or "", key="et_desc", height=120)
            new_deadline = st.date_input("Deadline",
                value=pd.to_datetime(task["deadline"]).date() if task["deadline"] else date.today(),
                key="et_deadline")
            new_notes   = st.text_area("Internal Notes", value=task["internal_notes"] or "", key="et_notes")

        col_save, col_del, col_cancel = st.columns([2,1,1])
        with col_save:
            if st.button("💾 Save Changes", key="et_save", use_container_width=True):
                update_task(task_id, user_id,
                    title=new_title, status=new_status, priority=new_prio,
                    assigned_to=new_agent, description=new_desc,
                    deadline=str(new_deadline), internal_notes=new_notes)
                del st.session_state["edit_task_id"]
                st.success("Task updated!"); st.rerun()
        with col_del:
            if st.button("🗑️ Delete", key="et_del", type="secondary"):
                delete_task(task_id, user_id)
                del st.session_state["edit_task_id"]
                st.success("Task deleted."); st.rerun()
        with col_cancel:
            if st.button("✖ Cancel", key="et_cancel"):
                del st.session_state["edit_task_id"]; st.rerun()

        # Comments section
        st.markdown("---")
        st.markdown("**💬 Comments**")
        comments = get_comments(task_id, include_internal=True)
        for c in comments:
            icon = "🔒" if c["is_internal"] else "💬"
            clr  = "#64748B" if c["is_internal"] else "#CBD5E1"
            st.markdown(f"""
            <div style="background:#1E293B;border-radius:8px;padding:.6rem .9rem;margin:.3rem 0;border-left:3px solid {'#8B5CF6' if c['is_internal'] else '#3B82F6'}">
                <span style="color:{clr};font-size:.8rem">{icon} <b>{c['full_name']}</b> · {c['created_at'][:16]}</span><br>
                <span style="color:#F1F5F9">{c['comment']}</span>
            </div>""", unsafe_allow_html=True)

        with st.form(f"comment_form_{task_id}"):
            new_comment = st.text_area("Add comment", key=f"nc_{task_id}")
            is_internal = st.checkbox("Internal note (not visible to agent)")
            if st.form_submit_button("Post"):
                if new_comment.strip():
                    add_comment(task_id, user_id, new_comment, is_internal)
                    st.rerun()
