import { useEffect, useState } from "react"
import { useNavigate } from "react-router-dom"
import { FileSearch, Search, TriangleAlert } from "lucide-react"

import { BaixarPdfButton } from "@/components/BaixarPdfButton"
import { Paginacao } from "@/components/Paginacao"
import { usePaginacao } from "@/lib/paginacao"
import { Badge } from "@/components/ui/badge"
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
import { getLaudos, type LaudoHistorico } from "@/lib/api"
import { codigoOcorrencia, desfechoLabels, formatarData, garantiaClasse } from "@/lib/ocorrencias"
import { ESPERA_BUSCA_MS } from "@/lib/constantes"
import { cn } from "@/lib/utils"



type Carga =
  | { estado: "carregando" }
  | { estado: "erro" }
  | { estado: "pronto"; laudos: LaudoHistorico[] }

export function HistoricoPage() {
  const [busca, setBusca] = useState("")
  const [termo, setTermo] = useState("")
  const [carga, setCarga] = useState<Carga>({ estado: "carregando" })
  const [tentativa, setTentativa] = useState(0)

  // A busca vai para o backend (parâmetro q) depois de uma pausa na digitação.
  useEffect(() => {
    const t = setTimeout(() => setTermo(busca.trim()), ESPERA_BUSCA_MS)
    return () => clearTimeout(t)
  }, [busca])

  useEffect(() => {
    const controle = new AbortController()
    getLaudos(termo || undefined, controle.signal)
      .then((laudos) => setCarga({ estado: "pronto", laudos }))
      .catch(() => {
        if (!controle.signal.aborted) setCarga({ estado: "erro" })
      })
    return () => controle.abort()
  }, [termo, tentativa])

  function tentarNovamente() {
    setCarga({ estado: "carregando" })
    setTentativa((t) => t + 1)
  }

  const laudos = carga.estado === "pronto" ? carga.laudos : []
  const paginacao = usePaginacao(laudos, termo)

  return (
    <div className="mx-auto flex w-full max-w-400 flex-col gap-3.5 p-8">
      <header className="mb-2">
        <h1 className="text-xl leading-tight font-bold tracking-tight">Histórico de laudos</h1>
        {carga.estado === "pronto" ? (
          <p className="mt-1 text-xs text-muted-foreground">
            {termo
              ? `${laudos.length} ${laudos.length === 1 ? "resultado" : "resultados"} para “${termo}”`
              : `${laudos.length} ${laudos.length === 1 ? "laudo ou decisão registrada" : "laudos e decisões registrados"}`}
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
            Não foi possível carregar o histórico. Verifique se o servidor está em execução e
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
          placeholder="Buscar nº do laudo, motobomba ou OP..."
          aria-label="Buscar por número do laudo, código da motobomba ou OP"
          className="h-8.5 rounded-lg bg-card pl-9 text-[13px]"
        />
      </div>

      <div className="overflow-hidden rounded-xl border bg-card">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <HeadCell>Laudo</HeadCell>
              <HeadCell>Ocorrência</HeadCell>
              <HeadCell>Motobomba</HeadCell>
              <HeadCell>Tipo de falha</HeadCell>
              <HeadCell>Garantia</HeadCell>
              <HeadCell>Desfecho</HeadCell>
              <HeadCell>Analista</HeadCell>
              <HeadCell className="text-right">PDF</HeadCell>
            </TableRow>
          </TableHeader>
          <TableBody>
            {carga.estado === "carregando" &&
              Array.from({ length: 5 }, (_, i) => <LinhaSkeleton key={i} />)}

            {paginacao.visiveis.map((l) => (
              <LinhaLaudo key={l.numero_laudo} laudo={l} />
            ))}

            {carga.estado === "pronto" && laudos.length === 0 && (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={8} className="py-12 text-center">
                  <FileSearch className="mx-auto size-6 text-muted-foreground" />
                  <p className="mt-2 text-[13px] font-medium">
                    {termo ? "Nenhum laudo encontrado." : "Nenhum laudo emitido ainda."}
                  </p>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {termo
                      ? "Confira o número do laudo, o código da motobomba ou a OP."
                      : "Os laudos e decisões aparecem aqui assim que forem registrados nas ocorrências."}
                  </p>
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
        {carga.estado === "pronto" && laudos.length > 0 && (
          <div className="border-t bg-table-header px-5 py-3">
            <Paginacao {...paginacao} total={laudos.length} rotulo="laudos e decisões" />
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

function LinhaLaudo({ laudo: l }: { laudo: LaudoHistorico }) {
  const navigate = useNavigate()
  const abrir = () => navigate(`/historico/${encodeURIComponent(l.numero_laudo)}`)
  const garantia = l.garantia_procedente ? "procedente" : "improcedente"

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
      <TableCell className={celula}>
        <div className="font-mono text-xs font-semibold">{l.numero_laudo}</div>
        <div className="mt-0.5 text-[10px] text-muted-foreground">{formatarData(l.data_emissao)}</div>
      </TableCell>
      <TableCell className={cn(celula, "font-mono text-[12px]")}>
        {codigoOcorrencia(l.ocorrencia_id)}
      </TableCell>
      <TableCell className={celula}>
        <div className="font-mono text-xs font-semibold">{l.codigo_produto_famac || "—"}</div>
        <div className="mt-0.5 font-mono text-[10px] text-muted-foreground">
          {l.numero_op ? `OP ${l.numero_op}` : "—"}
        </div>
      </TableCell>
      <TableCell className={cn(celula, "text-[12.5px]")}>{l.tipo_falha}</TableCell>
      <TableCell className={celula}>
        <Badge variant="outline" className={cn("h-4.5 px-2 text-[10.5px]", garantiaClasse[garantia])}>
          {l.garantia_procedente ? "Procedente" : "Improcedente"}
        </Badge>
      </TableCell>
      <TableCell className={cn(celula, "text-[12.5px]")}>{desfechoLabels[l.desfecho]}</TableCell>
      <TableCell className={cn(celula, "text-[12.5px]")}>{l.analista}</TableCell>
      <TableCell className={cn(celula, "text-right")}>
        {l.tem_pdf ? (
          <BaixarPdfButton
            ocorrenciaId={l.ocorrencia_id}
            numeroLaudo={l.numero_laudo}
            rotulo="PDF"
            className="h-7 gap-1 px-2 text-[11px]"
          />
        ) : (
          <span className="text-[11px] text-muted-foreground">—</span>
        )}
      </TableCell>
    </TableRow>
  )
}

function LinhaSkeleton() {
  return (
    <TableRow className="hover:bg-transparent">
      {Array.from({ length: 8 }, (_, i) => (
        <TableCell key={i} className={celula}>
          <Skeleton className="h-3.5 w-16" />
        </TableCell>
      ))}
    </TableRow>
  )
}
