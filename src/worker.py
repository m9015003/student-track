"""student-track backend: FastAPI running on Cloudflare Python Workers.

Routes under /api/* are handled here. Every other path is served from the
static files in public/ by Cloudflare (see wrangler.jsonc).
"""

import re
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, Field

from db import D1Database
from security import (
    SESSION_DAYS,
    constant_time_equals,
    hash_password,
    new_session_token,
    verify_password,
)

app = FastAPI(title="student-track", docs_url="/api/docs", openapi_url="/api/openapi.json")

COOKIE = "st_session"
DATE_RE = r"^\d{4}-\d{2}-\d{2}$"
USERNAME_RE = r"^[A-Za-z0-9_.-]{3,40}$"

AttendanceStatus = Literal["present", "late", "absent", "leave"]
SubmissionStatus = Literal["submitted", "late", "missing"]


# --------------------------------------------------------------------------
# Environment helpers
# --------------------------------------------------------------------------

# Every route and dependency must be `async def`: FastAPI runs plain `def`
# functions in a thread, and Cloudflare Python Workers cannot start threads.
# tests/test_api.py::test_all_routes_and_dependencies_are_async checks this.
async def get_db(request: Request):
    env = request.scope.get("env")
    if env is not None:
        return D1Database(env.DB)
    return request.app.state.db  # local tests


def get_setting(request: Request, name: str, default: str = "") -> str:
    env = request.scope.get("env")
    if env is not None:
        value = getattr(env, name, None)
        return default if value is None else str(value)
    return str(getattr(request.app.state, "settings", {}).get(name, default))


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def local_today(request: Request) -> str:
    """Today's date in the school's time zone (UTC_OFFSET_HOURS, default +8)."""
    try:
        offset = float(get_setting(request, "UTC_OFFSET_HOURS", "8"))
    except ValueError:
        offset = 8.0
    return (utc_now() + timedelta(hours=offset)).strftime("%Y-%m-%d")


# --------------------------------------------------------------------------
# Authentication
# --------------------------------------------------------------------------

async def current_user(request: Request, db=Depends(get_db)) -> dict:
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Not logged in")
    user = await db.first(
        "SELECT u.id, u.username, u.name, u.role FROM sessions s "
        "JOIN users u ON u.id = s.user_id WHERE s.token = ? AND s.expires_at > ?",
        token,
        iso(utc_now()),
    )
    if not user:
        raise HTTPException(401, "Session expired, please log in again")
    return user


