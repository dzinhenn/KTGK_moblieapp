import { useQuery } from "@tanstack/react-query"
import { createFileRoute, useNavigate } from "@tanstack/react-router"

import { Card, CardContent } from "@/components/ui/card"
import { examApi } from "@/lib/examApi"

type StatsSearch = { examId?: string }

export const Route = createFileRoute("/_layout/stats")({
  component: StatsPage,
  validateSearch: (search: Record<string, unknown>): StatsSearch => ({
    examId: typeof search.examId === "string" ? search.examId : undefined,
  }),
  head: () => ({ meta: [{ title: "Thống kê - TOEIC Admin" }] }),
})

function StatsPage() {
  const { examId } = Route.useSearch()
  const navigate = useNavigate()

  const { data: exams = [] } = useQuery({
    queryKey: ["exams", "manage"],
    queryFn: examApi.listManage,
  })

  const selected = examId ?? exams[0]?.id

  const { data: stats, isLoading, error } = useQuery({
    queryKey: ["exams", selected, "stats"],
    queryFn: () => examApi.stats(selected as string),
    enabled: !!selected,
  })

  const maxBucket = Math.max(1, ...(stats?.score_distribution.map((b) => b.count) ?? [1]))

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-bold">Thống kê kết quả</h1>
        <select
          className="rounded-md border bg-white px-3 py-2 text-sm"
          value={selected ?? ""}
          onChange={(e) => navigate({ to: "/stats", search: { examId: e.target.value } })}
        >
          {exams.map((e) => (
            <option key={e.id} value={e.id}>
              {e.title}
            </option>
          ))}
        </select>
      </div>

      {!selected && <p className="text-muted-foreground">Chưa có đề nào để thống kê.</p>}
      {isLoading && <p className="text-muted-foreground">Đang tải thống kê...</p>}
      {error && <p className="text-destructive">Không tải được thống kê.</p>}

      {stats && (
        <>
          <div className="grid gap-4 md:grid-cols-4">
            <Kpi label="Lượt làm bài" value={stats.attempts} />
            <Kpi label="Điểm TB (đúng/100)" value={stats.average_score ?? "—"} />
            <Kpi
              label="Cao nhất / thấp nhất"
              value={stats.highest_score != null ? `${stats.highest_score} / ${stats.lowest_score}` : "—"}
            />
            <Kpi label="Tỷ lệ đúng TB" value={stats.average_score != null ? `${stats.average_score}%` : "—"} />
          </div>

          <Card>
            <CardContent className="p-5">
              <h2 className="mb-4 font-semibold">Phân bố điểm</h2>
              <div className="flex h-48 items-end gap-2">
                {stats.score_distribution.map((b) => (
                  <div key={b.from} className="flex flex-1 flex-col items-center gap-1">
                    <span className="text-xs text-muted-foreground">{b.count}</span>
                    <div
                      className="w-full rounded-t bg-blue-600"
                      style={{ height: `${(b.count / maxBucket) * 100}%`, minHeight: b.count ? 4 : 0 }}
                    />
                    <span className="text-[10px] text-muted-foreground">
                      {b.from}-{b.to}
                    </span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="p-5">
              <h2 className="mb-3 font-semibold">Top 10 câu sinh viên làm sai nhiều nhất</h2>
              {stats.top_wrong_questions.length === 0 ? (
                <p className="text-sm text-muted-foreground">Chưa có lượt làm bài nào cho đề này.</p>
              ) : (
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b text-left text-muted-foreground">
                      <th className="py-2">Câu</th>
                      <th className="py-2">Số lượt sai</th>
                      <th className="py-2">Số lượt làm</th>
                    </tr>
                  </thead>
                  <tbody>
                    {stats.top_wrong_questions.map((q) => (
                      <tr key={q.number} className="border-b">
                        <td className="py-2 font-medium">Câu {q.number}</td>
                        <td className="py-2">{q.wrong_count}</td>
                        <td className="py-2">{q.attempts}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  )
}

function Kpi({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-2xl bg-gradient-to-br from-blue-800 to-blue-600 p-5 text-white">
      <div className="text-2xl font-bold">{value}</div>
      <div className="text-xs text-blue-100">{label}</div>
    </div>
  )
}
