// Gọi API đề thi TOEIC (backend/app/api/routes/exams.py).
// Dùng fetch trực tiếp và token đã lưu sau khi đăng nhập ("access_token").

const BASE = import.meta.env.VITE_API_URL ?? ""

export class ApiError extends Error {
  status: number
  body: unknown
  constructor(status: number, body: unknown) {
    super(`HTTP ${status}`)
    this.status = status
    this.body = body
  }
}

export type ManageExam = {
  id: string
  title: string
  student_id: string
  is_published: boolean
  duration_minutes: number
  question_count: number
  attempts: number
  average_score: number | null
}

export type PreviewOption = { letter: string; text: string }

export type PreviewQuestion = {
  id: string
  number: number
  stem: string
  hint: string
  correct: string
  options: PreviewOption[]
}

export type ExamPreview = {
  id: string
  title: string
  is_published: boolean
  questions: PreviewQuestion[]
}

export type ExamStats = {
  attempts: number
  average_score: number | null
  highest_score: number | null
  lowest_score: number | null
  score_distribution: { from: number; to: number; count: number }[]
  top_wrong_questions: { number: number; wrong_count: number; attempts: number }[]
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = localStorage.getItem("access_token")
  const headers = new Headers(init.headers)
  if (token) headers.set("Authorization", `Bearer ${token}`)
  const res = await fetch(`${BASE}/api/v1${path}`, { ...init, headers })
  const body = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, body)
  return body as T
}

export const examApi = {
  listManage: () => request<ManageExam[]>("/exams/manage"),

  importDocx: (file: File) => {
    const form = new FormData()
    form.append("file", file)
    return request<{ id: string; title: string; student_id: string; is_published: boolean }>(
      "/exams/import",
      { method: "POST", body: form },
    )
  },

  preview: (examId: string) => request<ExamPreview>(`/exams/${examId}/preview`),

  updateQuestion: (
    questionId: string,
    body: { stem?: string; hint?: string; correct?: string; options?: string[] },
  ) =>
    request<unknown>(`/exams/questions/${questionId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  publish: (examId: string) => request<unknown>(`/exams/${examId}/publish`, { method: "POST" }),

  stats: (examId: string) => request<ExamStats>(`/exams/${examId}/stats`),
}
