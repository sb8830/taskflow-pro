"""
TaskFlow Pro - Task Service
All CRUD operations and business logic for tasks.
"""

from datetime import datetime, date
from database.db_init import get_connection
from auth.auth_manager import log_activity


# ── Task CRUD ────────────────────────────────────────────────────────────────

def create_task(title, description, assigned_to, assigned_by, priority,
                deadline, department_id, estimated_hours=None, tags=None, internal_notes=None):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO tasks(title, description, assigned_to, assigned_by, priority,
                          deadline, department_id, estimated_hours, tags, internal_notes)
        VALUES(?,?,?,?,?,?,?,?,?,?)
    """, (title, description, assigned_to, assigned_by, priority,
          deadline, department_id, estimated_hours, tags, internal_notes))
    task_id = cursor.lastrowid
    # Notify the agent
    _create_notification(
        conn, assigned_to,
        "New Task Assigned",
        f"You have been assigned: {title}",
        "info", task_id
    )
    log_activity(assigned_by, "CREATE_TASK", "task", task_id, f"Task '{title}' created")
    conn.commit()
    conn.close()
    return task_id


def update_task(task_id, actor_id, **fields):
    """Update any subset of task fields."""
    allowed = {"title","description","status","priority","assigned_to","deadline",
               "estimated_hours","actual_hours","tags","internal_notes","department_id"}
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return
    updates["updated_at"] = datetime.now()
    if updates.get("status") == "Completed":
        updates["completed_at"] = datetime.now()

    set_clause = ", ".join(f"{k}=?" for k in updates)
    values = list(updates.values()) + [task_id]
    conn = get_connection()
    conn.execute(f"UPDATE tasks SET {set_clause} WHERE id=?", values)
    log_activity(actor_id, "UPDATE_TASK", "task", task_id, f"Updated: {list(updates.keys())}")
    conn.commit()
    conn.close()


def delete_task(task_id, actor_id):
    conn = get_connection()
    conn.execute("UPDATE tasks SET is_deleted=1, updated_at=? WHERE id=?",
                 (datetime.now(), task_id))
    log_activity(actor_id, "DELETE_TASK", "task", task_id, "Soft deleted")
    conn.commit()
    conn.close()


def get_task(task_id):
    conn = get_connection()
    row = conn.execute("""
        SELECT t.*,
               a.full_name as agent_name,
               m.full_name as moderator_name,
               d.name      as dept_name
        FROM tasks t
        LEFT JOIN users a ON t.assigned_to  = a.id
        LEFT JOIN users m ON t.assigned_by  = m.id
        LEFT JOIN departments d ON t.department_id = d.id
        WHERE t.id=? AND t.is_deleted=0
    """, (task_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_tasks(assigned_to=None, assigned_by=None, status=None, priority=None,
              department_id=None, date_from=None, date_to=None, search=None,
              include_deleted=False):
    """Flexible task query with multiple optional filters."""
    conn = get_connection()
    q = """
        SELECT t.*,
               a.full_name as agent_name,
               m.full_name as moderator_name,
               d.name      as dept_name
        FROM tasks t
        LEFT JOIN users a ON t.assigned_to  = a.id
        LEFT JOIN users m ON t.assigned_by  = m.id
        LEFT JOIN departments d ON t.department_id = d.id
        WHERE 1=1
    """
    params = []
    if not include_deleted:
        q += " AND t.is_deleted=0"
    if assigned_to:
        q += " AND t.assigned_to=?"; params.append(assigned_to)
    if assigned_by:
        q += " AND t.assigned_by=?"; params.append(assigned_by)
    if status and status != "All":
        q += " AND t.status=?"; params.append(status)
    if priority and priority != "All":
        q += " AND t.priority=?"; params.append(priority)
    if department_id:
        q += " AND t.department_id=?"; params.append(department_id)
    if date_from:
        q += " AND t.created_at>=?"; params.append(str(date_from))
    if date_to:
        q += " AND t.created_at<=?"; params.append(str(date_to) + " 23:59:59")
    if search:
        q += " AND (t.title LIKE ? OR t.description LIKE ?)"; params += [f"%{search}%", f"%{search}%"]
    q += " ORDER BY CASE t.priority WHEN 'Critical' THEN 1 WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END, t.deadline ASC"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Comments ─────────────────────────────────────────────────────────────────

def add_comment(task_id, user_id, comment, is_internal=False):
    conn = get_connection()
    conn.execute(
        "INSERT INTO task_comments(task_id, user_id, comment, is_internal) VALUES(?,?,?,?)",
        (task_id, user_id, comment, int(is_internal))
    )
    log_activity(user_id, "ADD_COMMENT", "task", task_id, "Comment added")
    conn.commit()
    conn.close()


def get_comments(task_id, include_internal=True):
    conn = get_connection()
    q = """
        SELECT c.*, u.full_name, u.role
        FROM task_comments c
        JOIN users u ON c.user_id=u.id
        WHERE c.task_id=?
    """
    if not include_internal:
        q += " AND c.is_internal=0"
    q += " ORDER BY c.created_at ASC"
    rows = conn.execute(q, (task_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Notifications ─────────────────────────────────────────────────────────────

def _create_notification(conn, user_id, title, message, ntype="info", task_id=None):
    conn.execute(
        "INSERT INTO notifications(user_id, title, message, type, task_id) VALUES(?,?,?,?,?)",
        (user_id, title, message, ntype, task_id)
    )


def get_notifications(user_id, unread_only=False):
    conn = get_connection()
    q = "SELECT * FROM notifications WHERE user_id=?"
    if unread_only:
        q += " AND is_read=0"
    q += " ORDER BY created_at DESC LIMIT 50"
    rows = conn.execute(q, (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_notifications_read(user_id):
    conn = get_connection()
    conn.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()


def unread_count(user_id):
    conn = get_connection()
    n = conn.execute(
        "SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0", (user_id,)
    ).fetchone()[0]
    conn.close()
    return n


# ── Statistics ────────────────────────────────────────────────────────────────

def get_task_stats(assigned_to=None):
    """Return counts by status (optionally for a specific agent)."""
    conn = get_connection()
    q = "SELECT status, COUNT(*) as cnt FROM tasks WHERE is_deleted=0"
    params = []
    if assigned_to:
        q += " AND assigned_to=?"; params.append(assigned_to)
    q += " GROUP BY status"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    base = {"Pending": 0, "In Progress": 0, "Completed": 0, "Rejected": 0, "On Hold": 0}
    for r in rows:
        base[r["status"]] = r["cnt"]
    return base


def get_overdue_tasks(assigned_to=None):
    conn = get_connection()
    q = """SELECT t.*, u.full_name as agent_name
           FROM tasks t LEFT JOIN users u ON t.assigned_to=u.id
           WHERE t.is_deleted=0 AND t.deadline < date('now')
             AND t.status NOT IN ('Completed','Rejected')"""
    params = []
    if assigned_to:
        q += " AND t.assigned_to=?"; params.append(assigned_to)
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_agent_performance():
    """Aggregated stats per agent for moderator view."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT u.id, u.full_name, u.username,
               COALESCE(d.name, 'N/A') as dept_name,
               COUNT(t.id) as total_tasks,
               SUM(CASE WHEN t.status='Completed' THEN 1 ELSE 0 END)  as completed,
               SUM(CASE WHEN t.status='Pending' THEN 1 ELSE 0 END)    as pending,
               SUM(CASE WHEN t.status='In Progress' THEN 1 ELSE 0 END) as in_progress,
               SUM(CASE WHEN t.deadline < date('now')
                        AND t.status NOT IN ('Completed','Rejected')
                        THEN 1 ELSE 0 END) as overdue,
               ROUND(AVG(CASE WHEN t.status='Completed'
                    THEN JULIANDAY(t.completed_at) - JULIANDAY(t.created_at)
                    END), 1) as avg_days
        FROM users u
        LEFT JOIN departments d ON d.id = u.department_id
        LEFT JOIN tasks t ON t.assigned_to = u.id AND t.is_deleted = 0
        WHERE u.role = 'agent' AND u.is_deleted = 0
        GROUP BY u.id
        ORDER BY completed DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_daily_completions(days=30):
    """Task completions per day for the last N days."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT DATE(completed_at) as day, COUNT(*) as cnt
        FROM tasks
        WHERE completed_at >= date('now', ?)
          AND status='Completed' AND is_deleted=0
        GROUP BY day ORDER BY day
    """, (f"-{days} days",)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Announcements ─────────────────────────────────────────────────────────────

def create_announcement(title, body, atype, created_by, target_role="all", expires_at=None):
    conn = get_connection()
    conn.execute("""
        INSERT INTO announcements(title, body, type, created_by, target_role, expires_at)
        VALUES(?,?,?,?,?,?)
    """, (title, body, atype, created_by, target_role, expires_at))
    log_activity(created_by, "POST_ANNOUNCEMENT", "announcement", None, title)
    conn.commit()
    conn.close()


def get_announcements(role="all"):
    conn = get_connection()
    rows = conn.execute("""
        SELECT a.*, u.full_name as author
        FROM announcements a
        LEFT JOIN users u ON a.created_by=u.id
        WHERE a.is_active=1
          AND (a.target_role='all' OR a.target_role=?)
          AND (a.expires_at IS NULL OR a.expires_at >= date('now'))
        ORDER BY a.created_at DESC
        LIMIT 20
    """, (role,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
