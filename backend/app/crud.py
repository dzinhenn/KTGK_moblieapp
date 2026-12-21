import uuid
from collections import Counter
from pathlib import Path
from typing import Any

from sqlmodel import Session, select

from app.core.security import get_password_hash, verify_password
from datetime import UTC, datetime, timedelta

from sqlmodel import col

from app.exam.exam_parser import ExamFormatError, parse_exam_docx
from app.models import (
    Attempt,
    AttemptAnswer,
    Exam,
    Item,
    ItemCreate,
    Option,
    PassageGroup,
    Question,
    User,
    UserCreate,
    UserUpdate,
)


def create_user(*, session: Session, user_create: UserCreate) -> User:
    db_obj = User.model_validate(
        user_create, update={"hashed_password": get_password_hash(user_create.password)}
    )
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def update_user(*, session: Session, db_user: User, user_in: UserUpdate) -> Any:
    user_data = user_in.model_dump(exclude_unset=True)
    extra_data = {}
    if "password" in user_data:
        password = user_data["password"]
        hashed_password = get_password_hash(password)
        extra_data["hashed_password"] = hashed_password
    db_user.sqlmodel_update(user_data, update=extra_data)
    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return db_user


def get_user_by_email(*, session: Session, email: str) -> User | None:
    statement = select(User).where(User.email == email)
    session_user = session.exec(statement).first()
    return session_user


# Dummy hash to use for timing attack prevention when user is not found
# This is an Argon2 hash of a random password, used to ensure constant-time comparison
DUMMY_HASH = "$argon2id$v=19$m=65536,t=3,p=4$MjQyZWE1MzBjYjJlZTI0Yw$YTU4NGM5ZTZmYjE2NzZlZjY0ZWY3ZGRkY2U2OWFjNjk"


def authenticate(*, session: Session, email: str, password: str) -> User | None:
    db_user = get_user_by_email(session=session, email=email)
    if not db_user:
        # Prevent timing attacks by running password verification even when user doesn't exist
        # This ensures the response time is similar whether or not the email exists
        verify_password(password, DUMMY_HASH)
        return None
    verified, updated_password_hash = verify_password(password, db_user.hashed_password)
    if not verified:
        return None
    if updated_password_hash:
        db_user.hashed_password = updated_password_hash
        session.add(db_user)
        session.commit()
        session.refresh(db_user)
    return db_user


def create_item(*, session: Session, item_in: ItemCreate, owner_id: uuid.UUID) -> Item:
    db_item = Item.model_validate(item_in, update={"owner_id": owner_id})
    session.add(db_item)
    session.commit()
    session.refresh(db_item)
    return db_item


# ---- Đề thi TOEIC ----
GRACE_SECONDS = 5  # trễ cho phép khi nộp đúng lúc hết giờ


def _aware(dt: datetime) -> datetime:
    """Database có thể trả về datetime không có múi giờ; coi đó là UTC."""
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _now() -> datetime:
    return datetime.now(UTC)


def import_exam_docx(session: Session, path: str | Path, title: str, owner_id: uuid.UUID) -> Exam:
    """Đọc file, kiểm tra toàn bộ. Nếu có lỗi thì không lưu gì (raise ExamFormatError)."""
    parsed = parse_exam_docx(str(path))  # kiểm tra trước, chưa ghi DB
    exam = Exam(title=title, student_id=parsed.student_id, created_by_id=owner_id)
    session.add(exam)
    session.flush()
    for passage in parsed.passages:
        group = PassageGroup(
            exam_id=exam.id, start_no=passage.start, end_no=passage.end, text=passage.text
        )
        session.add(group)
        session.flush()
        for q in passage.questions:
            question = Question(
                exam_id=exam.id,
                group_id=group.id,
                number=q.number,
                stem=q.stem,
                correct=q.answer,
                hint=q.hint,
                shuffle_question=q.shuffle_question,
                shuffle_answer=q.shuffle_answer,
            )
            session.add(question)
            session.flush()
            for letter, text in zip("ABCD", q.options, strict=True):
                session.add(Option(question_id=question.id, letter=letter, text=text))
    session.commit()
    session.refresh(exam)
    return exam


def publish(session: Session, exam: Exam) -> Exam:
    exam.is_published = True
    exam.published_at = _now()
    session.add(exam)
    session.commit()
    session.refresh(exam)
    return exam


def start_attempt(session: Session, exam: Exam, user_id: uuid.UUID) -> Attempt:
    if not exam.is_published:
        raise PermissionError("Đề chưa được xuất bản")
    now = _now()
    attempt = Attempt(
        exam_id=exam.id, user_id=user_id, started_at=now,
        deadline=now + timedelta(minutes=exam.duration_minutes),
    )
    session.add(attempt)
    session.commit()
    session.refresh(attempt)
    return attempt


def save_choice(session: Session, attempt: Attempt, question_id: uuid.UUID, choice: str | None) -> None:
    if attempt.submitted_at is not None or _now() > _aware(attempt.deadline):
        raise PermissionError("Đã hết giờ hoặc đã nộp bài")
    if choice is not None and choice not in ("A", "B", "C", "D"):
        raise ValueError("Lựa chọn không hợp lệ")
    row = session.exec(
        select(AttemptAnswer).where(
            AttemptAnswer.attempt_id == attempt.id, AttemptAnswer.question_id == question_id
        )
    ).first()
    if row is None:
        row = AttemptAnswer(attempt_id=attempt.id, question_id=question_id, choice=choice)
    else:
        row.choice = choice  # cho phép đổi hoặc hủy lựa chọn trước khi nộp
    session.add(row)
    session.commit()