async def teacher(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "teacher":
        raise HTTPException(403, "Teachers only")
    return user


async def student(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "student":
        raise HTTPException(403, "Students only")
    return user


async def start_session(request: Request, response: Response, db, user_id: int):
    token = new_session_token()
    expires = utc_now() + timedelta(days=SESSION_DAYS)
    await db.run(
        "INSERT INTO sessions (token, user_id, expires_at) VALUES (?, ?, ?)",
        token, user_id, iso(expires),
    )
    await db.run("DELETE FROM sessions WHERE expires_at <= ?", iso(utc_now()))
    response.set_cookie(
        COOKIE,
        token,
        max_age=SESSION_DAYS * 86400,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
        path="/",
    )


class LoginIn(BaseModel):
    username: str
    password: str


class SetupIn(BaseModel):
    setup_code: str
    username: str = Field(pattern=USERNAME_RE)
    name: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=8, max_length=200)


class PasswordChangeIn(BaseModel):
    old_password: str
    new_password: str = Field(min_length=8, max_length=200)


@app.get("/api/status")
async def status(db=Depends(get_db)):
    row = await db.first("SELECT COUNT(*) AS n FROM users WHERE role = 'teacher'")
    return {"needs_setup": row["n"] == 0}


@app.post("/api/setup")
async def setup(body: SetupIn, request: Request, response: Response, db=Depends(get_db)):
    """Create the first teacher account. Only works while no teacher exists."""
    expected = get_setting(request, "SETUP_CODE")
    if not expected:
        raise HTTPException(503, "SETUP_CODE is not configured on the server")
    if not constant_time_equals(body.setup_code, expected):
        raise HTTPException(403, "Wrong setup code")
    row = await db.first("SELECT COUNT(*) AS n FROM users WHERE role = 'teacher'")
    if row["n"] > 0:
        raise HTTPException(409, "Setup is already done")
    user = await create_user(db, body.username, body.name, body.password, "teacher")
    await start_session(request, response, db, user["id"])
    return user


@app.post("/api/login")
async def login(body: LoginIn, request: Request, response: Response, db=Depends(get_db)):
    row = await db.first(
        "SELECT id, username, name, role, password_hash FROM users WHERE username = ?",
        body.username.strip(),
    )
    if not row or not await verify_password(body.password, row["password_hash"]):
        raise HTTPException(401, "Wrong username or password")
    await start_session(request, response, db, row["id"])
    return {k: row[k] for k in ("id", "username", "name", "role")}


@app.post("/api/logout")
async def logout(request: Request, response: Response, db=Depends(get_db)):
    token = request.cookies.get(COOKIE)
    if token:
        await db.run("DELETE FROM sessions WHERE token = ?", token)
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@app.get("/api/me")
async def me(user: dict = Depends(current_user)):
    return user


@app.post("/api/me/password")
async def change_password(
    body: PasswordChangeIn, request: Request, user: dict = Depends(current_user), db=Depends(get_db)
):
    row = await db.first("SELECT password_hash FROM users WHERE id = ?", user["id"])
    if not await verify_password(body.old_password, row["password_hash"]):
        raise HTTPException(400, "Current password is wrong")
    await db.run(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        await hash_password(body.new_password), user["id"],
    )
    # Log out other devices, keep this one.
    await db.run(
        "DELETE FROM sessions WHERE user_id = ? AND token != ?",
        user["id"], request.cookies.get(COOKIE, ""),
    )
    return {"ok": True}


# --------------------------------------------------------------------------
# Users (teacher only)
# --------------------------------------------------------------------------

async def create_user(db, username: str, name: str, password: str, role: str) -> dict:
    username = username.strip()
    if not re.match(USERNAME_RE, username):
        raise HTTPException(422, "Username must be 3-40 letters, digits, '_', '.' or '-'")
    if await db.first("SELECT id FROM users WHERE username = ?", username):
        raise HTTPException(409, f"Username '{username}' is already taken")
    return await db.first(
        "INSERT INTO users (username, name, role, password_hash) VALUES (?, ?, ?, ?) "
        "RETURNING id, username, name, role",
        username, name.strip(), role, await hash_password(password),
    )


class NewUserIn(BaseModel):
    username: str = Field(pattern=USERNAME_RE)
    name: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=6, max_length=200)


class StudentUpdateIn(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    new_password: Optional[str] = Field(default=None, min_length=6, max_length=200)


@app.post("/api/teachers")
async def add_teacher(body: NewUserIn, _: dict = Depends(teacher), db=Depends(get_db)):
    if len(body.password) < 8:
        raise HTTPException(422, "Teacher passwords need at least 8 characters")
    return await create_user(db, body.username, body.name, body.password, "teacher")


@app.get("/api/students")
async def list_students(_: dict = Depends(teacher), db=Depends(get_db)):
    return await db.all(
        "SELECT u.id, u.username, u.name, "
        "(SELECT COUNT(*) FROM enrollments e WHERE e.student_id = u.id) AS class_count "
        "FROM users u WHERE u.role = 'student' ORDER BY u.name"
    )


@app.put("/api/students/{student_id}")
async def update_student(
    student_id: int, body: StudentUpdateIn, _: dict = Depends(teacher), db=Depends(get_db)
):
    await get_student_or_404(db, student_id)
    if body.name is not None:
        await db.run("UPDATE users SET name = ? WHERE id = ?", body.name.strip(), student_id)
    if body.new_password is not None:
        await db.run(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            await hash_password(body.new_password), student_id,
        )
        await db.run("DELETE FROM sessions WHERE user_id = ?", student_id)
    return await get_student_or_404(db, student_id)


@app.delete("/api/students/{student_id}")
async def delete_student(student_id: int, _: dict = Depends(teacher), db=Depends(get_db)):
    """Deletes the account and all of the student's records."""
    await get_student_or_404(db, student_id)
    await db.run("DELETE FROM users WHERE id = ?", student_id)
    return {"ok": True}


async def get_student_or_404(db, student_id: int) -> dict:
    row = await db.first(
        "SELECT id, username, name FROM users WHERE id = ? AND role = 'student'", student_id
    )
    if not row:
        raise HTTPException(404, "Student not found")
    return row


# --------------------------------------------------------------------------
# Classes (teacher only)
# --------------------------------------------------------------------------

class ClassIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=500)


