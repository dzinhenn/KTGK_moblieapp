import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"
import { useState } from "react"

import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { examApi, type PreviewQuestion } from "@/lib/examApi"

export const Route = createFileRoute("/_layout/exams/$examId")({
  component: ExamPreviewPage,
  head: () => ({ meta: [{ title: "Xem trước đề - TOEIC Admin" }] }),
})

const LETTERS = ["A", "B", "C", "D"]

function ExamPreviewPage() {
  const { examId } = Route.useParams()
  const queryClient = useQueryClient()
  const { data: exam, isLoading, error } = useQuery({
    queryKey: ["exams", examId, "preview"],
    queryFn: () => examApi.preview(examId),
  })

  const publish = useMutation({
    mutationFn: () => examApi.publish(examId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["exams"] })
    },
  })

  if (isLoading) return <p className="text-muted-foreground">Đang tải đề...</p>
  if (error || !exam) return <p className="text-destructive">Không tìm thấy đề.</p>

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link to="/exams" className="text-sm text-blue-700 hover:underline">
            ← Quay lại danh sách
          </Link>
          <h1 className="mt-1 text-2xl font-bold">{exam.title}</h1>
          <p className="text-sm text-muted-foreground">
            {exam.questions.length} câu •{" "}
            {exam.is_published ? "Đã xuất bản (không sửa được)" : "Đang soạn (có thể sửa)"}
          </p>
        </div>
        <div className="flex gap-2">
          <Button asChild variant="outline">
            <Link to="/stats" search={{ examId }}>
              Thống kê
            </Link>
          </Button>
          {!exam.is_published && (
            <Button disabled={publish.isPending} onClick={() => publish.mutate()}>
              {publish.isPending ? "Đang xuất bản..." : "Xuất bản đề"}
            </Button>
          )}
        </div>
      </div>

      {publish.error && (
        <p className="text-sm text-destructive">Không xuất bản được đề. Thử lại sau.</p>
      )}

      <div className="flex flex-col gap-3">
        {exam.questions.map((q) => (
          <QuestionCard
            key={q.id}
            question={q}
            editable={!exam.is_published}
            onSaved={() => queryClient.invalidateQueries({ queryKey: ["exams", examId, "preview"] })}
          />
        ))}
      </div>
    </div>
  )
}

function QuestionCard({
  question,
  editable,
  onSaved,
}: {
  question: PreviewQuestion
  editable: boolean
  onSaved: () => void
}) {
  const [editing, setEditing] = useState(false)
  const [stem, setStem] = useState(question.stem)
  const [hint, setHint] = useState(question.hint)
  const [correct, setCorrect] = useState(question.correct)
  const [options, setOptions] = useState<string[]>(
    LETTERS.map((l) => question.options.find((o) => o.letter === l)?.text ?? ""),
  )

  const save = useMutation({
    mutationFn: () => examApi.updateQuestion(question.id, { stem, hint, correct, options }),
    onSuccess: () => {
      setEditing(false)
      onSaved()
    },
  })

  return (
    <Card>
      <CardContent className="flex flex-col gap-3 p-5">
        <div className="flex items-start justify-between gap-3">
          <span className="rounded-md bg-blue-600 px-2 py-0.5 text-sm font-semibold text-white">
            Câu {question.number}
          </span>
          {editable && !editing && (
            <Button size="sm" variant="outline" onClick={() => setEditing(true)}>
              Sửa
            </Button>
          )}
        </div>

        {editing ? (
          <div className="flex flex-col gap-3">
            <label className="text-sm font-medium">
              Nội dung
              <textarea
                className="mt-1 w-full rounded-md border p-2 text-sm"
                rows={3}
                value={stem}
                onChange={(e) => setStem(e.target.value)}
              />
            </label>
            {LETTERS.map((letter, i) => (
              <label key={letter} className="text-sm font-medium">
                Đáp án {letter}
                <input
                  className="mt-1 w-full rounded-md border p-2 text-sm"
                  value={options[i]}
                  onChange={(e) => {
                    const next = [...options]
                    next[i] = e.target.value
                    setOptions(next)
                  }}
                />
              </label>
            ))}
            <label className="text-sm font-medium">
              Đáp án đúng
              <select
                className="mt-1 rounded-md border p-2 text-sm"
                value={correct}
                onChange={(e) => setCorrect(e.target.value)}
              >
                {LETTERS.map((l) => (
                  <option key={l} value={l}>
                    {l}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-sm font-medium">
              Gợi ý
              <input
                className="mt-1 w-full rounded-md border p-2 text-sm"
                value={hint}
                onChange={(e) => setHint(e.target.value)}
              />
            </label>
            <div className="flex gap-2">
              <Button disabled={save.isPending} onClick={() => save.mutate()}>
                {save.isPending ? "Đang lưu..." : "Lưu"}
              </Button>
              <Button variant="ghost" onClick={() => setEditing(false)}>
                Hủy
              </Button>
            </div>
            {save.error && <p className="text-sm text-destructive">Lưu thất bại.</p>}
          </div>
        ) : (
          <>
            <p className="whitespace-pre-line text-sm">{question.stem}</p>
            <ul className="flex flex-col gap-1 text-sm">
              {question.options.map((o) => (
                <li
                  key={o.letter}
                  className={o.letter === question.correct ? "font-semibold text-green-700" : ""}
                >
                  {o.letter}. {o.text}
                </li>
              ))}
            </ul>
            {question.hint && (
              <p className="text-sm text-muted-foreground">Gợi ý: {question.hint}</p>
            )}
          </>
        )}
      </CardContent>
    </Card>
  )
}
