"""API tests. They run the FastAPI app in plain Python with SQLite instead of D1.

Run with:  uv run pytest
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import worker
from db import SQLiteDatabase

SCHEMA = (Path(__file__).parent.parent / "migrations" / "0001_init.sql").read_text()
SETUP_CODE = "test-setup-code"


@pytest.fixture
def db():
    database = SQLiteDatabase()
    database.apply_schema(SCHEMA)
    worker.app.state.db = database
    worker.app.state.settings = {"SETUP_CODE": SETUP_CODE, "UTC_OFFSET_HOURS": "8"}
    return database


def client():
    return TestClient(worker.app)


@pytest.fixture
def teacher(db):
    c = client()
    r = c.post("/api/setup", json={
        "setup_code": SETUP_CODE, "username": "teacher1", "name": "Ms. Lin", "password": "teacherpass",
    })
    assert r.status_code == 200, r.text
    return c


def login(username, password):
    c = client()
    r = c.post("/api/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return c


def make_class_with_students(teacher, name="Math A", students=("amy", "ben")):
    cls = teacher.post("/api/classes", json={"name": name}).json()
    ids = {}
    for u in students:
        r = teacher.post(f"/api/classes/{cls['id']}/students",
                         json={"username": u, "name": u.title(), "password": "secret1"})
        assert r.status_code == 200, r.text
        ids[u] = r.json()["id"]
    return cls, ids


# --- setup and login -------------------------------------------------------

def test_setup_needs_correct_code_and_runs_once(db):
    c = client()
    assert c.get("/api/status").json() == {"needs_setup": True}
    bad = c.post("/api/setup", json={"setup_code": "wrong", "username": "teach1", "name": "T", "password": "longenough"})
    assert bad.status_code == 403
    ok = c.post("/api/setup", json={"setup_code": SETUP_CODE, "username": "teach1", "name": "T", "password": "longenough"})
    assert ok.status_code == 200
    again = c.post("/api/setup", json={"setup_code": SETUP_CODE, "username": "teach2", "name": "T", "password": "longenough"})
    assert again.status_code == 409
    assert c.get("/api/status").json() == {"needs_setup": False}


def test_setup_refused_without_configured_code(db):
    worker.app.state.settings = {}
    r = client().post("/api/setup", json={"setup_code": "", "username": "teach1", "name": "T", "password": "longenough"})
    assert r.status_code == 503


def test_login_logout_and_wrong_password(teacher):
    assert client().post("/api/login", json={"username": "teacher1", "password": "nope"}).status_code == 401
    c = login("teacher1", "teacherpass")
    assert c.get("/api/me").json()["role"] == "teacher"
    c.post("/api/logout")
    assert c.get("/api/me").status_code == 401


def test_requires_login(db):
    assert client().get("/api/classes").status_code == 401


def test_change_password(teacher):
    r = teacher.post("/api/me/password", json={"old_password": "wrong", "new_password": "newpass123"})
    assert r.status_code == 400
    r = teacher.post("/api/me/password", json={"old_password": "teacherpass", "new_password": "newpass123"})
    assert r.status_code == 200
    login("teacher1", "newpass123")


# --- classes and students --------------------------------------------------

def test_teacher_manages_classes_and_students(teacher):
    cls, ids = make_class_with_students(teacher)
    assert [c["student_count"] for c in teacher.get("/api/classes").json()] == [2]

    # Existing student can join a second class without a password.
    other = teacher.post("/api/classes", json={"name": "English B"}).json()
    r = teacher.post(f"/api/classes/{other['id']}/students", json={"username": "amy"})
    assert r.status_code == 200 and r.json()["created"] is False

    # New username without name/password is rejected.
    r = teacher.post(f"/api/classes/{other['id']}/students", json={"username": "nobody"})
    assert r.status_code == 422

    # Duplicate username for a new teacher is rejected.
    assert teacher.post("/api/teachers", json={"username": "amy", "name": "X", "password": "longenough"}).status_code == 409

    teacher.put(f"/api/classes/{cls['id']}", json={"name": "Math A+", "description": "Room 3"})
    assert teacher.get(f"/api/classes/{cls['id']}").json()["name"] == "Math A+"

    teacher.delete(f"/api/classes/{cls['id']}/students/{ids['ben']}")
    assert [s["username"] for s in teacher.get(f"/api/classes/{cls['id']}/students").json()] == ["amy"]

    students = {s["username"]: s for s in teacher.get("/api/students").json()}
    assert students["amy"]["class_count"] == 2

    teacher.delete(f"/api/classes/{cls['id']}")
    assert teacher.get(f"/api/classes/{cls['id']}").status_code == 404
    login("amy", "secret1")  # account survives class deletion


def test_reset_student_password(teacher):
    _, ids = make_class_with_students(teacher)
    amy = login("amy", "secret1")
    teacher.put(f"/api/students/{ids['amy']}", json={"new_password": "fresh99"})
    assert amy.get("/api/me").status_code == 401  # old session ended
    login("amy", "fresh99")


def test_students_cannot_use_teacher_routes(teacher):
    make_class_with_students(teacher)
    amy = login("amy", "secret1")
    assert amy.get("/api/classes").status_code == 403
    assert amy.get("/api/students").status_code == 403
    assert amy.post("/api/classes", json={"name": "X"}).status_code == 403


# --- attendance ------------------------------------------------------------

def test_attendance_save_overwrite_and_summary(teacher):
    cls, ids = make_class_with_students(teacher)
    url = f"/api/classes/{cls['id']}/attendance"

    day = teacher.get(url, params={"date": "2026-12-01"}).json()
    assert {r["status"] for r in day["records"]} == {"present"}
    assert not any(r["recorded"] for r in day["records"])

    teacher.put(url, json={"date": "2026-12-01", "records": [
        {"student_id": ids["amy"], "status": "late", "note": "bus"},
        {"student_id": ids["ben"], "status": "absent"},
    ]})
    teacher.put(url, json={"date": "2026-12-01", "records": [
        {"student_id": ids["amy"], "status": "present"},
    ]})
    teacher.put(url, json={"date": "2026-12-02", "records": [
        {"student_id": ids["amy"], "status": "leave"},
        {"student_id": ids["ben"], "status": "present"},
    ]})

    day = {r["username"]: r for r in teacher.get(url, params={"date": "2026-12-01"}).json()["records"]}
    assert day["amy"]["status"] == "present" and day["amy"]["recorded"]
    assert day["ben"]["status"] == "absent"

    summary = teacher.get(f"{url}/summary").json()
    assert summary["days_recorded"] == 2
    rows = {s["username"]: s for s in summary["students"]}
    assert (rows["amy"]["present"], rows["amy"]["leave"]) == (1, 1)
    assert (rows["ben"]["present"], rows["ben"]["absent"]) == (1, 1)


def test_attendance_rejects_students_outside_class(teacher):
    cls, _ = make_class_with_students(teacher)
    _, other_ids = make_class_with_students(teacher, "Other", ("cat",))
    r = teacher.put(f"/api/classes/{cls['id']}/attendance", json={
        "date": "2026-12-01", "records": [{"student_id": other_ids["cat"], "status": "present"}]})
    assert r.status_code == 422
    r = teacher.get(f"/api/classes/{cls['id']}/attendance", params={"date": "12/01/2026"})
    assert r.status_code == 422


# --- assignments and submissions -------------------------------------------

def test_assignments_and_teacher_marks_submissions(teacher):
    cls, ids = make_class_with_students(teacher)
    a = teacher.post(f"/api/classes/{cls['id']}/assignments",
                     json={"title": "Worksheet 1", "due_date": "2026-12-10"}).json()
    subs = teacher.get(f"/api/assignments/{a['id']}/submissions").json()
    assert {r["status"] for r in subs["records"]} == {"missing"}

    teacher.put(f"/api/assignments/{a['id']}/submissions", json={"records": [
        {"student_id": ids["amy"], "status": "submitted"},
        {"student_id": ids["ben"], "status": "late", "note": "1 day late"},
    ]})
    listed = teacher.get(f"/api/classes/{cls['id']}/assignments").json()
    assert (listed[0]["done_count"], listed[0]["student_count"]) == (2, 2)

    teacher.put(f"/api/assignments/{a['id']}", json={"title": "Worksheet 1 (v2)", "due_date": ""})
    subs = teacher.get(f"/api/assignments/{a['id']}/submissions").json()
    assert subs["assignment"]["title"] == "Worksheet 1 (v2)"
    assert {r["updated_by"] for r in subs["records"]} == {"teacher"}

    teacher.delete(f"/api/assignments/{a['id']}")
    assert teacher.get(f"/api/classes/{cls['id']}/assignments").json() == []


def test_student_marks_own_homework_and_late_after_due_date(teacher):
    cls, ids = make_class_with_students(teacher)
    future = teacher.post(f"/api/classes/{cls['id']}/assignments",
                          json={"title": "Future", "due_date": "2999-01-01"}).json()
    past = teacher.post(f"/api/classes/{cls['id']}/assignments",
                        json={"title": "Past", "due_date": "2000-01-01"}).json()
    no_due = teacher.post(f"/api/classes/{cls['id']}/assignments", json={"title": "Anytime"}).json()

    amy = login("amy", "secret1")
    assert amy.put(f"/api/my/assignments/{future['id']}/submission", json={"submitted": True}).json()["status"] == "submitted"
    assert amy.put(f"/api/my/assignments/{past['id']}/submission", json={"submitted": True}).json()["status"] == "late"
    assert amy.put(f"/api/my/assignments/{no_due['id']}/submission", json={"submitted": True}).json()["status"] == "submitted"
    assert amy.put(f"/api/my/assignments/{no_due['id']}/submission", json={"submitted": False}).json()["status"] == "missing"

    subs = {r["username"]: r for r in teacher.get(f"/api/assignments/{past['id']}/submissions").json()["records"]}
    assert subs["amy"]["status"] == "late" and subs["amy"]["updated_by"] == "student"

    # Teacher can override what the student set.
    teacher.put(f"/api/assignments/{past['id']}/submissions",
                json={"records": [{"student_id": ids["amy"], "status": "submitted"}]})
    subs = {r["username"]: r for r in teacher.get(f"/api/assignments/{past['id']}/submissions").json()["records"]}
    assert subs["amy"]["status"] == "submitted" and subs["amy"]["updated_by"] == "teacher"


def test_student_sees_only_own_records(teacher):
    cls, ids = make_class_with_students(teacher)
    teacher.put(f"/api/classes/{cls['id']}/attendance", json={"date": "2026-12-01", "records": [
        {"student_id": ids["amy"], "status": "late"},
        {"student_id": ids["ben"], "status": "absent"},
    ]})
    a = teacher.post(f"/api/classes/{cls['id']}/assignments", json={"title": "HW"}).json()
    teacher.put(f"/api/assignments/{a['id']}/submissions",
                json={"records": [{"student_id": ids["ben"], "status": "submitted"}]})

    amy = login("amy", "secret1")
    data = amy.get("/api/my/classes").json()
    assert len(data["classes"]) == 1
    c = data["classes"][0]
    assert [x["status"] for x in c["attendance"]] == ["late"]
    assert c["attendance_counts"]["late"] == 1 and c["attendance_counts"]["absent"] == 0
    assert c["assignments"][0]["status"] == "missing"  # Ben's "submitted" is not Amy's

    # A student cannot mark homework in a class they are not in.
    other, _ = make_class_with_students(teacher, "Other", ("cat",))
    hw = teacher.post(f"/api/classes/{other['id']}/assignments", json={"title": "X"}).json()
    assert amy.put(f"/api/my/assignments/{hw['id']}/submission", json={"submitted": True}).status_code == 403


def test_teacher_cannot_use_student_routes(teacher):
    assert teacher.get("/api/my/classes").status_code == 403


# --- Cloudflare runtime constraint ----------------------------------------

def test_all_routes_and_dependencies_are_async():
    """Cloudflare Python Workers cannot start threads, and FastAPI runs every
    plain `def` route or dependency in a thread. So all of them must be async."""
    import inspect

    from fastapi.routing import APIRoute

    def walk(dependant, where):
        for dep in dependant.dependencies:
            if dep.call is not None:
                assert inspect.iscoroutinefunction(dep.call), f"{dep.call.__name__} (used by {where}) must be async"
            walk(dep, where)

    for route in worker.app.routes:
        if isinstance(route, APIRoute):
            assert inspect.iscoroutinefunction(route.endpoint), f"{route.path} must be async"
            walk(route.dependant, route.path)


def test_d1_adapter_accepts_python_dict_rows():
    """Cloudflare's Python runtime returns D1 rows as Python dicts."""
    import asyncio

    from db import D1Database

    class FakeStatement:
        def __init__(self, rows):
            self.rows = rows
            self.bound = ()

        def bind(self, *params):
            self.bound = params
            return self

        async def all(self):
            return {"results": self.rows, "success": True}

        async def first(self):
            return self.rows[0] if self.rows else None

        async def run(self):
            return {"success": True}

    class FakeBinding:
        def __init__(self, rows):
            self.rows = rows

        def prepare(self, sql):
            return FakeStatement(self.rows)

    async def check():
        db = D1Database(FakeBinding([{"n": 0}, {"n": 5}]))
        assert await db.first("SELECT COUNT(*) AS n FROM users") == {"n": 0}
        assert await db.all("SELECT n FROM t WHERE x = ?", 1) == [{"n": 0}, {"n": 5}]
        assert await db.first("SELECT 1", 1) is not None
        assert await D1Database(FakeBinding([])).first("SELECT 1") is None
        await db.run("DELETE FROM t")

    asyncio.run(check())
