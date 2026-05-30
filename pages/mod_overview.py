"""
TaskFlow Pro - Moderator Dashboard
Overview panel with KPIs, charts, agent performance, and recent activity.
"""

import streamlit as st
import pandas as pd
from utils.ui_helpers import (kpi_card, donut_chart, bar_chart_agent_performance,
                               line_chart_completions, sidebar_header)
from services.task_service import (get_task_stats, get_overdue_tasks,
                                   get_agent_performance, get_daily_completions,
                                   get_tasks, get_announcements)
from auth.auth_manager import get_all_users
from database.db_init import get_connection


def render_moderator_overview():
    stats   = get_task_stats()
    total   = sum(stats.values())
    overdue = get_overdue_tasks()
    agents  = get_all_users()
    agent_count = sum(1 for u in agents if u["role"] == "agent" and u["is_active"])

    # ── KPI Row ──────────────────────────────────────────────────
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1: kpi_card("Total Tasks",    total,                      icon="📋", color="#3B82F6")
    with c2: kpi_card("Completed",      stats["Completed"],         icon="✅", color="#10B981")
    with c3: kpi_card("In Progress",    stats["In Progress"],       icon="🔄", color="#3B82F6")
    with c4: kpi_card("Pending",        stats["Pending"],           icon="⏳", color="#F59E0B")
    with c5: kpi_card("Overdue",        len(overdue),               icon="🚨", color="#EF4444")
    with c6: kpi_card("Active Agents",  agent_count,                icon="👥", color="#8B5CF6")

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Charts Row ───────────────────────────────────────────────
    col_left, col_right = st.columns([1, 2])

    with col_left:
        st.markdown("#### 📊 Task Status")
        fig = donut_chart(stats)
        st.plotly_chart(fig, use_container_width=True)

    with col_right:
        st.markdown("#### 📈 Daily Completions (30 days)")
        data = get_daily_completions(30)
        fig2 = line_chart_completions(data)
        if fig2:
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No completed tasks yet.")

    # ── Agent Performance ────────────────────────────────────────
    st.markdown("#### 🏆 Agent Performance")
    perf = get_agent_performance()
    if perf:
        fig3 = bar_chart_agent_performance(perf)
        if fig3:
            st.plotly_chart(fig3, use_container_width=True)
        # Table
        df = pd.DataFrame(perf)[["full_name", "dept_name", "total_tasks",
                                   "completed", "in_progress", "pending", "overdue", "avg_days"]]
        df.columns = ["Agent", "Dept", "Total", "Done", "In Progress", "Pending", "Overdue", "Avg Days"]
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No agent data yet.")

    # ── Overdue Tasks ─────────────────────────────────────────────
    if overdue:
        st.markdown("#### ⚠️ Overdue Tasks")
        df_od = pd.DataFrame(overdue)[["id","title","agent_name","priority","deadline"]]
        df_od.columns = ["ID","Title","Agent","Priority","Deadline"]
        st.dataframe(df_od, use_container_width=True, hide_index=True)

    # ── Recent Activity ───────────────────────────────────────────
    st.markdown("#### 🕒 Recent Activity")
    conn = get_connection()
    rows = conn.execute("""
        SELECT a.*, u.full_name FROM activity_logs a
        LEFT JOIN users u ON a.user_id=u.id
        ORDER BY a.created_at DESC LIMIT 15
    """).fetchall()
    conn.close()
    if rows:
        df_act = pd.DataFrame([dict(r) for r in rows])[["full_name","action","entity_type","details","created_at"]]
        df_act.columns = ["User","Action","Type","Details","Time"]
        st.dataframe(df_act, use_container_width=True, hide_index=True)