async def get_class_or_404(db, class_id: int) -> dict:
    row = await db.first("SELECT id, name, description FROM classes WHERE id = ?", class_id)
    if not row:
        raise HTTPException(404, "Class not found")
    return row


@app.get("/api/classes")
async def list_classes(_: dict = Depends(teacher), db=Depends(get_db)):
    return await db.all(
        "SELECT c.id, c.name, c.description, "
        "(SELECT COUNT(*) FROM enrollments e WHERE e.class_id = c.id) AS student_count "
        "FROM classes c ORDER BY c.name"
    )


@app.post("/api/classes")
async def create_class(body: ClassIn, _: dict = Depends(teacher), db=Depends(get_db)):
    return await db.first(
        "INSERT INTO classes (name, description) VALUES (?, ?) RETURNING id, name, description",
        body.name.strip(), body.description.strip(),
    )


@app.get("/api/classes/{class_id}")
async def get_class(class_id: int, _: dict = Depends(teacher), db=Depends(get_db)):
    return await get_class_or_404(db, class_id)


@app.put("/api/classes/{class_id}")
async def update_class(class_id: int, body: ClassIn, _: dict = Depends(teacher), db=Depends(get_db)):
    await get_class_or_404(db, class_id)
    await db.run(
        "UPDATE classes SET name = ?, description = ? WHERE id = ?",
        body.name.strip(), body.description.strip(), class_id,
    )
    return await get_class_or_404(db, class_id)


@app.delete("/api/classes/{class_id}")
async def delete_class(class_id: int, _: dict = Depends(teacher), db=Depends(get_db)):
    """Deletes the class with its attendance and assignments. Student accounts stay."""
    await get_class_or_404(db, class_id)
    await db.run("DELETE FROM classes WHERE id = ?", class_id)
    return {"ok": True}


# --------------------------------------------------------------------------
# Class members (teacher only)
# --------------------------------------------------------------------------

class AddStudentIn(BaseModel):
    """Either an existing student's username, or a new account (name + password)."""

    username: str = Field(pattern=USERNAME_RE)
    name: Optional[str] = Field(default=None, max_length=60)
    password: Optional[str] = Field(default=None, max_length=200)


@app.get("/api/classes/{class_id}/students")
async def class_students(class_id: int, _: dict = Depends(teacher), db=Depends(get_db)):
    await get_class_or_404(db, class_id)
    return await db.all(
        "SELECT u.id, u.username, u.name FROM enrollments e JOIN users u ON u.id = e.student_id "
        "WHERE e.class_id = ? ORDER BY u.name",
        class_id,
    )


@app.post("/api/classes/{class_id}/students")
async def add_student_to_class(
    class_id: int, body: AddStudentIn, _: dict = Depends(teacher), db=Depends(get_db)
):
    await get_class_or_404(db, class_id)
    existing = await db.first(
        "SELECT id, username, name, role FROM users WHERE username = ?", body.username.strip()
    )
    if existing:
        if existing["role"] != "student":
            raise HTTPException(409, "That username belongs to a teacher")
        user = existing
    else:
        if not body.name or not body.password:
            raise HTTPException(422, "New student: name and password are required")
        if len(body.password) < 6:
            raise HTTPException(422, "Password needs at least 6 characters")
        user = await create_user(db, body.username, body.name, body.password, "student")
    await db.run(
        "INSERT OR IGNORE INTO enrollments (class_id, student_id) VALUES (?, ?)",
        class_id, user["id"],
    )
    return {"id": user["id"], "username": user["username"], "name": user["name"],
            "created": not existing}


