import tempfile
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel
from sqlmodel import col, select

from app import crud
from app.api.deps import CurrentUser, SessionDep, get_current_active_superuser
from app.exam.exam_parser import ExamFormatError
from app.models import Attempt, Exam, Option, Question

router = APIRouter(prefix="/exams", tags=["exams"])


class QuestionUpdate(BaseModel):
    stem: str | None = None
    hint: str | None = None
    correct: str | None = None
    options: list[str] | None = None  # đúng 4 phần tử: A, B, C, D


class ChoiceIn(BaseModel):
    choice: str | None = None


class AnswerItem(BaseModel):
    question_id: uuid.UUID
    choice: str | None = None


class BulkAnswers(BaseModel):
    answers: list[AnswerItem]


@router.post("/import", dependencies=[Depends(get_current_active_superuser)])
async def import_exam(session: SessionDep, current_user: CurrentUser, file: UploadFile, title: str = "") -> dict:
    if not (file.filename or "").lower().endswith(".docx"):
        raise HTTPException(status_code=400, detail="Chỉ nhận file .docx")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "exam.docx"
        path.write_bytes(await file.read())
        try:
            exam = crud.import_exam_docx(session, path, title or file.filename or "Đề thi", current_user.id)
        except ExamFormatError as err:
            raise HTTPException(status_code=422, detail={"detail": "File sai định dạng, chưa lưu", "errors": err.errors})
    return {"id": str(exam.id), "title": exam.title, "student_id": exam.student_id, "is_published": exam.is_published}


@router.get("/manage", dependencies=[Depends(get_current_active_superuser)])
def list_all_for_lecturer(session: SessionDep) -> list[dict]:
    """Danh sách mọi đề (cả nháp) cho giảng viên."""
    exams = session.exec(select(Exam).order_by(col(Exam.created_at).desc())).all()
    out = []
    for e in exams:
        count = len(session.exec(select(Question).where(Question.exam_id == e.id)).all())
        submitted = session.exec(
            select(Attempt).where(Attempt.exam_id == e.id, col(Attempt.submitted_at).is_not(None))
        ).all()
        scores = [a.score for a in submitted if a.score is not None]
        out.append({
            "id": str(e.id), "title": e.title, "student_id": e.student_id,
            "is_published": e.is_published, "duration_minutes": e.duration_minutes,
            "question_count": count,
            "attempts": len(submitted),
            "average_score": round(sum(scores) / len(scores), 1) if scores else None,
        })
    return out


@router.get("", response_model=None)
def list_published(session: SessionDep, current_user: CurrentUser) -> list[dict]:
    exams = session.exec(select(Exam).where(Exam.is_published == True)).all()  # noqa: E712
    out = []
    for e in exams:
        count = len(session.exec(select(Question).where(Question.exam_id == e.id)).all())
        out.append({"id": str(e.id), "title": e.title, "duration_minutes": e.duration_minutes, "question_count": count})
    return out


@router.get("/{exam_id}/preview", dependencies=[Depends(get_current_active_superuser)])
def preview(exam_id: uuid.UUID, session: SessionDep) -> dict:
    exam = session.get(Exam, exam_id)
    if not exam:
        raise HTTPException(404, "Không tìm thấy đề")
    questions = session.exec(select(Question).where(Question.exam_id == exam.id).order_by(col(Question.number))).all()
    items = []
    for q in questions:
        opts = session.exec(select(Option).where(Option.question_id == q.id).order_by(col(Option.letter))).all()
        items.append({
            "id": str(q.id), "number": q.number, "stem": q.stem, "hint": q.hint,
            "correct": q.correct, "options": [{"letter": o.letter, "text": o.text} for o in opts],
        })
    return {"id": str(exam.id), "title": exam.title, "is_published": exam.is_published, "questions": items}


