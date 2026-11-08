import { useEffect, useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import { ArrowLeft, ChevronRight, FileCheck, TriangleAlert } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { buscarHistoricoMotobomba, type MotobombaHistorico } from "@/lib/api"
import { codigoOcorrencia, formatarData, statusConfig } from "@/lib/ocorrencias"
import { cn } from "@/lib/utils"

type Carga =
  | { estado: "carregando" }
  | { estado: "nao_encontrada" }
  | { estado: "erro" }
  | { estado: "pronto"; historico: MotobombaHistorico }

/** Página de uma motobomba: rota /motobombas/:codigo (o código identifica a motobomba). */
export function MotobombaPage() {
  const { codigo = "" } = useParams()
  return <Tela key={codigo} codigo={codigo} />
}

function Tela({ codigo }: { codigo: string }) {
  const navigate = useNavigate()
  const [carga, setCarga] = useState<Carga>({ estado: "carregando" })
  const [tentativa, setTentativa] = useState(0)

  useEffect(() => {
    let ativo = true
    buscarHistoricoMotobomba(codigo)
      .then((h) => ativo && setCarga(h ? { estado: "pronto", historico: h } : { estado: "nao_encontrada" }))
      .catch(() => ativo && setCarga({ estado: "erro" }))
    return () => {
      ativo = false
    }
  }, [codigo, tentativa])

  const voltar = (
    <Button variant="ghost" size="sm" className="-ml-2 gap-1.5 text-xs" onClick={() => navigate("/motobombas")}>
      <ArrowLeft className="size-3.5" />
      Voltar às motobombas
    </Button>
  )

  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-3.5 p-8">
      <nav aria-label="Caminho" className="flex items-center gap-1 text-xs text-muted-foreground">
        <Link to="/motobombas" className="hover:text-foreground hover:underline">
          Motobombas
        </Link>
        <ChevronRight className="size-3.5" />
        <span className="font-mono text-foreground">{codigo}</span>
      </nav>

      {carga.estado === "carregando" && (
        <>
          <Skeleton className="h-7 w-72" />
          <Skeleton className="h-48 rounded-xl" />
        </>
      )}

      {carga.estado === "nao_encontrada" && (
        <div className="rounded-xl border bg-card px-5 py-8 text-center">
          <p className="text-sm font-medium">Motobomba {codigo} não encontrada.</p>
          <div className="mt-3">{voltar}</div>
        </div>
      )}

      {carga.estado === "erro" && (
        <div
          role="alert"
          className="flex flex-wrap items-center gap-3 rounded-xl border border-red-400 bg-red-50 px-4 py-3 text-sm text-red-800 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300"
        >
          <TriangleAlert className="size-4 shrink-0 text-red-600 dark:text-red-400" />
          <span className="flex-1">Não foi possível carregar o histórico da motobomba.</span>
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setCarga({ estado: "carregando" })
              setTentativa((t) => t + 1)
            }}
          >
            Tentar novamente
          </Button>
        </div>
      )}

      {carga.estado === "pronto" && <Conteudo h={carga.historico} />}

      {(carga.estado === "pronto" || carga.estado === "erro") && <div>{voltar}</div>}
    </div>
  )
}

const rotuloClasse = "text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"
const celula = "px-4 py-3 first:pl-5 last:pr-5"

function Conteudo({ h }: { h: MotobombaHistorico }) {
  const navigate = useNavigate()
  const resumo: [string, string][] = [
    ["Código da motobomba", h.codigo_produto_famac],
    ["OPs", String(h.total_ops)],
    ["Ocorrências", String(h.total_ocorrencias)],
    ["Laudos e decisões", String(h.total_laudos)],
    ["Última ocorrência", h.ultima_ocorrencia_em ? formatarData(h.ultima_ocorrencia_em) : "—"],
  ]

  return (
    <>
      <header>
        <h1 className="text-xl leading-tight font-bold tracking-tight">
          Motobomba <span className="font-mono">{h.codigo_produto_famac}</span>
        </h1>
        <p className="mt-1 text-xs text-muted-foreground">
          Agrupado pelo código da motobomba; a OP identifica cada unidade fabricada.
        </p>
      </header>

      <section className="rounded-xl border bg-card px-5 py-4">
        <dl className="grid grid-cols-2 gap-x-6 gap-y-3 md:grid-cols-5">
          {resumo.map(([rotulo, valor]) => (
            <div key={rotulo}>
              <dt className="text-[10px] text-muted-foreground">{rotulo}</dt>
              <dd className="mt-0.5 font-mono text-[13px] font-medium">{valor}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="overflow-hidden rounded-xl border bg-card">
        <div className="flex flex-wrap items-baseline justify-between gap-2 px-5 pt-4 pb-3">
          <h2 className={rotuloClasse}>Ocorrências desta motobomba (todas as OPs)</h2>
          {h.total_ocorrencias > h.ocorrencias.length && (
            <span className="text-[11px] text-muted-foreground">
              Mostrando as {h.ocorrencias.length} mais recentes de {h.total_ocorrencias}.
            </span>
          )}
        </div>
        {h.ocorrencias.length === 0 ? (
          <p className="border-t px-5 py-8 text-center text-[13px] text-muted-foreground">
            Nenhuma ocorrência registrada para esta motobomba.
          </p>
        ) : (
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                {["Ocorrência", "OP", "Cliente", "Status", "Aberta em", "Laudo"].map((t) => (
                  <TableHead
                    key={t}
                    className="h-9 px-4 text-[10px] font-semibold tracking-wider text-muted-foreground uppercase first:pl-5 last:pr-5"
                  >
                    {t}
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {h.ocorrencias.map((o) => {
                const st = statusConfig[o.status]
                const abrir = () => navigate(`/ocorrencias/${o.id}`)
                return (
                  <TableRow
                    key={o.id}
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
                    <TableCell className={cn(celula, "font-mono text-xs font-semibold")}>
                      <Link to={`/ocorrencias/${o.id}`} className="hover:underline" onClick={(e) => e.stopPropagation()}>
                        {codigoOcorrencia(o.id)}
                      </Link>
                      {o.numero_rat && (
                        <span className="ml-1.5 font-normal text-muted-foreground">· RAT {o.numero_rat}</span>
                      )}
                    </TableCell>
                    <TableCell className={cn(celula, "font-mono text-xs")}>{o.numero_op ?? "—"}</TableCell>
                    <TableCell className={cn(celula, "text-[12.5px]")}>{o.cliente_nome}</TableCell>
                    <TableCell className={celula}>
                      <Badge variant="outline" className={cn("h-4.5 gap-1.5 px-2 text-[10.5px]", st.badge)}>
                        <span className={cn("size-1.5 rounded-full", st.dot)} />
                        {st.label}
                      </Badge>
                    </TableCell>
                    <TableCell className={cn(celula, "text-[12.5px]")}>{formatarData(o.data_abertura)}</TableCell>
                    <TableCell className={cn(celula, "text-[12.5px]")}>
                      {o.tem_laudo ? (
                        <span className="inline-flex items-center gap-1 text-emerald-800 dark:text-emerald-300">
                          <FileCheck className="size-3.5" />
                          Sim
                        </span>
                      ) : (
                        <span className="text-muted-foreground">—</span>
                      )}
                    </TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        )}
      </section>
    </>
  )
}