@app.delete("/api/classes/{class_id}/students/{student_id}")
async def remove_student_from_class(
    class_id: int, student_id: int, _: dict = Depends(teacher), db=Depends(get_db)
):
    """Removes the student from the class. Their account and old records stay."""
    await db.run(
        "DELETE FROM enrollments WHERE class_id = ? AND student_id = ?", class_id, student_id
    )
    return {"ok": True}


# --------------------------------------------------------------------------
# Attendance (teacher only)
# --------------------------------------------------------------------------

class AttendanceRecord(BaseModel):
    student_id: int
    status: AttendanceStatus
    note: str = Field(default="", max_length=200)


class AttendanceIn(BaseModel):
    date: str = Field(pattern=DATE_RE)
    records: list[AttendanceRecord]


@app.get("/api/classes/{class_id}/attendance")
async def get_attendance(
    class_id: int, date: str, _: dict = Depends(teacher), db=Depends(get_db)
):
    if not re.match(DATE_RE, date):
        raise HTTPException(422, "date must be YYYY-MM-DD")
    await get_class_or_404(db, class_id)
    rows = await db.all(
        "SELECT u.id AS student_id, u.username, u.name, a.status, a.note "
        "FROM enrollments e JOIN users u ON u.id = e.student_id "
        "LEFT JOIN attendance a ON a.class_id = e.class_id AND a.student_id = u.id AND a.date = ? "
        "WHERE e.class_id = ? ORDER BY u.name",
        date, class_id,
    )
    for r in rows:
        r["recorded"] = r["status"] is not None
        r["status"] = r["status"] or "present"
        r["note"] = r["note"] or ""
    return {"date": date, "records": rows}


@app.put("/api/classes/{class_id}/attendance")
async def save_attendance(
    class_id: int, body: AttendanceIn, _: dict = Depends(teacher), db=Depends(get_db)
):
    await get_class_or_404(db, class_id)
    enrolled = {r["student_id"] for r in await db.all(
        "SELECT student_id FROM enrollments WHERE class_id = ?", class_id)}
    for rec in body.records:
        if rec.student_id not in enrolled:
            raise HTTPException(422, f"Student {rec.student_id} is not in this class")
    for rec in body.records:
        await db.run(
            "INSERT INTO attendance (class_id, student_id, date, status, note) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT (class_id, student_id, date) DO UPDATE SET status = excluded.status, "
            "note = excluded.note",
            class_id, rec.student_id, body.date, rec.status, rec.note.strip(),
        )
    return {"ok": True, "saved": len(body.records)}


@app.get("/api/classes/{class_id}/attendance/summary")
async def attendance_summary(class_id: int, _: dict = Depends(teacher), db=Depends(get_db)):
    await get_class_or_404(db, class_id)
    students = await db.all(
        "SELECT u.id AS student_id, u.username, u.name, "
        "SUM(CASE WHEN a.status = 'present' THEN 1 ELSE 0 END) AS present, "
        "SUM(CASE WHEN a.status = 'late' THEN 1 ELSE 0 END) AS late, "
        "SUM(CASE WHEN a.status = 'absent' THEN 1 ELSE 0 END) AS absent, "
        "SUM(CASE WHEN a.status = 'leave' THEN 1 ELSE 0 END) AS leave "
        "FROM enrollments e JOIN users u ON u.id = e.student_id "
        "LEFT JOIN attendance a ON a.class_id = e.class_id AND a.student_id = u.id "
        "WHERE e.class_id = ? GROUP BY u.id ORDER BY u.name",
        class_id,
    )
    for s in students:
        for k in ("present", "late", "absent", "leave"):
            s[k] = s[k] or 0
    dates = await db.all(
        "SELECT DISTINCT date FROM attendance WHERE class_id = ? ORDER BY date DESC", class_id
    )
    return {"days_recorded": len(dates), "dates": [d["date"] for d in dates], "students": students}


