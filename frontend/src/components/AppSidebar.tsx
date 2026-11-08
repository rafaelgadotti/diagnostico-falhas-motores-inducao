import {
  ChartColumn,
  History,
  LayoutGrid,
  LogOut,
  Package,
  Settings,
  Users,
  type LucideIcon,
} from "lucide-react"

import { useLocation, useNavigate } from "react-router-dom"

import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { cn, iniciais } from "@/lib/utils"
import type { PerfilUsuario, Usuario } from "@/lib/api"
import logo from "@/assets/Logo_site_1.png"

interface NavItem {
  label: string
  icon: LucideIcon
  // Sem rota: aparece desabilitado.
  to?: string
  // Prefixos de URL em que o item fica ativo (além da própria rota).
  ativoEm?: string[]
}

const mainItems: NavItem[] = [
  { label: "Ocorrências", icon: LayoutGrid, to: "/", ativoEm: ["/ocorrencias"] },
  { label: "Motobombas", icon: Package, to: "/motobombas" },
  { label: "Relatórios", icon: ChartColumn, to: "/relatorios" },
  { label: "Histórico", icon: History, to: "/historico" },
]

// Usuários só aparece para o admin; Configurações, para todos.
const itemUsuarios: NavItem = { label: "Usuários", icon: Users, to: "/usuarios" }
const itemConfiguracoes: NavItem = { label: "Configurações", icon: Settings, to: "/configuracoes" }

function estaAtivo(item: NavItem, caminho: string): boolean {
  if (!item.to) return false
  if (item.to === "/" ? caminho === "/" : caminho.startsWith(item.to)) return true
  return (item.ativoEm ?? []).some((p) => caminho.startsWith(p))
}

const perfilLabels: Record<PerfilUsuario, string> = {
  tecnico: "Técnico",
  analista: "Analista",
  admin: "Admin",
}

function NavButton({ item }: { item: NavItem }) {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const { label, icon: Icon, to } = item
  const enabled = to !== undefined
  const active = estaAtivo(item, pathname)
  return (
    <button
      type="button"
      disabled={!enabled}
      onClick={() => to && navigate(to)}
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
  const secundarios = usuario.perfil === "admin" ? [itemUsuarios, itemConfiguracoes] : [itemConfiguracoes]

  return (
    <aside className="flex h-full w-45.25 shrink-0 flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground">
      <div className="border-b border-sidebar-border px-4 pt-5 pb-3">
        {/* Claro: logo original numa plaqueta branca sobre o menu verde. */}
        <div className="inline-flex items-center rounded-lg bg-white px-2.5 py-2 ring-1 ring-border dark:hidden">
          <img src={logo} alt="FAMAC" className="h-7 w-auto" />
        </div>
        {/* Escuro: o mesmo desenho recolorido pela máscara, direto sobre o fundo, sem plaqueta.
            Mesma caixa da imagem do claro (112x28) e mesma altura da plaqueta: o logo tem o
            mesmo tamanho; sem o recuo lateral, ele alinha com o texto de baixo. */}
        <div className="hidden py-2 dark:flex">
          <div
            role="img"
            aria-label="FAMAC"
            className="h-7 w-28 bg-primary"
            style={{
              maskImage: `url(${logo})`,
              WebkitMaskImage: `url(${logo})`,
              maskSize: "contain",
              WebkitMaskSize: "contain",
              maskRepeat: "no-repeat",
              WebkitMaskRepeat: "no-repeat",
              maskPosition: "left center",
              WebkitMaskPosition: "left center",
            }}
          />
        </div>
        <div className="mt-2 text-[10px] text-sidebar-muted-foreground">
          Assistência técnica inteligente
        </div>
      </div>

      <nav className="flex-1 px-2 pt-2.5">
        <ul className="flex flex-col gap-0.75">
          {mainItems.map((item) => (
            <li key={item.label}>
              <NavButton item={item} />
            </li>
          ))}
        </ul>
      </nav>

      <nav className="border-t border-sidebar-border px-2 py-2.5">
        <ul className="flex flex-col gap-0.75">
          {secundarios.map((item) => (
            <li key={item.label}>
              <NavButton item={item} />
            </li>
          ))}
          <li>
            <button
              type="button"
              onClick={onLogout}
              // Vermelho no hover: sinaliza que encerra a sessão.
              className="flex h-8 w-full items-center gap-2 rounded-lg px-2.5 text-[13px] font-medium text-sidebar-foreground transition-colors hover:bg-red-600/80 hover:text-white dark:hover:bg-red-500/12 dark:hover:text-red-300"
            >
              <LogOut className="size-4 shrink-0" />
              Sair
            </button>
          </li>
        </ul>
      </nav>

      {/* Sem botões ao lado: o nome aparece inteiro (quebra em duas linhas se for longo). */}
      <div className="flex items-center gap-2.5 border-t border-sidebar-border px-3 py-3.5">
        <Avatar className="size-6.5 shrink-0">
          <AvatarFallback className="bg-sidebar-avatar text-[10px] font-semibold text-sidebar-avatar-foreground">
            {iniciais(usuario.nome)}
          </AvatarFallback>
        </Avatar>
        <div className="min-w-0 flex-1 leading-tight">
          <div className="text-xs font-semibold break-words" title={usuario.nome}>
            {usuario.nome}
          </div>
          <div className="text-[10px] text-sidebar-muted-foreground">
            {perfilLabels[usuario.perfil]}
          </div>
        </div>
      </div>
    </aside>
  )
}
