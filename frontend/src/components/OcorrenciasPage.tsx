import { useEffect, useMemo, useState } from "react"
import {
  CircleCheck,
  Clock,
  FolderOpen,
  Plus,
  Search,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react"

import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { getOcorrencias, type Ocorrencia, type StatusOcorrencia } from "@/lib/api"
import { cn } from "@/lib/utils"

const DIAS_SEM_ATUALIZACAO = 5
const MS_POR_DIA = 24 * 60 * 60 * 1000

type FiltroStatus = StatusOcorrencia | "todos"

const statusConfig: Record<
  StatusOcorrencia,
  { label: string; badge: string; dot: string; chip: string }
> = {
  aberta: {
    label: "Aberta",
    badge: "border-amber-300 bg-amber-50 text-amber-800",
    dot: "bg-amber-500",
    chip: "bg-amber-50 text-amber-800",
  },
  em_analise: {
    label: "Em análise",
    badge: "border-blue-200 bg-blue-50 text-blue-700",
    dot: "bg-blue-500",
    chip: "bg-blue-50 text-blue-700",
  },
  aguardando_info: {
    label: "Aguardando info",
    badge: "border-violet-200 bg-violet-50 text-violet-700",
    dot: "bg-violet-500",
    chip: "bg-violet-50 text-violet-700",
  },
  concluida: {
    label: "Concluída",
    badge: "border-green-200 bg-green-50 text-green-700",
    dot: "bg-green-500",
    chip: "bg-green-50 text-green-700",
  },
}

const filtroItems: Record<FiltroStatus, string> = {
  todos: "Todos os status",
  aberta: statusConfig.aberta.label,
  em_analise: statusConfig.em_analise.label,
  aguardando_info: statusConfig.aguardando_info.label,
  concluida: statusConfig.concluida.label,
}

// O backend grava datetime.utcnow() e serializa sem fuso; sem o "Z" o JS
// interpretaria a data como horário local.
function parseDataUtc(iso: string): Date {
  return new Date(/(Z|[+-]\d{2}:?\d{2})$/.test(iso) ? iso : `${iso}Z`)
}

function diasDesde(iso: string): number {
  return Math.floor((Date.now() - parseDataUtc(iso).getTime()) / MS_POR_DIA)
}

function semAtualizacao(o: Ocorrencia): boolean {
  return o.status === "aberta" && diasDesde(o.data_abertura) > DIAS_SEM_ATUALIZACAO
}

function formatarData(iso: string): string {
  return parseDataUtc(iso).toLocaleDateString("pt-BR")
}

function codigoOcorrencia(id: number): string {
  return `OC-${String(id).padStart(4, "0")}`
}

function iniciais(nome: string): string {
  const partes = nome.trim().split(/\s+/)
  const primeira = partes[0]?.[0] ?? ""
  const ultima = partes.length > 1 ? partes[partes.length - 1][0] : ""
  return (primeira + ultima).toUpperCase()
}

function normalizar(texto: string): string {
  return texto
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
}

type Carga =
  | { estado: "carregando" }
  | { estado: "erro" }
  | { estado: "pronto"; ocorrencias: Ocorrencia[] }

export function OcorrenciasPage() {
  const [carga, setCarga] = useState<Carga>({ estado: "carregando" })
  const [tentativa, setTentativa] = useState(0)
  const [busca, setBusca] = useState("")
  const [filtro, setFiltro] = useState<FiltroStatus>("todos")

  useEffect(() => {
    let cancelado = false
    getOcorrencias()
      .then((ocorrencias) => {
        if (!cancelado) setCarga({ estado: "pronto", ocorrencias })
      })
      .catch(() => {
        if (!cancelado) setCarga({ estado: "erro" })
      })
    return () => {
      cancelado = true
    }
  }, [tentativa])

  function tentarNovamente() {
    setCarga({ estado: "carregando" })
    setTentativa((t) => t + 1)
  }

  const ocorrencias = useMemo(
    () => (carga.estado === "pronto" ? carga.ocorrencias : []),
    [carga]
  )

  const contagem = useMemo(() => {
    const porStatus: Record<StatusOcorrencia, number> = {
      aberta: 0,
      em_analise: 0,
      aguardando_info: 0,
      concluida: 0,
    }
    for (const o of ocorrencias) porStatus[o.status]++
    return porStatus
  }, [ocorrencias])

  const totalSemAtualizacao = useMemo(
    () => ocorrencias.filter(semAtualizacao).length,
    [ocorrencias]
  )

  const filtradas = useMemo(() => {
    const termo = normalizar(busca.trim())
    return ocorrencias.filter((o) => {
      if (filtro !== "todos" && o.status !== filtro) return false
      if (!termo) return true
      return [o.cliente_nome, o.motor.modelo, o.motor.numero_serie].some((campo) =>
        normalizar(campo).includes(termo)
      )
    })
  }, [ocorrencias, busca, filtro])

  const carregando = carga.estado === "carregando"
  const pronto = carga.estado === "pronto"

  return (
    <div className="mx-auto flex w-full max-w-400 flex-col gap-3.5 p-8">
      <header className="mb-2 flex items-start justify-between gap-4">
        <div>
          <h1 className="text-xl leading-tight font-bold tracking-tight">
            Ocorrências
          </h1>
          {carga.estado === "pronto" ? (
            <p className="mt-1 text-xs text-muted-foreground">
              {ocorrencias.length}{" "}
              {ocorrencias.length === 1 ? "chamado cadastrado" : "chamados cadastrados"}
            </p>
          ) : (
            carregando && <Skeleton className="mt-1.5 h-3 w-32" />
          )}
        </div>
        <Button
          className="h-8.5 gap-2 px-3.5 text-xs font-semibold"
          onClick={() => alert("Nova ocorrência: funcionalidade em desenvolvimento.")}
        >
          <Plus className="size-4" />
          Nova ocorrência
        </Button>
      </header>

      <section className="grid grid-cols-1 gap-3.5 sm:grid-cols-3">
        <StatCard
          label="Abertas"
          valor={pronto ? contagem.aberta : null}
          icon={FolderOpen}
          carregando={carregando}
          iconeClasse="bg-amber-100 text-amber-600"
          valorClasse="text-amber-800"
        />
        <StatCard
          label="Em análise"
          valor={pronto ? contagem.em_analise : null}
          icon={Clock}
          carregando={carregando}
          iconeClasse="bg-blue-100 text-blue-600"
          valorClasse="text-blue-800"
        />
        <StatCard
          label="Concluídas"
          valor={pronto ? contagem.concluida : null}
          icon={CircleCheck}
          carregando={carregando}
          iconeClasse="bg-green-100 text-green-600"
          valorClasse="text-green-800"
        />
      </section>

      {carga.estado === "erro" && (
        <div
          role="alert"
          className="flex flex-wrap items-center gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
        >
          <TriangleAlert className="size-4 shrink-0 text-red-600" />
          <span className="flex-1">
            Não foi possível carregar as ocorrências. Verifique se o servidor está
            em execução e tente novamente.
          </span>
          <Button variant="outline" size="sm" onClick={tentarNovamente}>
            Tentar novamente
          </Button>
        </div>
      )}

      {totalSemAtualizacao > 0 && (
        <div className="mt-2 flex items-center gap-2.5 rounded-lg border border-orange-200 bg-orange-50 px-3.5 py-2 text-xs text-orange-800">
          <TriangleAlert className="size-3.5 shrink-0 text-orange-600" />
          {totalSemAtualizacao}{" "}
          {totalSemAtualizacao === 1 ? "ocorrência sem atualização" : "ocorrências sem atualização"}{" "}
          há mais de {DIAS_SEM_ATUALIZACAO} dias — requer atenção.
        </div>
      )}

      <div className="flex items-center gap-3">
        <div className="relative w-80 max-w-full">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            placeholder="Buscar por cliente ou motor..."
            aria-label="Buscar por cliente ou motor"
            className="h-8.5 rounded-lg bg-card pl-9 text-[13px]"
          />
        </div>
        <Select
          value={filtro}
          items={filtroItems}
          onValueChange={(valor) => setFiltro((valor as FiltroStatus | null) ?? "todos")}
        >
          <SelectTrigger
            aria-label="Filtrar por status"
            className="h-8.5 min-w-32.5 bg-card text-[13px]"
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent alignItemWithTrigger={false} align="start">
            {Object.entries(filtroItems).map(([valor, label]) => (
              <SelectItem key={valor} value={valor}>
                {label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="overflow-hidden rounded-xl border bg-card">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <HeadCell className="w-[30%]">Cliente</HeadCell>
              <HeadCell className="w-[14%]">Motor</HeadCell>
              <HeadCell className="w-[21%]">Técnico responsável</HeadCell>
              <HeadCell className="w-[16%]">Status</HeadCell>
              <HeadCell className="w-[19%]">Data de abertura</HeadCell>
            </TableRow>
          </TableHeader>
          <TableBody>
            {carregando &&
              Array.from({ length: 5 }, (_, i) => <LinhaSkeleton key={i} />)}

            {carga.estado === "pronto" &&
              filtradas.map((o) => <LinhaOcorrencia key={o.id} ocorrencia={o} />)}

            {carga.estado === "pronto" && filtradas.length === 0 && (
              <TableRow className="hover:bg-transparent">
                <TableCell
                  colSpan={5}
                  className="py-10 text-center text-[13px] text-muted-foreground"
                >
                  {ocorrencias.length === 0
                    ? "Nenhuma ocorrência cadastrada."
                    : "Nenhuma ocorrência encontrada para os filtros aplicados."}
                </TableCell>
              </TableRow>
            )}

            {carga.estado === "erro" && (
              <TableRow className="hover:bg-transparent">
                <TableCell
                  colSpan={5}
                  className="py-10 text-center text-[13px] text-muted-foreground"
                >
                  Nenhum dado para exibir.
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>

        {carga.estado === "pronto" && (
          <div className="flex items-center justify-between gap-3 border-t px-5 py-3">
            <span className="text-[10px] text-muted-foreground">
              {filtradas.length} de {ocorrencias.length} ocorrências
            </span>
            <div className="flex flex-wrap justify-end gap-1.5">
              {(Object.keys(statusConfig) as StatusOcorrencia[])
                .filter((s) => contagem[s] > 0)
                .map((s) => (
                  <span
                    key={s}
                    className={cn(
                      "rounded-md px-2 py-0.5 text-[9px] font-medium",
                      statusConfig[s].chip
                    )}
                  >
                    {contagem[s]} {statusConfig[s].label}
                  </span>
                ))}
            </div>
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

interface StatCardProps {
  label: string
  valor: number | null
  icon: LucideIcon
  carregando: boolean
  iconeClasse: string
  valorClasse: string
}

function StatCard({
  label,
  valor,
  icon: Icon,
  carregando,
  iconeClasse,
  valorClasse,
}: StatCardProps) {
  return (
    <div className="flex items-center gap-3.5 rounded-xl border bg-card px-4.5 py-3.25">
      <div
        className={cn(
          "flex size-8.5 shrink-0 items-center justify-center rounded-lg",
          iconeClasse
        )}
      >
        <Icon className="size-4.5" />
      </div>
      <div>
        <div className="text-[10px] leading-none font-semibold tracking-wider text-muted-foreground uppercase">
          {label}
        </div>
        {carregando ? (
          <Skeleton className="mt-1.5 h-6 w-8" />
        ) : (
          <div className={cn("mt-1.5 text-2xl leading-none font-bold", valorClasse)}>
            {valor ?? "–"}
          </div>
        )}
      </div>
    </div>
  )
}

function LinhaOcorrencia({ ocorrencia: o }: { ocorrencia: Ocorrencia }) {
  const atrasada = semAtualizacao(o)
  const status = statusConfig[o.status]

  return (
    <TableRow className={cn(atrasada && "bg-red-50/50 hover:bg-red-50/80")}>
      <TableCell
        className={cn(
          "px-4 py-3.25 first:pl-5 last:pr-5",
          atrasada && "shadow-[inset_3px_0_0_var(--color-red-500)]"
        )}
      >
        <div className="text-xs font-semibold">{o.cliente_nome}</div>
        <div className="mt-0.5 font-mono text-[10px] text-muted-foreground">
          {codigoOcorrencia(o.id)}
        </div>
      </TableCell>
      <TableCell className="px-4 py-3.25 first:pl-5 last:pr-5">
        <div className="text-xs font-semibold">{o.motor.modelo}</div>
        <div className="mt-0.5 font-mono text-[10px] text-muted-foreground">
          {o.motor.numero_serie}
        </div>
      </TableCell>
      <TableCell className="px-4 py-3.25 first:pl-5 last:pr-5">
        <div className="flex items-center gap-2">
          <Avatar className="size-5.5">
            <AvatarFallback className="bg-primary text-[9px] font-semibold text-primary-foreground">
              {iniciais(o.tecnico.nome)}
            </AvatarFallback>
          </Avatar>
          <span className="text-[12.5px]">{o.tecnico.nome}</span>
        </div>
      </TableCell>
      <TableCell className="px-4 py-3.25 first:pl-5 last:pr-5">
        <div className="flex items-center gap-2">
          <Badge
            variant="outline"
            className={cn("h-4.5 gap-1.5 px-2 text-[10.5px]", status.badge)}
          >
            <span className={cn("size-1.5 rounded-full", status.dot)} />
            {status.label}
          </Badge>
          {atrasada && (
            <TriangleAlert
              className="size-3.5 shrink-0 text-red-500"
              aria-label="Sem atualização"
            />
          )}
        </div>
      </TableCell>
      <TableCell className="px-4 py-3.25 first:pl-5 last:pr-5">
        <div className="text-[12.5px]">{formatarData(o.data_abertura)}</div>
        {atrasada && (
          <div className="mt-0.5 text-[10px] text-red-500">
            {diasDesde(o.data_abertura)} dias sem atualização
          </div>
        )}
      </TableCell>
    </TableRow>
  )
}

function LinhaSkeleton() {
  return (
    <TableRow className="hover:bg-transparent">
      <TableCell className="px-4 py-3.25 first:pl-5 last:pr-5">
        <Skeleton className="h-3.5 w-36" />
        <Skeleton className="mt-1.5 h-2.5 w-14" />
      </TableCell>
      <TableCell className="px-4 py-3.25 first:pl-5 last:pr-5">
        <Skeleton className="h-3.5 w-14" />
        <Skeleton className="mt-1.5 h-2.5 w-20" />
      </TableCell>
      <TableCell className="px-4 py-3.25 first:pl-5 last:pr-5">
        <div className="flex items-center gap-2">
          <Skeleton className="size-5.5 rounded-full" />
          <Skeleton className="h-3.5 w-24" />
        </div>
      </TableCell>
      <TableCell className="px-4 py-3.25 first:pl-5 last:pr-5">
        <Skeleton className="h-4.5 w-20 rounded-full" />
      </TableCell>
      <TableCell className="px-4 py-3.25 first:pl-5 last:pr-5">
        <Skeleton className="h-3.5 w-20" />
      </TableCell>
    </TableRow>
  )
}