# --------------------------------------------------------------------------
# Assignments and submissions (teacher)
# --------------------------------------------------------------------------

class AssignmentIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    due_date: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")


class SubmissionRecord(BaseModel):
    student_id: int
    status: SubmissionStatus
    note: str = Field(default="", max_length=200)


class SubmissionsIn(BaseModel):
    records: list[SubmissionRecord]


async def get_assignment_or_404(db, assignment_id: int) -> dict:
    row = await db.first(
        "SELECT id, class_id, title, description, due_date FROM assignments WHERE id = ?",
        assignment_id,
    )
    if not row:
        raise HTTPException(404, "Assignment not found")
    return row


@app.get("/api/classes/{class_id}/assignments")
async def list_assignments(class_id: int, _: dict = Depends(teacher), db=Depends(get_db)):
    await get_class_or_404(db, class_id)
    return await db.all(
        "SELECT a.id, a.class_id, a.title, a.description, a.due_date, "
        "(SELECT COUNT(*) FROM submissions s JOIN enrollments e "
        "  ON e.student_id = s.student_id AND e.class_id = a.class_id "
        "  WHERE s.assignment_id = a.id AND s.status IN ('submitted', 'late')) AS done_count, "
        "(SELECT COUNT(*) FROM enrollments e WHERE e.class_id = a.class_id) AS student_count "
        "FROM assignments a WHERE a.class_id = ? "
        "ORDER BY CASE WHEN a.due_date = '' THEN 1 ELSE 0 END, a.due_date DESC, a.id DESC",
        class_id,
    )


@app.post("/api/classes/{class_id}/assignments")
async def create_assignment(
    class_id: int, body: AssignmentIn, _: dict = Depends(teacher), db=Depends(get_db)
):
    await get_class_or_404(db, class_id)
    return await db.first(
        "INSERT INTO assignments (class_id, title, description, due_date) VALUES (?, ?, ?, ?) "
        "RETURNING id, class_id, title, description, due_date",
        class_id, body.title.strip(), body.description.strip(), body.due_date,
    )


@app.put("/api/assignments/{assignment_id}")
async def update_assignment(
    assignment_id: int, body: AssignmentIn, _: dict = Depends(teacher), db=Depends(get_db)
):
    await get_assignment_or_404(db, assignment_id)
    await db.run(
        "UPDATE assignments SET title = ?, description = ?, due_date = ? WHERE id = ?",
        body.title.strip(), body.description.strip(), body.due_date, assignment_id,
    )
    return await get_assignment_or_404(db, assignment_id)


@app.delete("/api/assignments/{assignment_id}")
async def delete_assignment(assignment_id: int, _: dict = Depends(teacher), db=Depends(get_db)):
    await get_assignment_or_404(db, assignment_id)
    await db.run("DELETE FROM assignments WHERE id = ?", assignment_id)
    return {"ok": True}


@app.get("/api/assignments/{assignment_id}/submissions")
async def get_submissions(assignment_id: int, _: dict = Depends(teacher), db=Depends(get_db)):
    a = await get_assignment_or_404(db, assignment_id)
    rows = await db.all(
        "SELECT u.id AS student_id, u.username, u.name, s.status, s.note, s.updated_by, "
        "s.updated_at FROM enrollments e JOIN users u ON u.id = e.student_id "
        "LEFT JOIN submissions s ON s.assignment_id = ? AND s.student_id = u.id "
        "WHERE e.class_id = ? ORDER BY u.name",
        assignment_id, a["class_id"],
    )
    for r in rows:
        r["recorded"] = r["status"] is not None
        r["status"] = r["status"] or "missing"
        r["note"] = r["note"] or ""
        r["updated_by"] = r["updated_by"] or ""
        r["updated_at"] = r["updated_at"] or ""
    return {"assignment": a, "records": rows}


