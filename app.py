"""
TaskFlow Pro - Main Application Entry Point
Handles routing, session, sidebar navigation.
"""

import streamlit as st
import sys, os

# Make sure sub-packages are importable
sys.path.insert(0, os.path.dirname(__file__))

# ── Page config (MUST be first Streamlit call) ────────────────────────────────
st.set_page_config(
    page_title="TaskFlow Pro",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* Base dark theme */
html, body, [data-testid="stAppViewContainer"] {
    background-color: #0F172A !important;
    color: #CBD5E1 !important;
}
[data-testid="stSidebar"] {
    background-color: #0F172A !important;
    border-right: 1px solid #1E293B !important;
}
/* Buttons */
.stButton > button {
    background: #1E293B !important;
    color: #CBD5E1 !important;
    border: 1px solid #334155 !important;
    border-radius: 8px !important;
    transition: all .2s ease !important;
}
.stButton > button:hover {
    background: #3B82F6 !important;
    color: #fff !important;
    border-color: #3B82F6 !important;
}
.stButton > button[kind="primary"] {
    background: #3B82F6 !important;
    color: #fff !important;
    border-color: #3B82F6 !important;
}
/* Inputs */
input, textarea, select, [data-baseweb="input"], [data-baseweb="textarea"] {
    background-color: #1E293B !important;
    color: #F1F5F9 !important;
    border-color: #334155 !important;
}
/* Metrics / DataFrames */
[data-testid="stMetric"] { background:#1E293B; border-radius:10px; padding:.5rem 1rem; }
[data-testid="stDataFrame"] { background:#1E293B !important; }
/* Expanders */
[data-testid="stExpander"] { background:#1E293B !important; border:1px solid #334155 !important; border-radius:10px !important; }
/* Tabs */
[data-baseweb="tab-list"] { background: transparent !important; }
[data-baseweb="tab"] { color: #94A3B8 !important; }
[aria-selected="true"] { color: #3B82F6 !important; border-bottom-color: #3B82F6 !important; }
/* Sidebar radio */
[data-testid="stSidebarNav"] { display:none; }
/* Scrollbar */
::-webkit-scrollbar { width:6px; height:6px; }
::-webkit-scrollbar-track { background:#0F172A; }
::-webkit-scrollbar-thumb { background:#334155; border-radius:3px; }
/* Form submit */
[data-testid="stForm"] { background:#1E293B; border-radius:10px; padding:1rem; border:1px solid #334155; }
</style>
""", unsafe_allow_html=True)

# ── Bootstrap DB ──────────────────────────────────────────────────────────────
from database.db_init import init_database, seed_initial_data

@st.cache_resource
def bootstrap():
    init_database()
    seed_initial_data()
    return True

bootstrap()

# ── Session init ──────────────────────────────────────────────────────────────
from auth.auth_manager import init_session, is_authenticated, logout_user, current_user
from services.task_service import unread_count
from utils.ui_helpers import sidebar_header

init_session()

# ── Login gate ────────────────────────────────────────────────────────────────
if not is_authenticated():
    from pages.login_page import render_login
    render_login()
    st.stop()

# ── Sidebar nav ───────────────────────────────────────────────────────────────
user   = current_user()
role   = user["role"]
uid    = user["id"]
unread = unread_count(uid)

sidebar_header(unread)

if role == "moderator":
    nav_options = {
        "📊 Overview":        "overview",
        "📋 Tasks":           "tasks",
        "👥 Agents":          "agents",
        "📢 Announcements":   "announcements",
        "📈 Reports":         "reports",
    }
else:
    nav_options = {
        "🏠 Dashboard":       "daily",
        "📋 My Tasks":        "my_tasks",
        "🔔 Notifications":   "notifications",
        "👤 Profile":         "profile",
    }

page = st.sidebar.radio("Navigation", list(nav_options.keys()),
                         label_visibility="collapsed")
selected = nav_options[page]

# Logout
st.sidebar.markdown("---")
if st.sidebar.button("🚪 Logout", use_container_width=True):
    logout_user()
    st.rerun()

st.sidebar.markdown("""
<div style="text-align:center;color:#334155;font-size:.68rem;padding-top:1rem">
    TaskFlow Pro v1.0<br>© 2024 Enterprise Edition
</div>""", unsafe_allow_html=True)

# ── Page routing ──────────────────────────────────────────────────────────────

if role == "moderator":
    if selected == "overview":
        from pages.mod_overview import render_moderator_overview
        st.markdown("## 📊 Dashboard Overview")
        render_moderator_overview()

    elif selected == "tasks":
        from pages.mod_tasks import render_task_management
        st.markdown("## 📋 Task Management")
        render_task_management()

    elif selected == "agents":
        from pages.mod_agents import render_agent_management
        st.markdown("## 👥 Agent Management")
        render_agent_management()

    elif selected == "announcements":
        from pages.mod_agents import render_announcements
        st.markdown("## 📢 Announcements")
        render_announcements()

    elif selected == "reports":
        from pages.mod_reports import render_reports
        render_reports()

else:  # agent
    if selected == "daily":
        from pages.agent_dashboard import render_daily_work
        st.markdown("## 🏠 My Dashboard")
        render_daily_work()

    elif selected == "my_tasks":
        from pages.agent_dashboard import render_my_tasks
        st.markdown("## 📋 My Tasks")
        render_my_tasks()

    elif selected == "notifications":
        from pages.agent_dashboard import render_notifications
        render_notifications()

    elif selected == "profile":
        from pages.agent_dashboard import render_agent_profile
        st.markdown("## 👤 My Profile")
        render_agent_profile()
