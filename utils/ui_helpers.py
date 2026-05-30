"""
TaskFlow Pro - UI Utilities
KPI cards, status badges, charts, and reusable Streamlit components.
"""

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
from datetime import datetime

# ── Color palette ────────────────────────────────────────────────────────────
STATUS_COLORS = {
    "Pending":     "#F59E0B",
    "In Progress": "#3B82F6",
    "Completed":   "#10B981",
    "Rejected":    "#EF4444",
    "On Hold":     "#8B5CF6",
}
PRIORITY_COLORS = {
    "Low":      "#6EE7B7",
    "Medium":   "#FCD34D",
    "High":     "#FB923C",
    "Critical": "#F43F5E",
}
PRIORITY_ICONS = {"Low": "🟢", "Medium": "🟡", "High": "🟠", "Critical": "🔴"}
STATUS_ICONS   = {"Pending": "⏳", "In Progress": "🔄", "Completed": "✅",
                  "Rejected": "❌", "On Hold": "⏸️"}


# ── KPI Card ─────────────────────────────────────────────────────────────────
def kpi_card(label: str, value, delta=None, icon="📊", color="#3B82F6"):
    delta_html = ""
    if delta is not None:
        arrow = "▲" if delta >= 0 else "▼"
        clr   = "#10B981" if delta >= 0 else "#EF4444"
        delta_html = f'<p style="color:{clr};font-size:0.75rem;margin:0">{arrow} {abs(delta)}</p>'

    st.markdown(f"""
    <div style="
        background: linear-gradient(135deg, {color}18, {color}08);
        border: 1px solid {color}40;
        border-left: 4px solid {color};
        border-radius: 12px;
        padding: 1.1rem 1.2rem;
        min-height: 100px;
    ">
        <div style="display:flex;justify-content:space-between;align-items:flex-start">
            <p style="color:#94A3B8;font-size:0.78rem;margin:0;text-transform:uppercase;letter-spacing:.05em">{label}</p>
            <span style="font-size:1.4rem">{icon}</span>
        </div>
        <p style="color:#F1F5F9;font-size:2rem;font-weight:700;margin:0.3rem 0 0">{value}</p>
        {delta_html}
    </div>
    """, unsafe_allow_html=True)


# ── Status badge ─────────────────────────────────────────────────────────────
def status_badge(status: str) -> str:
    c = STATUS_COLORS.get(status, "#94A3B8")
    i = STATUS_ICONS.get(status, "")
    return f'<span style="background:{c}22;color:{c};border:1px solid {c}55;border-radius:20px;padding:2px 10px;font-size:0.75rem;white-space:nowrap">{i} {status}</span>'


def priority_badge(priority: str) -> str:
    c = PRIORITY_COLORS.get(priority, "#94A3B8")
    i = PRIORITY_ICONS.get(priority, "")
    return f'<span style="background:{c}22;color:{c};border:1px solid {c}55;border-radius:20px;padding:2px 10px;font-size:0.75rem;white-space:nowrap">{i} {priority}</span>'


# ── Charts ───────────────────────────────────────────────────────────────────

def donut_chart(stats: dict, title="Task Distribution"):
    labels = list(stats.keys())
    values = list(stats.values())
    colors = [STATUS_COLORS.get(l, "#94A3B8") for l in labels]

    fig = go.Figure(go.Pie(
        labels=labels, values=values,
        hole=0.55,
        marker=dict(colors=colors, line=dict(color="#0F172A", width=2)),
        textinfo="label+percent",
        hovertemplate="%{label}: %{value}<extra></extra>",
    ))
    fig.update_layout(
        title=dict(text=title, font=dict(color="#F1F5F9", size=14)),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#CBD5E1"),
        showlegend=False,
        margin=dict(t=40, b=10, l=10, r=10),
        height=280,
    )
    return fig


def bar_chart_agent_performance(data: list):
    if not data:
        return None
    df = pd.DataFrame(data)
    fig = go.Figure()
    for col, color in [("completed", "#10B981"), ("in_progress", "#3B82F6"),
                       ("pending", "#F59E0B"), ("overdue", "#EF4444")]:
        if col in df.columns:
            fig.add_trace(go.Bar(
                name=col.replace("_", " ").title(),
                x=df["full_name"], y=df[col],
                marker_color=color,
                hovertemplate="%{x}: %{y}<extra></extra>",
            ))
    fig.update_layout(
        barmode="stack",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#CBD5E1"),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color="#CBD5E1")),
        xaxis=dict(gridcolor="#1E293B"),
        yaxis=dict(gridcolor="#1E293B"),
        margin=dict(t=20, b=40, l=40, r=10),
        height=320,
    )
    return fig


def line_chart_completions(data: list):
    if not data:
        return None
    df = pd.DataFrame(data)
    fig = go.Figure(go.Scatter(
        x=df["day"], y=df["cnt"],
        mode="lines+markers",
        fill="tozeroy",
        line=dict(color="#3B82F6", width=2),
        fillcolor="rgba(59,130,246,0.12)",
        marker=dict(color="#3B82F6", size=5),
        hovertemplate="%{x}: %{y} tasks<extra></extra>",
    ))
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#CBD5E1"),
        xaxis=dict(gridcolor="#1E293B"),
        yaxis=dict(gridcolor="#1E293B", title="Tasks Completed"),
        margin=dict(t=10, b=40, l=40, r=10),
        height=260,
    )
    return fig


# ── Sidebar nav helper ────────────────────────────────────────────────────────

def sidebar_header(unread=0):
    """Render the sidebar brand + user info."""
    user = st.session_state
    badge = f" 🔴 {unread}" if unread else ""
    st.sidebar.markdown(f"""
    <div style="text-align:center;padding:1rem 0 1.5rem">
        <div style="font-size:2rem">⚡</div>
        <div style="font-size:1.3rem;font-weight:800;color:#F1F5F9;letter-spacing:-.03em">TaskFlow<span style="color:#3B82F6">Pro</span></div>
        <div style="font-size:0.7rem;color:#64748B;letter-spacing:.1em">ENTERPRISE PORTAL</div>
    </div>
    <div style="background:#1E293B;border-radius:10px;padding:.75rem 1rem;margin-bottom:1rem">
        <div style="font-size:0.85rem;color:#F1F5F9;font-weight:600">{user.get('full_name','')}</div>
        <div style="font-size:0.72rem;color:#64748B;text-transform:uppercase">{user.get('role','')}{badge}</div>
    </div>
    """, unsafe_allow_html=True)


# ── Misc helpers ──────────────────────────────────────────────────────────────

def days_until(deadline_str):
    if not deadline_str:
        return None
    try:
        d = datetime.strptime(str(deadline_str)[:10], "%Y-%m-%d").date()
        return (d - datetime.today().date()).days
    except Exception:
        return None


def deadline_chip(deadline_str):
    n = days_until(deadline_str)
    if n is None:
        return "<span style='color:#64748B'>—</span>"
    if n < 0:
        return f"<span style='color:#EF4444;font-weight:700'>⚠️ {abs(n)}d overdue</span>"
    if n == 0:
        return "<span style='color:#F59E0B;font-weight:700'>Due today!</span>"
    if n <= 3:
        return f"<span style='color:#FB923C'>⏰ {n}d left</span>"
    return f"<span style='color:#94A3B8'>{deadline_str[:10]}</span>"


def info_box(msg, icon="ℹ️"):
    st.markdown(f"""
    <div style="background:#1E293B;border-left:4px solid #3B82F6;border-radius:8px;padding:.75rem 1rem;margin:.5rem 0">
        {icon} {msg}
    </div>""", unsafe_allow_html=True)
