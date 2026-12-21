import { createFileRoute, redirect } from "@tanstack/react-router"

// Trang chủ của giảng viên là danh sách đề.
export const Route = createFileRoute("/_layout/")({
  beforeLoad: () => {
    throw redirect({ to: "/exams" })
  },
})
