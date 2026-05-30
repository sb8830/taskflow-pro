"""
TaskFlow Pro - Login Page
Clean, professional login form with role awareness.
"""

import streamlit as st
from auth.auth_manager import authenticate_user, login_user


def render_login():
    # Center the login card
    _, center, _ = st.columns([1, 1.4, 1])

    with center:
        st.markdown("""
        <div style="text-align:center;padding:2rem 0 1rem">
            <div style="font-size:3rem">⚡</div>
            <div style="font-size:2rem;font-weight:800;color:#F1F5F9;letter-spacing:-.03em">
                TaskFlow<span style="color:#3B82F6">Pro</span>
            </div>
            <div style="color:#64748B;font-size:.85rem;letter-spacing:.12em;margin-top:.2rem">
                ENTERPRISE TASK PORTAL
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("""
        <div style="background:#1E293B;border:1px solid #334155;border-radius:16px;
                    padding:2rem 2.2rem;margin-top:.5rem">
        """, unsafe_allow_html=True)

        st.markdown("##### Sign in to your account")

        username = st.text_input("Username", placeholder="Enter username")
        password = st.text_input("Password", type="password", placeholder="Enter password")

        login_btn = st.button("🔐 Sign In", use_container_width=True, type="primary")

        st.markdown("</div>", unsafe_allow_html=True)

        if login_btn:
            if not username or not password:
                st.error("Please enter both username and password.")
                return
            user = authenticate_user(username, password)
            if user:
                login_user(user)
                st.success(f"Welcome back, {user['full_name']}! 👋")
                st.rerun()
            else:
                st.error("❌ Invalid username or password. Please try again.")

        # Demo credentials hint
        st.markdown("""
        <div style="margin-top:1.5rem;background:#0F172A;border:1px solid #1E293B;
                    border-radius:10px;padding:1rem 1.2rem">
            <div style="color:#64748B;font-size:.78rem;margin-bottom:.5rem">
                🧪 Demo Credentials
            </div>
            <div style="color:#94A3B8;font-size:.82rem;line-height:1.8">
                <b style="color:#3B82F6">Moderator:</b> admin / Admin@123<br>
                <b style="color:#10B981">Agent:</b> agent1 / Agent@123
            </div>
        </div>
        """, unsafe_allow_html=True)
