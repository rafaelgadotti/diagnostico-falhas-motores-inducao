import { useEffect, useState } from "react"
import { useNavigate } from "react-router-dom"
import { PackageSearch, Search, TriangleAlert } from "lucide-react"

import { Paginacao } from "@/components/Paginacao"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { getMotobombas, type MotobombaResumo } from "@/lib/api"
import { formatarData } from "@/lib/ocorrencias"
import { usePaginacao } from "@/lib/paginacao"
import { ESPERA_BUSCA_MS } from "@/lib/constantes"
import { cn } from "@/lib/utils"


type Carga =
  | { estado: "carregando" }
  | { estado: "erro" }
  | { estado: "pronto"; itens: MotobombaResumo[] }

export function MotobombasPage() {
  const [busca, setBusca] = useState("")
  const [termo, setTermo] = useState("")
  const [carga, setCarga] = useState<Carga>({ estado: "carregando" })
  const [tentativa, setTentativa] = useState(0)

  // Mesma busca do Histórico: vai para o backend (q) depois de uma pausa na digitação.
  useEffect(() => {
    const t = setTimeout(() => setTermo(busca.trim()), ESPERA_BUSCA_MS)
    return () => clearTimeout(t)
  }, [busca])

  useEffect(() => {
    const controle = new AbortController()
    getMotobombas(termo || undefined, controle.signal)
      .then((itens) => setCarga({ estado: "pronto", itens }))
      .catch(() => {
        if (!controle.signal.aborted) setCarga({ estado: "erro" })
      })
    return () => controle.abort()
  }, [termo, tentativa])

  function tentarNovamente() {
    setCarga({ estado: "carregando" })
    setTentativa((t) => t + 1)
  }

  const itens = carga.estado === "pronto" ? carga.itens : []
  const paginacao = usePaginacao(itens, termo)

  return (
    <div className="mx-auto flex w-full max-w-400 flex-col gap-3.5 p-8">
      <header className="mb-2">
        <h1 className="text-xl leading-tight font-bold tracking-tight">Motobombas</h1>
        {carga.estado === "pronto" ? (
          <p className="mt-1 text-xs text-muted-foreground">
            {termo
              ? `${itens.length} ${itens.length === 1 ? "resultado" : "resultados"} para “${termo}”`
              : `${itens.length} ${itens.length === 1 ? "motobomba cadastrada" : "motobombas cadastradas"} · agrupadas pelo código; a OP identifica cada unidade fabricada`}
          </p>
        ) : (
          carga.estado === "carregando" && <Skeleton className="mt-1.5 h-3 w-40" />
        )}
      </header>

      {carga.estado === "erro" && (
        <div
          role="alert"
          className="flex flex-wrap items-center gap-3 rounded-xl border border-red-400 bg-red-50 px-4 py-3 text-sm text-red-800 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300"
        >
          <TriangleAlert className="size-4 shrink-0 text-red-600 dark:text-red-400" />
          <span className="flex-1">
            Não foi possível carregar as motobombas. Verifique se o servidor está em execução e
            tente novamente.
          </span>
          <Button variant="outline" size="sm" onClick={tentarNovamente}>
            Tentar novamente
          </Button>
        </div>
      )}

      <div className="relative w-80 max-w-full">
        <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
          placeholder="Buscar código da motobomba ou OP..."
          aria-label="Buscar por código da motobomba ou OP"
          className="h-8.5 rounded-lg bg-card pl-9 text-[13px]"
        />
      </div>

      <div className="overflow-hidden rounded-xl border bg-card">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <HeadCell>Código da motobomba</HeadCell>
              <HeadCell className="text-right">OPs</HeadCell>
              <HeadCell className="text-right">Ocorrências</HeadCell>
              <HeadCell className="text-right">Laudos</HeadCell>
              <HeadCell>Última ocorrência</HeadCell>
            </TableRow>
          </TableHeader>
          <TableBody>
            {carga.estado === "carregando" &&
              Array.from({ length: 5 }, (_, i) => <LinhaSkeleton key={i} />)}

            {paginacao.visiveis.map((m) => (
              <LinhaMotobomba key={m.codigo_produto_famac} motobomba={m} />
            ))}

            {carga.estado === "pronto" && itens.length === 0 && (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={5} className="py-12 text-center">
                  <PackageSearch className="mx-auto size-6 text-muted-foreground" />
                  <p className="mt-2 text-[13px] font-medium">
                    {termo ? "Nenhuma motobomba encontrada." : "Nenhuma motobomba cadastrada ainda."}
                  </p>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {termo
                      ? "Confira o código da motobomba (com ou sem ponto) ou o número de uma OP."
                      : "As motobombas são cadastradas ao criar uma ocorrência (botão Verificar motobomba)."}
                  </p>
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
        {carga.estado === "pronto" && itens.length > 0 && (
          <div className="border-t bg-table-header px-5 py-3">
            <Paginacao {...paginacao} total={itens.length} rotulo="motobombas" />
          </div>
        )}
      </div>
    </div>
  )
}

function HeadCell({ className, children }: { className?: string; children: string }) {
  return (
    <TableHead
      className={cn(
        "h-9 px-4 first:pl-5 last:pr-5 text-[10px] font-semibold tracking-wider text-muted-foreground uppercase",
        className
      )}
    >
      {children}
    </TableHead>
  )
}

const celula = "px-4 py-3 first:pl-5 last:pr-5"

function LinhaMotobomba({ motobomba: m }: { motobomba: MotobombaResumo }) {
  const navigate = useNavigate()
  const abrir = () => navigate(`/motobombas/${encodeURIComponent(m.codigo_produto_famac)}`)

  return (
    <TableRow
      tabIndex={0}
      onClick={abrir}
      onKeyDown={(e) => {
        if (e.target !== e.currentTarget) return
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault()
          abrir()
        }
      }}
      className="cursor-pointer focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring"
    >
      <TableCell className={cn(celula, "font-mono text-xs font-semibold")}>{m.codigo_produto_famac}</TableCell>
      <TableCell className={cn(celula, "text-right text-[12.5px] tabular-nums")}>{m.total_ops}</TableCell>
      <TableCell className={cn(celula, "text-right text-[12.5px] tabular-nums")}>
        <span className={cn(m.total_ocorrencias >= 2 && "font-semibold")}>{m.total_ocorrencias}</span>
      </TableCell>
      <TableCell className={cn(celula, "text-right text-[12.5px] tabular-nums")}>{m.total_laudos}</TableCell>
      <TableCell className={cn(celula, "text-[12.5px]")}>
        {m.ultima_ocorrencia_em ? formatarData(m.ultima_ocorrencia_em) : "—"}
      </TableCell>
    </TableRow>
  )
}

function LinhaSkeleton() {
  return (
    <TableRow className="hover:bg-transparent">
      {Array.from({ length: 5 }, (_, i) => (
        <TableCell key={i} className={celula}>
          <Skeleton className="h-3.5 w-24" />
        </TableCell>
      ))}
    </TableRow>
  )
}