@router.patch("/questions/{question_id}", dependencies=[Depends(get_current_active_superuser)])
def update_question(question_id: uuid.UUID, body: QuestionUpdate, session: SessionDep) -> dict:
    q = session.get(Question, question_id)
    if not q:
        raise HTTPException(404, "Không tìm thấy câu hỏi")
    exam = session.get(Exam, q.exam_id)
    if exam and exam.is_published:
        raise HTTPException(409, "Đề đã xuất bản, không sửa được nội dung")
    if body.correct is not None:
        if body.correct not in ("A", "B", "C", "D"):
            raise HTTPException(422, "Đáp án đúng phải là A, B, C hoặc D")
        q.correct = body.correct
    if body.stem is not None:
        q.stem = body.stem
    if body.hint is not None:
        q.hint = body.hint
    if body.options is not None:
        if len(body.options) != 4 or any(not o.strip() for o in body.options):
            raise HTTPException(422, "Cần đủ 4 lựa chọn, không được rỗng")
        for opt, text in zip(session.exec(select(Option).where(Option.question_id == q.id).order_by(col(Option.letter))).all(), body.options, strict=True):
            opt.text = text
            session.add(opt)
    session.add(q)
    session.commit()
    return {"id": str(q.id), "number": q.number}


@router.post("/{exam_id}/publish", dependencies=[Depends(get_current_active_superuser)])
def publish_exam(exam_id: uuid.UUID, session: SessionDep) -> dict:
    exam = session.get(Exam, exam_id)
    if not exam:
        raise HTTPException(404, "Không tìm thấy đề")
    crud.publish(session, exam)
    return {"id": str(exam.id), "is_published": exam.is_published}


@router.post("/{exam_id}/attempts")
def start_attempt(exam_id: uuid.UUID, session: SessionDep, current_user: CurrentUser) -> dict:
    exam = session.get(Exam, exam_id)
    if not exam:
        raise HTTPException(404, "Không tìm thấy đề")
    try:
        attempt = crud.start_attempt(session, exam, current_user.id)
    except PermissionError as err:
        raise HTTPException(403, str(err))
    return {"attempt_id": str(attempt.id), "deadline": attempt.deadline.isoformat(), "duration_minutes": exam.duration_minutes}


@router.get("/attempts/mine")
def my_attempts(session: SessionDep, current_user: CurrentUser) -> list[dict]:
    return crud.user_attempts(session, current_user.id)


@router.get("/attempts/{attempt_id}")
def get_attempt(attempt_id: uuid.UUID, session: SessionDep, current_user: CurrentUser) -> dict:
    attempt = session.get(Attempt, attempt_id)
    if not attempt or attempt.user_id != current_user.id:
        raise HTTPException(404, "Không tìm thấy bài làm")
    return crud.attempt_view(session, attempt)


@router.put("/attempts/{attempt_id}/answers")
def save_answers(attempt_id: uuid.UUID, body: BulkAnswers, session: SessionDep, current_user: CurrentUser) -> dict:
    attempt = session.get(Attempt, attempt_id)
    if not attempt or attempt.user_id != current_user.id:
        raise HTTPException(404, "Không tìm thấy bài làm")
    try:
        for item in body.answers:
            crud.save_choice(session, attempt, item.question_id, item.choice)
    except PermissionError as err:
        raise HTTPException(403, str(err))
    except ValueError as err:
        raise HTTPException(422, str(err))
    return {"saved": len(body.answers)}


@router.put("/attempts/{attempt_id}/answers/{question_id}")
def save_answer(attempt_id: uuid.UUID, question_id: uuid.UUID, body: ChoiceIn, session: SessionDep, current_user: CurrentUser) -> dict:
    attempt = session.get(Attempt, attempt_id)
    if not attempt or attempt.user_id != current_user.id:
        raise HTTPException(404, "Không tìm thấy bài làm")
    try:
        crud.save_choice(session, attempt, question_id, body.choice)
    except PermissionError as err:
        raise HTTPException(403, str(err))
    except ValueError as err:
        raise HTTPException(422, str(err))
    return {"saved": True}


@router.post("/attempts/{attempt_id}/submit")
def submit_attempt(attempt_id: uuid.UUID, session: SessionDep, current_user: CurrentUser) -> dict:
    attempt = session.get(Attempt, attempt_id)
    if not attempt or attempt.user_id != current_user.id:
        raise HTTPException(404, "Không tìm thấy bài làm")
    attempt = crud.submit(session, attempt)
    return {
        "correct": attempt.correct_count, "wrong": attempt.wrong_count,
        "skipped": attempt.skipped_count, "score": attempt.score,
    }


@router.get("/{exam_id}/stats", dependencies=[Depends(get_current_active_superuser)])
def stats(exam_id: uuid.UUID, session: SessionDep) -> dict:
    return crud.exam_stats(session, exam_id)
