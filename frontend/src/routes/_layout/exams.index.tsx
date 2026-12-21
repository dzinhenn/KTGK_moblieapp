import { useQuery } from "@tanstack/react-query"
import { createFileRoute, Link } from "@tanstack/react-router"
import { Upload } from "lucide-react"

import { Button } from "@/components/ui/button"
import { examApi } from "@/lib/examApi"

export const Route = createFileRoute("/_layout/exams/")({
  component: ExamsPage,
  head: () => ({ meta: [{ title: "Đề thi - TOEIC Admin" }] }),
})

function ExamsPage() {
  const { data: exams = [], isLoading, error } = useQuery({
    queryKey: ["exams", "manage"],
    queryFn: examApi.listManage,
  })

  const published = exams.filter((e) => e.is_published).length
  const totalAttempts = exams.reduce((sum, e) => sum + e.attempts, 0)
  const scored = exams.filter((e) => e.average_score !== null)
  const avgScore = scored.length
    ? scored.reduce((sum, e) => sum + (e.average_score ?? 0), 0) / scored.length
    : null

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Danh sách đề thi</h1>
          <p className="text-sm text-muted-foreground">
            Quản lý đề TOEIC đã import, xuất bản và thống kê kết quả
          </p>
        </div>
        <Button asChild className="bg-[#2B4EFF] hover:bg-[#2340dd]">
          <Link to="/exams/import">
            <Upload className="mr-2 h-4 w-4" /> Import đề mới
          </Link>
        </Button>
      </div>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <StatCard label="Tổng số đề" value={exams.length} />
        <StatCard label="Đã xuất bản" value={published} />
        <StatCard label="Lượt làm bài" value={totalAttempts} />
        <StatCard
          label="Điểm trung bình"
          value={avgScore === null ? "—" : avgScore.toFixed(1)}
        />
      </div>

      {isLoading && <p className="text-muted-foreground">Đang tải...</p>}
      {error && <p className="text-destructive">Không tải được danh sách đề.</p>}

      {!isLoading && exams.length === 0 && (
        <p className="text-muted-foreground">Chưa có đề nào. Bấm "Import đề mới" để tải file .docx.</p>
      )}

      {exams.length > 0 && (
        <div className="overflow-hidden rounded-xl border bg-white">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b bg-muted/40 text-left text-muted-foreground">
                <th className="px-4 py-3 font-medium">Tên đề</th>
                <th className="px-4 py-3 font-medium">Mã SV</th>
                <th className="px-4 py-3 font-medium">Số câu</th>
                <th className="px-4 py-3 font-medium">Trạng thái</th>
                <th className="px-4 py-3 font-medium">Lượt làm</th>
                <th className="px-4 py-3 font-medium">Điểm TB</th>
                <th className="px-4 py-3 font-medium">Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {exams.map((exam) => (
                <tr key={exam.id} className="border-b last:border-0">
                  <td className="px-4 py-4 font-medium">{exam.title}</td>
                  <td className="px-4 py-4 text-muted-foreground">{exam.student_id}</td>
                  <td className="px-4 py-4 text-muted-foreground">{exam.question_count}</td>
                  <td className="px-4 py-4">
                    <span
                      className={
                        exam.is_published
                          ? "rounded-full bg-green-100 px-2 py-0.5 text-xs font-medium text-green-700"
                          : "rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-700"
                      }
                    >
                      {exam.is_published ? "Đã xuất bản" : "Bản nháp"}
                    </span>
                  </td>
                  <td className="px-4 py-4 text-muted-foreground">{exam.attempts}</td>
                  <td className="px-4 py-4 text-muted-foreground">
                    {exam.average_score === null ? "—" : exam.average_score}
                  </td>
                  <td className="px-4 py-4">
                    <div className="flex gap-3">
                      <Link
                        to="/exams/$examId"
                        params={{ examId: exam.id }}
                        className="font-medium text-[#2B4EFF] hover:underline"
                      >
                        Xem trước
                      </Link>
                      <span className="text-muted-foreground">·</span>
                      {exam.is_published ? (
                        <Link
                          to="/stats"
                          search={{ examId: exam.id }}
                          className="font-medium text-[#2B4EFF] hover:underline"
                        >
                          Thống kê
                        </Link>
                      ) : (
                        <Link
                          to="/exams/$examId"
                          params={{ examId: exam.id }}
                          className="font-medium text-[#2B4EFF] hover:underline"
                        >
                          Xuất bản
                        </Link>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function StatCard({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="rounded-xl border bg-white p-4">
      <div className="text-sm text-muted-foreground">{label}</div>
      <div className="mt-1 text-2xl font-bold">{value}</div>
    </div>
  )
}
