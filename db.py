import sqlite3
from datetime import date

DB_FILE = "track_bot.db"


def get_conn():
    return sqlite3.connect(DB_FILE)


def init_db():
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company TEXT NOT NULL,
                title TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                sector TEXT,
                job_category TEXT
            )
            """
        )
        # لو القاعدة قديمة (قبل التصنيف) نضيف العمودين بدون ما نمسح بياناتك
        cols = [r[1] for r in conn.execute("PRAGMA table_info(applications)")]
        if "sector" not in cols:
            conn.execute("ALTER TABLE applications ADD COLUMN sector TEXT")
        if "job_category" not in cols:
            conn.execute("ALTER TABLE applications ADD COLUMN job_category TEXT")

        # سجل الحالات: كل مرة تتغير حالة تقديم نسجلها (عشان التقرير يعرف كل مراحله)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS status_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                app_id INTEGER NOT NULL,
                status TEXT NOT NULL,
                changed_at TEXT NOT NULL
            )
            """
        )
        # التقديمات القديمة اللي ما لها سجل: نسجّل حالتها الحالية كبداية
        conn.execute(
            """
            INSERT INTO status_history (app_id, status, changed_at)
            SELECT a.id, a.status, a.created_at
            FROM applications a
            WHERE NOT EXISTS (SELECT 1 FROM status_history h WHERE h.app_id = a.id)
            """
        )


def _log_status(conn, app_id, status):
    conn.execute(
        "INSERT INTO status_history (app_id, status, changed_at) VALUES (?, ?, ?)",
        (app_id, status, date.today().isoformat()),
    )


def add_application(company, title, status, sector=None, job_category=None):
    """يضيف تقديم ويرجع ترتيبه في القائمة (الأخير)."""
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO applications (company, title, status, created_at, sector, job_category) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (company, title, status, date.today().isoformat(), sector, job_category),
        )
        _log_status(conn, cur.lastrowid, status)
        return conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]


def list_applications():
    """القائمة من الأقدم للأحدث."""
    with get_conn() as conn:
        return conn.execute(
            "SELECT company, title, status, created_at, sector, job_category "
            "FROM applications ORDER BY id ASC"
        ).fetchall()


def report_rows():
    """نفس القائمة + مجموعة كل الحالات اللي مر فيها كل تقديم (للتقرير)."""
    with get_conn() as conn:
        apps = conn.execute(
            "SELECT id, company, title, status, created_at, sector, job_category "
            "FROM applications ORDER BY id ASC"
        ).fetchall()
        history = conn.execute("SELECT app_id, status FROM status_history").fetchall()

    stages = {}
    for app_id, status in history:
        stages.setdefault(app_id, set()).add(status)

    rows = []
    for app_id, company, title, status, created, sector, category in apps:
        rows.append((company, title, status, created, sector, category, stages.get(app_id, {status})))
    return rows


def find_matches(company):
    """يرجع (الترتيب، id، الجهة، المسمى، الحالة) للتقديمات اللي جهتها تشبه الجهة المعطاة."""
    target = company.strip().lower()

    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, company, title, status FROM applications ORDER BY id ASC"
        ).fetchall()

    matches = []
    for position, (app_id, comp, title, status) in enumerate(rows, start=1):
        c = comp.strip().lower()
        if not c or not target:
            continue
        if c == target or c in target or target in c:
            matches.append((position, app_id, comp, title, status))
    return matches


def update_status_by_id(app_id, new_status):
    """يحدّث الحالة، ويرجع عدد الصفوف المتأثرة (0 لو غير موجود)."""
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE applications SET status = ? WHERE id = ?",
            (new_status, app_id),
        )
        if cur.rowcount:
            _log_status(conn, app_id, new_status)
        return cur.rowcount


def _row_at_position(conn, position):
    if position < 1:
        return None
    return conn.execute(
        "SELECT id, company, title FROM applications ORDER BY id ASC LIMIT 1 OFFSET ?",
        (position - 1,),
    ).fetchone()


def update_status_by_position(position, new_status):
    """يحدّث الحالة ويرجع (الجهة، المسمى)، أو None لو الرقم غير موجود."""
    with get_conn() as conn:
        row = _row_at_position(conn, position)
        if row is None:
            return None
        conn.execute("UPDATE applications SET status = ? WHERE id = ?", (new_status, row[0]))
        _log_status(conn, row[0], new_status)
        return row[1], row[2]


def update_field_by_position(position, field, value):
    """يعدّل القطاع أو فئة الوظيفة. field لازم يكون sector أو job_category."""
    if field not in ("sector", "job_category"):
        raise ValueError("حقل غير مسموح")

    with get_conn() as conn:
        row = _row_at_position(conn, position)
        if row is None:
            return None
        conn.execute(f"UPDATE applications SET {field} = ? WHERE id = ?", (value, row[0]))
        return row[1], row[2]


def delete_by_position(position):
    """يحذف ويرجع (الجهة، المسمى)، أو None لو الرقم غير موجود."""
    with get_conn() as conn:
        row = _row_at_position(conn, position)
        if row is None:
            return None
        conn.execute("DELETE FROM applications WHERE id = ?", (row[0],))
        conn.execute("DELETE FROM status_history WHERE app_id = ?", (row[0],))
        return row[1], row[2]