@app.put("/api/assignments/{assignment_id}/submissions")
async def save_submissions(
    assignment_id: int, body: SubmissionsIn, _: dict = Depends(teacher), db=Depends(get_db)
):
    a = await get_assignment_or_404(db, assignment_id)
    enrolled = {r["student_id"] for r in await db.all(
        "SELECT student_id FROM enrollments WHERE class_id = ?", a["class_id"])}
    for rec in body.records:
        if rec.student_id not in enrolled:
            raise HTTPException(422, f"Student {rec.student_id} is not in this class")
    for rec in body.records:
        await upsert_submission(db, assignment_id, rec.student_id, rec.status, rec.note, "teacher")
    return {"ok": True, "saved": len(body.records)}


async def upsert_submission(db, assignment_id, student_id, status, note, updated_by):
    await db.run(
        "INSERT INTO submissions (assignment_id, student_id, status, note, updated_by, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (assignment_id, student_id) DO UPDATE SET "
        "status = excluded.status, note = excluded.note, updated_by = excluded.updated_by, "
        "updated_at = excluded.updated_at",
        assignment_id, student_id, status, note.strip(), updated_by, iso(utc_now()),
    )


# --------------------------------------------------------------------------
# Student views
# --------------------------------------------------------------------------

class MySubmissionIn(BaseModel):
    submitted: bool
    note: str = Field(default="", max_length=200)


@app.get("/api/my/classes")
async def my_classes(user: dict = Depends(student), db=Depends(get_db)):
    classes = await db.all(
        "SELECT c.id, c.name, c.description FROM enrollments e JOIN classes c ON c.id = e.class_id "
        "WHERE e.student_id = ? ORDER BY c.name",
        user["id"],
    )
    for c in classes:
        c["attendance"] = await db.all(
            "SELECT date, status, note FROM attendance WHERE class_id = ? AND student_id = ? "
            "ORDER BY date DESC",
            c["id"], user["id"],
        )
        counts = {"present": 0, "late": 0, "absent": 0, "leave": 0}
        for a in c["attendance"]:
            counts[a["status"]] += 1
        c["attendance_counts"] = counts
        assignments = await db.all(
            "SELECT a.id, a.title, a.description, a.due_date, s.status, s.note, s.updated_by "
            "FROM assignments a LEFT JOIN submissions s "
            "ON s.assignment_id = a.id AND s.student_id = ? WHERE a.class_id = ? "
            "ORDER BY CASE WHEN a.due_date = '' THEN 1 ELSE 0 END, a.due_date DESC, a.id DESC",
            user["id"], c["id"],
        )
        for a in assignments:
            a["status"] = a["status"] or "missing"
            a["note"] = a["note"] or ""
            a["updated_by"] = a["updated_by"] or ""
        c["assignments"] = assignments
    return {"user": user, "classes": classes}


@app.put("/api/my/assignments/{assignment_id}/submission")
async def mark_my_submission(
    assignment_id: int,
    body: MySubmissionIn,
    request: Request,
    user: dict = Depends(student),
    db=Depends(get_db),
):
    a = await get_assignment_or_404(db, assignment_id)
    if not await db.first(
        "SELECT 1 AS ok FROM enrollments WHERE class_id = ? AND student_id = ?",
        a["class_id"], user["id"],
    ):
        raise HTTPException(403, "You are not in this class")
    if body.submitted:
        late = bool(a["due_date"]) and local_today(request) > a["due_date"]
        status = "late" if late else "submitted"
    else:
        status = "missing"
    await upsert_submission(db, assignment_id, user["id"], status, body.note, "student")
    return {"assignment_id": assignment_id, "status": status}


# --------------------------------------------------------------------------
# Cloudflare Workers entry point
# --------------------------------------------------------------------------

try:
    from workers import WorkerEntrypoint  # type: ignore

    class Default(WorkerEntrypoint):
        async def fetch(self, request):
            import asgi  # type: ignore

            return await asgi.fetch(app, request.js_object, self.env)

except ImportError:  # local Python: the app is used directly by the tests
    pass
