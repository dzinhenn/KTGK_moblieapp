import { useMutation, useQueryClient } from "@tanstack/react-query"
import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { FileUp } from "lucide-react"
import { useState } from "react"

import { Button } from "@/components/ui/button"
import { ApiError, examApi } from "@/lib/examApi"

export const Route = createFileRoute("/_layout/exams/import")({
  component: ImportPage,
  head: () => ({ meta: [{ title: "Import đề - TOEIC Admin" }] }),
})

type ImportError = { detail?: string; errors?: string[] }

function ImportPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [file, setFile] = useState<File | null>(null)
  const [dragging, setDragging] = useState(false)

  const mutation = useMutation({
    mutationFn: (f: File) => examApi.importDocx(f),
    onSuccess: (exam) => {
      queryClient.invalidateQueries({ queryKey: ["exams", "manage"] })
      navigate({ to: "/exams/$examId", params: { examId: exam.id } })
    },
  })

  const errorBody =
    mutation.error instanceof ApiError ? (mutation.error.body as { detail?: ImportError["detail"] | ImportError }) : null
  const importErrors: string[] = (() => {
    if (!errorBody) return []
    const d = errorBody.detail
    if (d && typeof d === "object" && "errors" in d) return (d as ImportError).errors ?? []
    return []
  })()
  const headline =
    mutation.error instanceof ApiError
      ? typeof errorBody?.detail === "string"
        ? errorBody.detail
        : (errorBody?.detail as ImportError | undefined)?.detail ?? "File không hợp lệ"
      : mutation.error
        ? "Không kết nối được máy chủ"
        : null

  function pick(f: File | undefined) {
    if (!f) return
    setFile(f)
    mutation.reset()
  }

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold">Import đề thi từ file Word</h1>
        <p className="text-sm text-muted-foreground">
          File phải đúng định dạng thẻ. Nếu có lỗi, hệ thống dừng và không lưu dữ liệu nào.
        </p>
      </div>

      <label
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragging(false)
          pick(e.dataTransfer.files[0])
        }}
        className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed p-12 text-center transition ${
          dragging ? "border-blue-500 bg-blue-50" : "border-blue-200 bg-blue-50/40 hover:bg-blue-50"
        }`}
      >
        <FileUp className="h-10 w-10 text-blue-700" />
        <span className="font-semibold text-blue-900">Kéo thả file .docx vào đây</span>
        <span className="text-sm text-muted-foreground">hoặc bấm để chọn file</span>
        <span className="mt-2 text-sm">{file ? `Đã chọn: ${file.name}` : ""}</span>
        <input
          type="file"
          accept=".docx"
          className="hidden"
          onChange={(e) => pick(e.target.files?.[0])}
        />
      </label>

      <div className="flex justify-end">
        <Button disabled={!file || mutation.isPending} onClick={() => file && mutation.mutate(file)}>
          {mutation.isPending ? "Đang kiểm tra file..." : "Import đề"}
        </Button>
      </div>

      {headline && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          <p className="font-semibold">{headline}</p>
          {importErrors.length > 0 && (
            <ul className="mt-2 list-inside list-disc space-y-1">
              {importErrors.map((err) => (
                <li key={err}>{err}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
