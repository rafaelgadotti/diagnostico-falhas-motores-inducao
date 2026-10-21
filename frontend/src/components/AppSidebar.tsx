import {
  FileText,
  History,
  LayoutGrid,
  LogOut,
  Settings,
  Users,
  Cog,
  Moon,
  Sun,
  type LucideIcon,
} from "lucide-react"

import { useState } from "react"

import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { alternarTema, lerTema } from "@/lib/tema"
import { cn, iniciais } from "@/lib/utils"
import type { PerfilUsuario, Usuario } from "@/lib/api"
import logo from "@/assets/Logo_site_1.png"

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

const perfilLabels: Record<PerfilUsuario, string> = {
  tecnico: "Técnico",
  analista: "Analista",
  admin: "Admin",
}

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
          : enabled
            ? "text-sidebar-foreground hover:bg-sidebar-hover"
            : "cursor-not-allowed text-sidebar-muted-foreground"
      )}
    >
      <Icon className="size-4 shrink-0" />
      {label}
    </button>
  )
}

interface AppSidebarProps {
  usuario: Usuario
  onLogout: () => void
}

export function AppSidebar({ usuario, onLogout }: AppSidebarProps) {
  const [tema, setTema] = useState(lerTema)
  // O botão mostra o tema para o qual vai trocar.
  const proximo = tema === "escuro" ? "claro" : "escuro"
  const IconeTema = tema === "escuro" ? Sun : Moon

  return (
    <aside className="flex h-full w-45.25 shrink-0 flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground">
      <div className="border-b border-sidebar-border px-4 pt-5 pb-3">
        <div className="inline-flex items-center rounded-lg bg-white px-2.5 py-2 ring-1 ring-border dark:ring-0">
          <img src={logo} alt="FAMAC" className="h-7 w-auto" />
        </div>
        <div className="mt-2 text-[10px] text-sidebar-muted-foreground">
          Assistência técnica inteligente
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
      </nav>

      {/* Só o admin vê Usuários e Configurações; ficam logo acima do rodapé. */}
      {usuario.perfil === "admin" && (
        <nav className="border-t border-sidebar-border px-2 py-2.5">
          <ul className="flex flex-col gap-0.75">
            {secondaryItems.map((item) => (
              <li key={item.label}>
                <NavButton {...item} />
              </li>
            ))}
          </ul>
        </nav>
      )}

      <div className="flex items-center gap-2.5 border-t border-sidebar-border px-3 py-3.5">
        <Avatar className="size-6.5">
          <AvatarFallback className="bg-sidebar-avatar text-[10px] font-semibold text-sidebar-avatar-foreground">
            {iniciais(usuario.nome)}
          </AvatarFallback>
        </Avatar>
        <div className="min-w-0 flex-1 leading-tight">
          <div className="truncate text-xs font-semibold">{usuario.nome}</div>
          <div className="text-[10px] text-sidebar-muted-foreground">
            {perfilLabels[usuario.perfil]}
          </div>
        </div>
        <button
          type="button"
          onClick={() => setTema(alternarTema(tema))}
          aria-label="Alternar tema"
          title={proximo === "claro" ? "Tema claro" : "Tema escuro"}
          className="flex size-7 shrink-0 items-center justify-center rounded-md text-sidebar-muted-foreground transition-colors hover:bg-sidebar-accent hover:text-sidebar-accent-foreground"
        >
          <IconeTema className="size-4" />
        </button>
        <button
          type="button"
          onClick={onLogout}
          aria-label="Sair"
          title="Sair"
          className="flex size-7 shrink-0 items-center justify-center rounded-md text-sidebar-muted-foreground transition-colors hover:bg-sidebar-accent hover:text-sidebar-accent-foreground"
        >
          <LogOut className="size-4" />
        </button>
      </div>
    </aside>
  )
}
