"""
TaskFlow Pro - Authentication Module
Handles login, session management, password hashing, role validation.
"""

import bcrypt
import streamlit as st
from datetime import datetime, timedelta
from database.db_init import get_connection


# ── Session helpers ──────────────────────────────────────────────────────────

def init_session():
    """Ensure required session state keys exist."""
    defaults = {
        "authenticated": False,
        "user_id": None,
        "username": None,
        "full_name": None,
        "role": None,
        "department_id": None,
        "login_time": None,
        "session_key": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def is_authenticated():
    return st.session_state.get("authenticated", False)


def current_user():
    return {
        "id":            st.session_state.get("user_id"),
        "username":      st.session_state.get("username"),
        "full_name":     st.session_state.get("full_name"),
        "role":          st.session_state.get("role"),
        "department_id": st.session_state.get("department_id"),
    }


def require_role(role: str):
    """Redirect-guard: stops page if role doesn't match."""
    if not is_authenticated():
        st.error("🔒 Please log in to access this page.")
        st.stop()
    if st.session_state.get("role") != role:
        st.error("⛔ You don't have permission to view this page.")
        st.stop()


# ── Core auth functions ──────────────────────────────────────────────────────

def authenticate_user(username: str, password: str):
    """Verify credentials and return user dict or None."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM users WHERE username=? AND is_active=1 AND is_deleted=0",
        (username.strip(),)
    )
    user = cursor.fetchone()
    conn.close()

    if not user:
        return None
    if not bcrypt.checkpw(password.encode(), user["password_hash"].encode()):
        return None
    return dict(user)


def login_user(user: dict):
    """Set session state after successful auth."""
    import uuid
    session_key = str(uuid.uuid4())
    st.session_state.update({
        "authenticated": True,
        "user_id":       user["id"],
        "username":      user["username"],
        "full_name":     user["full_name"],
        "role":          user["role"],
        "department_id": user["department_id"],
        "login_time":    datetime.now(),
        "session_key":   session_key,
    })
    # Persist login time and log session
    conn = get_connection()
    conn.execute(
        "UPDATE users SET last_login=? WHERE id=?",
        (datetime.now(), user["id"])
    )
    conn.execute(
        "INSERT INTO session_logs(user_id, session_key) VALUES(?,?)",
        (user["id"], session_key)
    )
    log_activity(user["id"], "LOGIN", "session", None, f"User {user['username']} logged in")
    conn.commit()
    conn.close()


def logout_user():
    """Clear session and log logout."""
    user_id    = st.session_state.get("user_id")
    session_key = st.session_state.get("session_key")
    if user_id:
        conn = get_connection()
        conn.execute(
            "UPDATE session_logs SET logout_at=? WHERE user_id=? AND session_key=?",
            (datetime.now(), user_id, session_key)
        )
        log_activity(user_id, "LOGOUT", "session", None, "User logged out")
        conn.commit()
        conn.close()
    for k in list(st.session_state.keys()):
        del st.session_state[k]


# ── Password utilities ───────────────────────────────────────────────────────

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def check_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def reset_user_password(user_id: int, new_password: str, actor_id: int):
    """Moderator resets an agent's password."""
    conn = get_connection()
    conn.execute(
        "UPDATE users SET password_hash=?, updated_at=? WHERE id=?",
        (hash_password(new_password), datetime.now(), user_id)
    )
    log_activity(actor_id, "RESET_PASSWORD", "user", user_id, "Password reset by moderator")
    conn.commit()
    conn.close()


# ── Activity logging ─────────────────────────────────────────────────────────

def log_activity(user_id, action, entity_type=None, entity_id=None, details=None):
    try:
        conn = get_connection()
        conn.execute(
            """INSERT INTO activity_logs(user_id, action, entity_type, entity_id, details)
               VALUES(?,?,?,?,?)""",
            (user_id, action, entity_type, entity_id, details)
        )
        conn.commit()
        conn.close()
    except Exception:
        pass  # Never crash the app due to logging


# ── User management (moderator) ──────────────────────────────────────────────

def create_user(username, email, password, full_name, role, department_id, actor_id):
    conn = get_connection()
    try:
        conn.execute("""
            INSERT INTO users(username, email, password_hash, full_name, role, department_id, created_by)
            VALUES(?,?,?,?,?,?,?)
        """, (username, email, hash_password(password), full_name, role, department_id, actor_id))
        log_activity(actor_id, "CREATE_USER", "user", None, f"Created user {username}")
        conn.commit()
        return True, "User created successfully."
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


def get_all_users(include_deleted=False):
    conn = get_connection()
    q = "SELECT u.*, d.name as dept_name FROM users u LEFT JOIN departments d ON u.department_id=d.id"
    q += "" if include_deleted else " WHERE u.is_deleted=0"
    q += " ORDER BY u.created_at DESC"
    rows = conn.execute(q).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def toggle_user_status(user_id: int, actor_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT is_active FROM users WHERE id=?", (user_id,))
    row = cursor.fetchone()
    if row:
        new_status = 0 if row["is_active"] else 1
        conn.execute("UPDATE users SET is_active=? WHERE id=?", (new_status, user_id))
        log_activity(actor_id, "TOGGLE_USER", "user", user_id, f"Set is_active={new_status}")
        conn.commit()
    conn.close()
