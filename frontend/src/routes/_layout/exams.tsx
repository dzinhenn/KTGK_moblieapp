import { createFileRoute, Outlet } from "@tanstack/react-router"

export const Route = createFileRoute("/_layout/exams")({
  component: ExamsLayout,
})

function ExamsLayout() {
  return <Outlet />
}