def submit(session: Session, attempt: Attempt) -> Attempt:
    """Chấm điểm. Nộp sau deadline (kể cả tự động thu bài) vẫn được chấm theo lựa chọn đã lưu."""
    if attempt.submitted_at is not None:
        return attempt
    questions = session.exec(select(Question).where(Question.exam_id == attempt.exam_id)).all()
    answers = {
        a.question_id: a.choice
        for a in session.exec(select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt.id)).all()
    }
    correct = wrong = skipped = 0
    for q in questions:
        choice = answers.get(q.id)
        if choice is None:
            skipped += 1
        elif choice == q.correct:
            correct += 1
        else:
            wrong += 1
    total = len(questions)
    attempt.correct_count = correct
    attempt.wrong_count = wrong
    attempt.skipped_count = skipped
    attempt.score = float(correct)  # điểm = số câu đúng trên tổng số câu
    attempt.submitted_at = _now()
    session.add(attempt)
    session.commit()
    session.refresh(attempt)
    return attempt


def exam_stats(session: Session, exam_id: uuid.UUID) -> dict:
    attempts = session.exec(
        select(Attempt).where(Attempt.exam_id == exam_id, col(Attempt.submitted_at).is_not(None))
    ).all()
    questions = session.exec(select(Question).where(Question.exam_id == exam_id)).all()
    by_id = {q.id: q for q in questions}
    wrong_counter: Counter[uuid.UUID] = Counter()
    for a in attempts:
        for row in session.exec(select(AttemptAnswer).where(AttemptAnswer.attempt_id == a.id)).all():
            q = by_id.get(row.question_id)
            if q and row.choice is not None and row.choice != q.correct:
                wrong_counter[q.id] += 1
    top = [
        {"number": by_id[qid].number, "wrong_count": count, "attempts": len(attempts)}
        for qid, count in wrong_counter.most_common(10)
    ]
    scores = [a.score for a in attempts if a.score is not None]
    total = len(questions)
    # Phân bố: các khoảng 0-9, 10-19, ..., 90-100 (theo số câu đúng)
    buckets = [{"from": start, "to": min(start + 9, total), "count": 0} for start in range(0, total, 10)]
    for score in scores:
        index = min(int(score) // 10, len(buckets) - 1)
        buckets[index]["count"] += 1
    return {
        "attempts": len(attempts),
        "average_score": round(sum(scores) / len(scores), 1) if scores else None,
        "highest_score": max(scores) if scores else None,
        "lowest_score": min(scores) if scores else None,
        "score_distribution": buckets,
        "top_wrong_questions": top,
    }


def _seeded_order(items: list, seed: str) -> list:
    """Hoán vị ổn định theo seed (mã lượt làm), để cùng một lượt làm luôn thấy cùng thứ tự."""
    import random

    rng = random.Random(seed)
    shuffled = items[:]
    rng.shuffle(shuffled)
    return shuffled


def attempt_view(session: Session, attempt: Attempt) -> dict:
    """Đề cho một lượt làm. Khi chưa nộp: không có đáp án đúng.
    Khi đã nộp: có đáp án đúng để xem lại."""
    submitted = attempt.submitted_at is not None
    questions = session.exec(
        select(Question).where(Question.exam_id == attempt.exam_id).order_by(col(Question.number))
    ).all()

    # Hoán vị câu hỏi: chỉ đổi chỗ giữa các câu được phép hoán vị (cờ shuffle_question)
    slots = [i for i, q in enumerate(questions) if q.shuffle_question]
    movable = _seeded_order([questions[i] for i in slots], str(attempt.id))
    ordered = list(questions)
    for slot, q in zip(slots, movable, strict=True):
        ordered[slot] = q

    choices = {
        a.question_id: a.choice
        for a in session.exec(select(AttemptAnswer).where(AttemptAnswer.attempt_id == attempt.id)).all()
    }
    items = []
    for position, q in enumerate(ordered, start=1):
        options = session.exec(select(Option).where(Option.question_id == q.id)).all()
        by_letter = {o.letter: o for o in options}
        # Hoán vị đáp án: thứ tự hiển thị đổi, nhưng mã gốc A-D vẫn dùng để chấm
        letters = list("ABCD")
        display = _seeded_order(letters, f"{attempt.id}-{q.id}") if q.shuffle_answer else letters
        shown = []
        for label, original in zip("ABCD", display, strict=True):
            entry = {"key": original, "label": label, "text": by_letter[original].text}
            shown.append(entry)
        group = session.get(PassageGroup, q.group_id) if q.group_id else None
        item = {
            "question_id": str(q.id),
            "position": position,
            "number": q.number,
            "passage": group.text if group else None,
            "stem": q.stem,
            "options": shown,
            "choice": choices.get(q.id),
        }
        if submitted:
            item["correct"] = q.correct
            item["hint"] = q.hint
        items.append(item)
    return {
        "attempt_id": str(attempt.id),
        "exam_id": str(attempt.exam_id),
        "deadline": _aware(attempt.deadline).isoformat(),
        "submitted": submitted,
        "score": attempt.score,
        "questions": items,
    }


def user_attempts(session: Session, user_id: uuid.UUID) -> list[dict]:
    rows = session.exec(
        select(Attempt).where(Attempt.user_id == user_id).order_by(col(Attempt.started_at).desc())
    ).all()
    out = []
    for a in rows:
        exam = session.get(Exam, a.exam_id)
        out.append({
            "attempt_id": str(a.id),
            "exam_id": str(a.exam_id),
            "exam_title": exam.title if exam else "",
            "submitted": a.submitted_at is not None,
            "score": a.score,
            "correct": a.correct_count,
            "wrong": a.wrong_count,
            "skipped": a.skipped_count,
            "started_at": _aware(a.started_at).isoformat(),
        })
    return out

