import shutil
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import docx
import pytest
from sqlmodel import Session, SQLModel, create_engine

from app import crud as service
from app.exam.exam_parser import ExamFormatError
from app.models import Attempt, Exam  # noqa: F401  (đăng ký bảng)
from app.models import User

GOOD = Path("/home/claude/toeic/2386400002_reading_v06.docx")


@pytest.fixture()
def session():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        owner = User(email="gv@example.com", hashed_password="x", is_superuser=True)
        student = User(email="sv@example.com", hashed_password="x")
        s.add(owner)
        s.add(student)
        s.commit()
        s.refresh(owner)
        s.refresh(student)
        s.owner_id = owner.id
        s.student_id = student.id
        yield s


def test_import_good_file_saves_all(session):
    exam = service.import_exam_docx(session, GOOD, "TOEIC Reading v06", session.owner_id)
    from sqlmodel import select
    from app.models import Question, Option, PassageGroup
    assert len(session.exec(select(Question).where(Question.exam_id == exam.id)).all()) == 100
    assert len(session.exec(select(Option).join(Question).where(Question.exam_id == exam.id)).all()) == 400
    assert len(session.exec(select(PassageGroup).where(PassageGroup.exam_id == exam.id)).all()) == 49


def test_bad_file_saves_nothing(session, tmp_path):
    d = docx.Document(GOOD)
    for para in list(d.paragraphs):
        if para.text.startswith("[2386400002_DAPANDUNG_110]"):
            para._element.getparent().remove(para._element)
    bad = tmp_path / "bad.docx"
    d.save(bad)
    from sqlmodel import select
    with pytest.raises(ExamFormatError):
        service.import_exam_docx(session, bad, "bad", session.owner_id)
    assert session.exec(select(Exam)).all() == []


def test_unpublished_exam_cannot_be_started(session):
    exam = service.import_exam_docx(session, GOOD, "t", session.owner_id)
    with pytest.raises(PermissionError):
        service.start_attempt(session, exam, session.student_id)


def test_full_attempt_grading_and_stats(session):
    exam = service.import_exam_docx(session, GOOD, "t", session.owner_id)
    service.publish(session, exam)
    from sqlmodel import select
    from app.models import Question
    questions = session.exec(select(Question).where(Question.exam_id == exam.id).order_by(Question.number)).all()

    attempt = service.start_attempt(session, exam, session.student_id)
    # Trả đúng 60 câu, sai 20 câu, bỏ 20 câu
    for i, q in enumerate(questions):
        if i < 60:
            service.save_choice(session, attempt, q.id, q.correct)
        elif i < 80:
            wrong = next(c for c in "ABCD" if c != q.correct)
            service.save_choice(session, attempt, q.id, wrong)
    attempt = service.submit(session, attempt)
    assert (attempt.correct_count, attempt.wrong_count, attempt.skipped_count) == (60, 20, 20)
    assert attempt.score == 60.0

    stats = service.exam_stats(session, exam.id)
    assert stats["attempts"] == 1
    assert stats["average_score"] == 60.0
    assert len(stats["top_wrong_questions"]) == 10


def test_choice_can_be_changed_and_cleared_before_submit(session):
    exam = service.import_exam_docx(session, GOOD, "t", session.owner_id)
    service.publish(session, exam)
    from sqlmodel import select
    from app.models import Question
    q = session.exec(select(Question).where(Question.exam_id == exam.id, Question.number == 101)).one()
    attempt = service.start_attempt(session, exam, session.student_id)
    service.save_choice(session, attempt, q.id, "A")
    service.save_choice(session, attempt, q.id, None)  # hủy lựa chọn
    service.save_choice(session, attempt, q.id, q.correct)
    attempt = service.submit(session, attempt)
    assert attempt.correct_count == 1 and attempt.skipped_count == 99


def test_submit_after_deadline_is_blocked_for_new_answers_but_grades_saved(session):
    exam = service.import_exam_docx(session, GOOD, "t", session.owner_id)
    service.publish(session, exam)
    from sqlmodel import select
    from app.models import Question
    q = session.exec(select(Question).where(Question.exam_id == exam.id, Question.number == 101)).one()
    attempt = service.start_attempt(session, exam, session.student_id)
    service.save_choice(session, attempt, q.id, q.correct)
    attempt.deadline = datetime.now(UTC) - timedelta(seconds=1)  # hết giờ
    session.add(attempt); session.commit()
    with pytest.raises(PermissionError):
        service.save_choice(session, attempt, q.id, "A")
    attempt = service.submit(session, attempt)  # tự thu bài vẫn chấm đáp án đã lưu
    assert attempt.correct_count == 1
