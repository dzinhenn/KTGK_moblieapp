import uuid
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.api.deps import get_current_user, get_db, get_current_active_superuser
from app.api.routes.exams import router
from app.models import User

GOOD = Path("/home/claude/toeic/2386400002_reading_v06.docx")


def build(owner_is_super: bool, user: User, session: Session):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_current_user] = lambda: user
    if owner_is_super:
        app.dependency_overrides[get_current_active_superuser] = lambda: user
    else:
        from fastapi import HTTPException
        def deny():
            raise HTTPException(403, "The user doesn't have enough privileges")
        app.dependency_overrides[get_current_active_superuser] = deny
    return TestClient(app)


@pytest.fixture()
def env():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    s = Session(engine)
    gv = User(email="gv@example.com", hashed_password="x", is_superuser=True)
    sv = User(email="sv@example.com", hashed_password="x")
    s.add(gv); s.add(sv); s.commit(); s.refresh(gv); s.refresh(sv)
    yield s, gv, sv
    s.close()


def test_full_api_flow(env):
    s, gv, sv = env
    lecturer = build(True, gv, s)
    student = build(False, sv, s)

    # Giảng viên import file đúng
    with GOOD.open("rb") as f:
        r = lecturer.post("/exams/import", files={"file": ("reading.docx", f, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
    assert r.status_code == 200, r.text
    exam_id = r.json()["id"]

    # Chưa xuất bản thì sinh viên không thấy và không thi được
    assert student.get("/exams").json() == []
    assert student.post(f"/exams/{exam_id}/attempts").status_code == 403

    # Xem trước và sửa một câu
    preview = lecturer.get(f"/exams/{exam_id}/preview").json()
    q101 = preview["questions"][0]
    assert lecturer.patch(f"/exams/questions/{q101['id']}", json={"hint": "gợi ý mới"}).status_code == 200
    assert lecturer.patch(f"/exams/questions/{q101['id']}", json={"correct": "Z"}).status_code == 422

    # Xuất bản
    assert lecturer.post(f"/exams/{exam_id}/publish").json()["is_published"] is True
    listed = student.get("/exams").json()
    assert listed[0]["question_count"] == 100

    # Sinh viên làm bài: trả lời đúng hết
    attempt = student.post(f"/exams/{exam_id}/attempts").json()
    for q in preview["questions"]:
        assert student.put(f"/exams/attempts/{attempt['attempt_id']}/answers/{q['id']}", json={"choice": q["correct"]}).status_code == 200
    result = student.post(f"/exams/attempts/{attempt['attempt_id']}/submit").json()
    assert result == {"correct": 100, "wrong": 0, "skipped": 0, "score": 100.0}

    stats = lecturer.get(f"/exams/{exam_id}/stats").json()
    assert stats["attempts"] == 1 and stats["average_score"] == 100.0


def test_attempt_view_hides_answers_until_submit_and_grades_shuffled_options(env):
    s, gv, sv = env
    lecturer = build(True, gv, s)
    student = build(False, sv, s)
    with GOOD.open("rb") as f:
        exam_id = lecturer.post("/exams/import", files={"file": ("r.docx", f, "application/octet-stream")}).json()["id"]
    lecturer.post(f"/exams/{exam_id}/publish")
    preview = lecturer.get(f"/exams/{exam_id}/preview").json()["questions"]
    correct_by_id = {q["id"]: q["correct"] for q in preview}

    attempt_id = student.post(f"/exams/{exam_id}/attempts").json()["attempt_id"]
    view = student.get(f"/exams/attempts/{attempt_id}").json()
    assert len(view["questions"]) == 100
    first = view["questions"][0]
    assert "correct" not in first and "hint" not in first
    # Các lựa chọn luôn có đủ A-D gốc và nhãn hiển thị
    assert sorted(o["key"] for o in first["options"]) == ["A", "B", "C", "D"]
    assert [o["label"] for o in first["options"]] == ["A", "B", "C", "D"]

    # Chọn theo mã gốc (key) của đúng đáp án: phải được chấm đúng dù hiển thị bị hoán vị
    answers = [{"question_id": q["question_id"], "choice": correct_by_id[q["question_id"]]} for q in view["questions"]]
    assert student.put(f"/exams/attempts/{attempt_id}/answers", json={"answers": answers}).json() == {"saved": 100}
    result = student.post(f"/exams/attempts/{attempt_id}/submit").json()
    assert result["correct"] == 100

    reviewed = student.get(f"/exams/attempts/{attempt_id}").json()
    assert reviewed["submitted"] is True
    assert all("correct" in q for q in reviewed["questions"])

    # Sau khi nộp không được đổi đáp án
    assert student.put(f"/exams/attempts/{attempt_id}/answers", json={"answers": answers[:1]}).status_code == 403


def test_published_exam_cannot_be_edited(env):
    s, gv, sv = env
    lecturer = build(True, gv, s)
    with GOOD.open("rb") as f:
        exam_id = lecturer.post("/exams/import", files={"file": ("r.docx", f, "application/octet-stream")}).json()["id"]
    q = lecturer.get(f"/exams/{exam_id}/preview").json()["questions"][0]
    lecturer.post(f"/exams/{exam_id}/publish")
    assert lecturer.patch(f"/exams/questions/{q['id']}", json={"hint": "x"}).status_code == 409


def test_my_attempts_and_detailed_stats(env):
    s, gv, sv = env
    lecturer = build(True, gv, s)
    student = build(False, sv, s)
    with GOOD.open("rb") as f:
        exam_id = lecturer.post("/exams/import", params={"title": "TOEIC Reading v06"}, files={"file": ("r.docx", f, "application/octet-stream")}).json()["id"]
    lecturer.post(f"/exams/{exam_id}/publish")
    questions = lecturer.get(f"/exams/{exam_id}/preview").json()["questions"]
    attempt_id = student.post(f"/exams/{exam_id}/attempts").json()["attempt_id"]
    # Trả đúng 30 câu đầu, còn lại bỏ trống
    answers = [{"question_id": q["id"], "choice": q["correct"]} for q in questions[:30]]
    student.put(f"/exams/attempts/{attempt_id}/answers", json={"answers": answers})
    student.post(f"/exams/attempts/{attempt_id}/submit")

    mine = student.get("/exams/attempts/mine").json()
    assert mine[0]["exam_title"] == "TOEIC Reading v06" and mine[0]["score"] == 30.0

    stats = lecturer.get(f"/exams/{exam_id}/stats").json()
    assert stats["highest_score"] == 30.0 and stats["lowest_score"] == 30.0
    dist = stats["score_distribution"]
    assert len(dist) == 10
    assert dist[3]["count"] == 1  # 30 câu đúng nằm trong khoảng 30-39
    assert sum(b["count"] for b in dist) == 1
