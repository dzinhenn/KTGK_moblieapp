"""Đọc file .docx đề thi có tag và kiểm tra định dạng.

Mỗi thẻ có dạng: [<MãSinhViên>_<TÊN_THẺ>] nội dung
Các thẻ cho một câu hỏi n:
  CAU_n, LUACHON_n_A..D, DAPANDUNG_n, GOIY_n, HOANVICAUHOI_n, HOANVICAUTRALOI_n
Đoạn văn dùng chung cho nhiều câu: DOANVAN_a-b (a..b là khoảng số câu).
Nếu có bất kỳ lỗi nào, toàn bộ file bị từ chối (ExamFormatError), không lưu gì.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import docx

TAG_RE = re.compile(r"^\[(\d{10})_([A-Z0-9_\-]+)\]\s?(.*)$", re.DOTALL)
GROUP_RE = re.compile(r"^(\d+)-(\d+)$")


class ExamFormatError(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


@dataclass
class ParsedQuestion:
    number: int
    stem: str
    options: list[str]
    answer: str
    hint: str
    shuffle_question: bool
    shuffle_answer: bool


@dataclass
class ParsedPassage:
    start: int
    end: int
    text: str
    questions: list[ParsedQuestion] = field(default_factory=list)


@dataclass
class ParsedExam:
    student_id: str
    passages: list[ParsedPassage]

    @property
    def questions(self) -> list[ParsedQuestion]:
        return [q for p in self.passages for q in p.questions]


def _read_tags(path: str) -> list[tuple[str, str, str]]:
    document = docx.Document(path)
    found: list[tuple[str, str, str]] = []
    for para in document.paragraphs:
        m = TAG_RE.match(para.text.strip())
        if m:  # đoạn văn không phải thẻ (tiêu đề, ghi chú) được bỏ qua
            found.append((m.group(1), m.group(2), m.group(3).strip()))
    return found


def parse_exam_docx(path: str) -> ParsedExam:
    errors: list[str] = []
    raw = _read_tags(path)
    if not raw:
        raise ExamFormatError(["File không có thẻ nào theo định dạng [MãSV_TÊN]"])
    student_id = raw[0][0]
    tags: list[tuple[str, str]] = []
    for sid, name, content in raw:
        if sid != student_id:
            errors.append(f"Thẻ [{sid}_{name}] không cùng mã sinh viên {student_id}")
            continue
        tags.append((name, content))

    values: dict[str, str] = {}
    passage_defs: list[tuple[int, int, str]] = []
    for name, content in tags:
        if name.startswith("DOANVAN_"):
            m = GROUP_RE.match(name[len("DOANVAN_"):])
            if not m:
                errors.append(f"Thẻ đoạn văn sai khoảng số: {name}")
                continue
            passage_defs.append((int(m.group(1)), int(m.group(2)), content))
            continue
        if name in values:
            errors.append(f"Thẻ bị trùng: {name}")
        values[name] = content

    # Tìm các câu hỏi
    numbers = sorted({int(m.group(1)) for k in values
                      if (m := re.match(r"^(?:CAU|DAPANDUNG|GOIY|HOANVICAUHOI|HOANVICAUTRALOI)_(\d+)$", k))})
    if not numbers:
        raise ExamFormatError(errors + ["Không tìm thấy câu hỏi nào (thẻ CAU_n)"])

    expected = list(range(numbers[0], numbers[-1] + 1))
    if numbers != expected:
        missing = sorted(set(expected) - set(numbers))
        errors.append(f"Thiếu hoặc sai số thứ tự câu, các số thiếu: {missing}")

    questions: list[ParsedQuestion] = []
    for n in numbers:
        required = [f"CAU_{n}", f"DAPANDUNG_{n}", f"GOIY_{n}",
                    f"HOANVICAUHOI_{n}", f"HOANVICAUTRALOI_{n}"]
        required += [f"LUACHON_{n}_{c}" for c in "ABCD"]
        missing_tags = [t for t in required if t not in values]
        if missing_tags:
            errors.append(f"Câu {n} thiếu thẻ: {', '.join(missing_tags)}")
            continue
        answer = values[f"DAPANDUNG_{n}"].upper()
        if answer not in ("A", "B", "C", "D"):
            errors.append(f"Câu {n}: đáp án đúng phải là A, B, C hoặc D, không phải '{answer}'")
        opts = [values[f"LUACHON_{n}_{c}"] for c in "ABCD"]
        if any(not o for o in opts):
            errors.append(f"Câu {n}: có lựa chọn rỗng")
        for flag in ("HOANVICAUHOI", "HOANVICAUTRALOI"):
            if values[f"{flag}_{n}"] not in ("CO", "KHONG"):
                errors.append(f"Câu {n}: {flag} phải là CO hoặc KHONG")
        questions.append(ParsedQuestion(
            number=n,
            stem=values[f"CAU_{n}"],
            options=opts,
            answer=answer,
            hint=values[f"GOIY_{n}"],
            shuffle_question=values[f"HOANVICAUHOI_{n}"] == "CO",
            shuffle_answer=values[f"HOANVICAUTRALOI_{n}"] == "CO",
        ))

    # Ghép câu hỏi vào các đoạn văn
    passages: list[ParsedPassage] = []
    covered: set[int] = set()
    for start, end, text in sorted(passage_defs):
        if start > end:
            errors.append(f"Đoạn văn {start}-{end}: số bắt đầu lớn hơn số kết thúc")
        qs = [q for q in questions if start <= q.number <= end]
        expected_range = list(range(start, end + 1))
        if [q.number for q in qs] != expected_range:
            errors.append(f"Đoạn văn {start}-{end} không khớp các câu thực tế")
        if covered & set(expected_range):
            errors.append(f"Đoạn văn {start}-{end} trùng với đoạn văn khác")
        covered |= set(expected_range)
        if qs and any(q.shuffle_question for q in qs):
            errors.append(f"Đoạn văn {start}-{end}: không được hoán vị câu hỏi trong nhóm đoạn văn")
        passages.append(ParsedPassage(start, end, text, qs))

    # Các câu không thuộc đoạn văn nào: mỗi câu là một nhóm riêng (Part 5)
    for q in questions:
        if q.number not in covered:
            passages.append(ParsedPassage(q.number, q.number, "", [q]))
    passages.sort(key=lambda p: p.start)

    if errors:
        raise ExamFormatError(errors)
    return ParsedExam(student_id=student_id, passages=passages)
