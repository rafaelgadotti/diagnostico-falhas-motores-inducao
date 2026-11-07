import { ChevronLeft, ChevronRight } from "lucide-react"

import { cn } from "@/lib/utils"

/** Números de página a mostrar, com "…" quando há muitas (ex.: 1 … 4 5 6 … 12). */
function paginasVisiveis(atual: number, total: number): (number | "…")[] {
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1)
  const meio = [atual - 1, atual, atual + 1].filter((p) => p > 1 && p < total)
  return [
    1,
    ...(meio[0] > 2 ? (["…"] as const) : []),
    ...meio,
    ...(meio[meio.length - 1] < total - 1 ? (["…"] as const) : []),
    total,
  ]
}

const botao =
  "flex h-7 min-w-7 items-center justify-center rounded-md px-1.5 text-[11px] font-medium transition-colors disabled:pointer-events-none disabled:opacity-40"

export function Paginacao({
  pagina,
  totalPaginas,
  inicio,
  fim,
  total,
  rotulo,
  irPara,
}: {
  pagina: number
  totalPaginas: number
  inicio: number
  fim: number
  total: number
  /** Ex.: "ocorrências", "laudos" */
  rotulo: string
  irPara: (p: number) => void
}) {
  if (total === 0) return null
  return (
    <nav aria-label="Paginação" className="flex flex-wrap items-center justify-between gap-2">
      <span className="text-[10px] text-muted-foreground">
        {inicio + 1}–{fim} de {total} {rotulo}
      </span>
      {totalPaginas > 1 && (
        <div className="flex items-center gap-0.5">
          <button
            type="button"
            className={cn(botao, "hover:bg-muted")}
            onClick={() => irPara(pagina - 1)}
            disabled={pagina === 1}
            aria-label="Página anterior"
          >
            <ChevronLeft className="size-3.5" />
          </button>
          {paginasVisiveis(pagina, totalPaginas).map((p, i) =>
            p === "…" ? (
              <span key={`r${i}`} className="px-1 text-[11px] text-muted-foreground">
                …
              </span>
            ) : (
              <button
                key={p}
                type="button"
                onClick={() => irPara(p)}
                aria-current={p === pagina ? "page" : undefined}
                className={cn(
                  botao,
                  p === pagina ? "bg-primary text-primary-foreground" : "hover:bg-muted"
                )}
              >
                {p}
              </button>
            )
          )}
          <button
            type="button"
            className={cn(botao, "hover:bg-muted")}
            onClick={() => irPara(pagina + 1)}
            disabled={pagina === totalPaginas}
            aria-label="Próxima página"
          >
            <ChevronRight className="size-3.5" />
          </button>
        </div>
      )}
    </nav>
  )
}
