"""
TaskFlow Pro - Reports & Analytics (Moderator)
Agent-wise performance, SLA, productivity, export to CSV/Excel.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import date, timedelta
from io import BytesIO

from services.task_service import (get_tasks, get_agent_performance,
                                   get_daily_completions, get_overdue_tasks)
from auth.auth_manager import get_all_users
from database.db_init import get_connection


def render_reports():
    st.subheader("📊 Reports & Analytics")

    tab1, tab2, tab3, tab4 = st.tabs(
        ["📈 Performance", "📋 Task Report", "⚠️ SLA / Overdue", "📤 Export"]
    )

    # ── TAB 1: Performance ───────────────────────────────────────
    with tab1:
        perf = get_agent_performance()
        if perf:
            df = pd.DataFrame(perf)
            st.markdown("#### Agent-wise Task Summary")
            st.dataframe(
                df[["full_name","dept_name","total_tasks","completed",
                    "in_progress","pending","overdue","avg_days"]].rename(columns={
                    "full_name":"Agent","dept_name":"Dept","total_tasks":"Total",
                    "completed":"Completed","in_progress":"In Progress",
                    "pending":"Pending","overdue":"Overdue","avg_days":"Avg Days to Complete"
                }),
                use_container_width=True, hide_index=True
            )
            # Completion rate bar
            df["completion_rate"] = (df["completed"] / df["total_tasks"].replace(0, 1) * 100).round(1)
            fig = px.bar(df, x="full_name", y="completion_rate",
                         color="completion_rate", color_continuous_scale="Teal",
                         labels={"full_name":"Agent","completion_rate":"Completion Rate (%)"},
                         title="Agent Completion Rate %")
            fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                               font=dict(color="#CBD5E1"), showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No agent data yet.")

    # ── TAB 2: Task Report ───────────────────────────────────────
    with tab2:
        c1, c2, c3 = st.columns(3)
        with c1: f_from = st.date_input("From", value=date.today()-timedelta(days=30), key="rp_from")
        with c2: f_to   = st.date_input("To",   value=date.today(), key="rp_to")
        with c3: f_status = st.selectbox("Status", ["All","Pending","In Progress","Completed","Rejected","On Hold"], key="rp_status")

        agents = [u for u in get_all_users() if u["role"]=="agent"]
        agent_opts = {0:"All Agents"} | {a["id"]:a["full_name"] for a in agents}
        f_agent = st.selectbox("Agent", list(agent_opts.keys()), format_func=lambda x: agent_opts[x], key="rp_agent")

        tasks = get_tasks(
            assigned_to=f_agent if f_agent else None,
            status=f_status, date_from=f_from, date_to=f_to
        )
        df = pd.DataFrame(tasks) if tasks else pd.DataFrame()
        st.markdown(f"**{len(df)} task(s)**")

        if not df.empty:
            show_cols = ["id","title","agent_name","status","priority","deadline","created_at"]
            show_cols = [c for c in show_cols if c in df.columns]
            st.dataframe(df[show_cols].rename(columns={
                "id":"ID","title":"Title","agent_name":"Agent","status":"Status",
                "priority":"Priority","deadline":"Deadline","created_at":"Created"
            }), use_container_width=True, hide_index=True)

            # Status pie
            status_counts = df["status"].value_counts().reset_index()
            status_counts.columns = ["Status","Count"]
            fig2 = px.pie(status_counts, names="Status", values="Count",
                          title="Status Distribution", hole=0.4,
                          color_discrete_map={
                              "Pending":"#F59E0B","In Progress":"#3B82F6",
                              "Completed":"#10B981","Rejected":"#EF4444","On Hold":"#8B5CF6"
                          })
            fig2.update_layout(paper_bgcolor="rgba(0,0,0,0)", font=dict(color="#CBD5E1"))
            st.plotly_chart(fig2, use_container_width=True)

    # ── TAB 3: SLA / Overdue ─────────────────────────────────────
    with tab3:
        overdue = get_overdue_tasks()
        st.markdown(f"#### ⚠️ {len(overdue)} Overdue Task(s)")
        if overdue:
            df_od = pd.DataFrame(overdue)
            df_od["days_overdue"] = df_od["deadline"].apply(
                lambda d: (date.today() - pd.to_datetime(d).date()).days if d else 0
            )
            show = ["id","title","agent_name","priority","deadline","days_overdue"]
            show = [c for c in show if c in df_od.columns]
            st.dataframe(df_od[show].rename(columns={
                "id":"ID","title":"Title","agent_name":"Agent",
                "priority":"Priority","deadline":"Deadline","days_overdue":"Days Overdue"
            }), use_container_width=True, hide_index=True)

            fig3 = px.bar(df_od, x="title", y="days_overdue", color="priority",
                          labels={"title":"Task","days_overdue":"Days Overdue"},
                          title="Overdue Tasks by Days",
                          color_discrete_map={"Low":"#6EE7B7","Medium":"#FCD34D",
                                              "High":"#FB923C","Critical":"#F43F5E"})
            fig3.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                                font=dict(color="#CBD5E1"))
            st.plotly_chart(fig3, use_container_width=True)
        else:
            st.success("🎉 No overdue tasks!")

    # ── TAB 4: Export ─────────────────────────────────────────────
    with tab4:
        st.markdown("#### 📤 Export Data")
        exp_type = st.selectbox("Report type", ["All Tasks","Agent Performance","Overdue Tasks","Activity Log"])
        exp_fmt  = st.radio("Format", ["CSV", "Excel"], horizontal=True)

        if st.button("Generate Export"):
            if exp_type == "All Tasks":
                tasks = get_tasks()
                df_exp = pd.DataFrame(tasks)
            elif exp_type == "Agent Performance":
                df_exp = pd.DataFrame(get_agent_performance())
            elif exp_type == "Overdue Tasks":
                df_exp = pd.DataFrame(get_overdue_tasks())
            else:
                conn = get_connection()
                rows = conn.execute("""
                    SELECT a.*, u.full_name FROM activity_logs a
                    LEFT JOIN users u ON a.user_id=u.id
                    ORDER BY a.created_at DESC LIMIT 500
                """).fetchall()
                conn.close()
                df_exp = pd.DataFrame([dict(r) for r in rows])

            if df_exp.empty:
                st.warning("No data to export.")
            else:
                if exp_fmt == "CSV":
                    csv = df_exp.to_csv(index=False).encode()
                    st.download_button("⬇️ Download CSV", csv,
                                       file_name=f"{exp_type.replace(' ','_')}.csv",
                                       mime="text/csv")
                else:
                    buf = BytesIO()
                    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
                        df_exp.to_excel(writer, index=False, sheet_name="Report")
                    st.download_button("⬇️ Download Excel", buf.getvalue(),
                                       file_name=f"{exp_type.replace(' ','_')}.xlsx",
                                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
