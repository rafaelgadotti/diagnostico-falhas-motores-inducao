import {
  FileText,
  History,
  LayoutGrid,
  Settings,
  Users,
  Cog,
  type LucideIcon,
} from "lucide-react"

import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { cn } from "@/lib/utils"

interface NavItem {
  label: string
  icon: LucideIcon
  enabled?: boolean
  active?: boolean
}

const mainItems: NavItem[] = [
  { label: "Ocorrências", icon: LayoutGrid, enabled: true, active: true },
  { label: "Motores", icon: Cog },
  { label: "Histórico", icon: History },
  { label: "Relatórios", icon: FileText },
]

const secondaryItems: NavItem[] = [
  { label: "Usuários", icon: Users },
  { label: "Configurações", icon: Settings },
]

function NavButton({ label, icon: Icon, enabled, active }: NavItem) {
  return (
    <button
      type="button"
      disabled={!enabled}
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex h-8 w-full items-center gap-2 rounded-lg px-2.5 text-[13px] font-medium transition-colors",
        active
          ? "bg-sidebar-accent font-semibold text-sidebar-accent-foreground"
          : "cursor-not-allowed text-muted-foreground"
      )}
    >
      <Icon className="size-4 shrink-0" />
      {label}
    </button>
  )
}

export function AppSidebar() {
  return (
    <aside className="flex h-full w-45.25 shrink-0 flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground">
      <div className="border-b border-sidebar-border px-4 pt-5 pb-3">
        <div className="text-[22px] leading-none font-black tracking-tight text-primary">
          FAMAC
        </div>
        <div className="mt-1.5 text-[10px] text-muted-foreground">
          Diagnóstico de motores
        </div>
      </div>

      <nav className="flex-1 px-2 pt-2.5">
        <ul className="flex flex-col gap-0.75">
          {mainItems.map((item) => (
            <li key={item.label}>
              <NavButton {...item} />
            </li>
          ))}
        </ul>
        <div className="mx-1 my-2.5 border-t border-sidebar-border" />
        <ul className="flex flex-col gap-0.75">
          {secondaryItems.map((item) => (
            <li key={item.label}>
              <NavButton {...item} />
            </li>
          ))}
        </ul>
      </nav>

      <div className="flex items-center gap-2.5 border-t border-sidebar-border px-3 py-3.5">
        <Avatar className="size-6.5">
          <AvatarFallback className="bg-primary text-[10px] font-semibold text-primary-foreground">
            RG
          </AvatarFallback>
        </Avatar>
        <div className="min-w-0 leading-tight">
          <div className="truncate text-xs font-semibold">Rafael Gadotti</div>
          <div className="text-[10px] text-muted-foreground">Admin</div>
        </div>
      </div>
    </aside>
  )
}
