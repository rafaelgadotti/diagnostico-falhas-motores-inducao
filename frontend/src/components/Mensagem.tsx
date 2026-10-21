import type { ReactNode } from "react"
import { Info, TriangleAlert } from "lucide-react"

import { cn } from "@/lib/utils"

// Caixa de aviso só com tokens do tema (vale nos temas claro e escuro).
const classes = {
  erro: "border-destructive bg-destructive/10 text-destructive",
  info: "border-border bg-muted/40 text-foreground",
}

export function Mensagem({
  tipo,
  children,
  className,
}: {
  tipo: keyof typeof classes
  children: ReactNode
  className?: string
}) {
  const Icone = tipo === "erro" ? TriangleAlert : Info
  return (
    <div
      role={tipo === "erro" ? "alert" : "status"}
      className={cn(
        "flex items-start gap-2.5 rounded-lg border px-3.5 py-2.5 text-xs",
        classes[tipo],
        className
      )}
    >
      <Icone className="mt-0.5 size-3.5 shrink-0" />
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  )
}
