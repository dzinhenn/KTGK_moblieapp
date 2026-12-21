import { Link } from "@tanstack/react-router"
import { GraduationCap } from "lucide-react"

import { cn } from "@/lib/utils"

interface LogoProps {
  variant?: "full" | "icon" | "responsive"
  className?: string
  asLink?: boolean
}

export function Logo({
  variant = "full",
  className,
  asLink = true,
}: LogoProps) {
  const content =
    variant === "responsive" ? (
      <span className={cn("flex items-center gap-2 text-lg font-bold text-sidebar-foreground", className)}>
        <GraduationCap className="size-6 shrink-0 text-[#4d6bff]" />
        <span className="group-data-[collapsible=icon]:hidden">TOEIC Reading</span>
      </span>
    ) : variant === "icon" ? (
      <GraduationCap className={cn("size-5 text-[#4d6bff]", className)} />
    ) : (
      <span className={cn("flex items-center gap-2 text-lg font-bold text-sidebar-foreground", className)}>
        <GraduationCap className="size-6 shrink-0 text-[#4d6bff]" />
        TOEIC Reading
      </span>
    )

  if (!asLink) {
    return content
  }

  return <Link to="/">{content}</Link>
}
