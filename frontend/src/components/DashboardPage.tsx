import { useEffect, useState, type ReactNode } from "react"
import { Link } from "react-router-dom"
import { ChevronRight, TriangleAlert } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { getDashboard, type Dashboard, type Desfecho, type StatusOcorrencia } from "@/lib/api"
import { desfechoLabels, statusConfig } from "@/lib/ocorrencias"
import { cn } from "@/lib/utils"

const rotuloClasse =
  "text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"

type Carga = { estado: "carregando" } | { estado: "erro" } | { estado: "pronto"; dados: Dashboard }

function porcentagem(valor: number): string {
  return valor.toLocaleString("pt-BR", { style: "percent", maximumFractionDigits: 0 })
}

export function DashboardPage() {
  const [carga, setCarga] = useState<Carga>({ estado: "carregando" })
  const [tentativa, setTentativa] = useState(0)

  useEffect(() => {
    let cancelado = false
    getDashboard()
      .then((dados) => {
        if (!cancelado) setCarga({ estado: "pronto", dados })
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

  return (
    <div className="mx-auto flex w-full max-w-400 flex-col gap-3.5 p-8">
      <header className="mb-2">
        <h1 className="text-xl leading-tight font-bold tracking-tight">Relatórios</h1>
        <p className="mt-1 text-xs text-muted-foreground">
          Visão geral das ocorrências, laudos e do uso da IA.
        </p>
      </header>

      {carga.estado === "carregando" && <DashboardSkeleton />}

      {carga.estado === "erro" && (
        <div
          role="alert"
          className="flex flex-wrap items-center gap-3 rounded-xl border border-red-400 bg-red-50 px-4 py-3 text-sm text-red-800 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300"
        >
          <TriangleAlert className="size-4 shrink-0 text-red-600 dark:text-red-400" />
          <span className="flex-1">
            Não foi possível carregar o dashboard. Verifique se o servidor está em execução e
            tente novamente.
          </span>
          <Button variant="outline" size="sm" onClick={tentarNovamente}>
            Tentar novamente
          </Button>
        </div>
      )}

      {carga.estado === "pronto" && <Conteudo d={carga.dados} />}
    </div>
  )
}

function Conteudo({ d }: { d: Dashboard }) {
  const status = Object.keys(statusConfig) as StatusOcorrencia[]
  const desfechos = (Object.keys(desfechoLabels) as Desfecho[]).map((k) => ({
    rotulo: desfechoLabels[k],
    total: d.por_desfecho[k] ?? 0,
  }))
  const tipos = d.laudos_por_tipo_falha.map((t) => ({ rotulo: t.tipo_falha, total: t.total }))

  return (
    <>
      <section className="grid grid-cols-2 gap-3.5 md:grid-cols-3 xl:grid-cols-6">
        <Numero rotulo="Ocorrências" valor={d.total_ocorrencias} />
        {status.map((s) => (
          <Numero
            key={s}
            rotulo={statusConfig[s].label}
            valor={d.por_status[s] ?? 0}
            ponto={statusConfig[s].dot}
          />
        ))}
        <Numero
          rotulo={`Sem atualização (+${d.dias_sem_atualizacao} dias)`}
          valor={d.sem_atualizacao}
          alerta={d.sem_atualizacao > 0}
        />
      </section>

      <section className="grid grid-cols-1 gap-3.5 lg:grid-cols-3">
        <Cartao titulo="Laudos e decisões">
          <div className="text-3xl leading-none font-bold">{d.total_laudos}</div>
          <div className="mt-4 flex flex-col gap-2.5">
            <Barra rotulo="Garantia procedente" total={d.por_garantia.procedente} max={d.total_laudos} />
            <Barra rotulo="Garantia improcedente" total={d.por_garantia.improcedente} max={d.total_laudos} />
          </div>
        </Cartao>
        <Cartao titulo="Laudos por tipo de falha">
          <Barras itens={tipos} vazio="Nenhum laudo emitido ainda." />
        </Cartao>
        <Cartao titulo="Laudos por desfecho">
          <Barras itens={desfechos} vazio="Nenhum laudo emitido ainda." />
        </Cartao>
      </section>

      <section className="grid grid-cols-1 gap-3.5 lg:grid-cols-3">
        <Cartao titulo="Motobombas cadastradas">
          <div className="text-3xl leading-none font-bold">{d.total_motobombas}</div>
          <p className="mt-3 text-[11px] text-muted-foreground">
            Agrupado pelo código da motobomba; a OP identifica cada unidade fabricada.
          </p>
          <Link
            to="/motobombas"
            className="mt-3 inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground hover:underline"
          >
            Ver todas as motobombas
            <ChevronRight className="size-3.5" />
          </Link>
        </Cartao>
        <div className="lg:col-span-2">
          <Reincidentes itens={d.motobombas_reincidentes} />
        </div>
      </section>

      <IaAnalista ia={d.ia} />
    </>
  )
}

function Reincidentes({ itens }: { itens: Dashboard["motobombas_reincidentes"] }) {
  return (
    <Cartao titulo="Motobombas com mais de uma ocorrência">
      {itens.length === 0 ? (
        <p className="text-[13px] text-muted-foreground">
          Nenhuma motobomba com mais de uma ocorrência ainda.
        </p>
      ) : (
        <ol data-zebra className="flex flex-col divide-y">
          {itens.map((m, i) => (
            <li key={m.codigo_produto_famac}>
              <Link
                to={`/motobombas/${encodeURIComponent(m.codigo_produto_famac)}`}
                className="flex items-center gap-3 rounded-md px-1 py-2 hover:bg-(--list-hover)"
              >
                <span className="w-4 text-right text-[11px] text-muted-foreground tabular-nums">{i + 1}</span>
                <span className="flex-1 font-mono text-xs">
                  <span className="font-semibold">{m.codigo_produto_famac}</span>
                  <span className="text-muted-foreground">
                    {" "}
                    · {m.total_ops} {m.total_ops === 1 ? "OP" : "OPs"}
                  </span>
                </span>
                <span className="text-xs tabular-nums">
                  <span className="font-semibold">{m.total_ocorrencias}</span> ocorrências
                </span>
                <span className="w-20 text-right text-xs text-muted-foreground tabular-nums">
                  {m.total_laudos} {m.total_laudos === 1 ? "laudo" : "laudos"}
                </span>
              </Link>
            </li>
          ))}
        </ol>
      )}
      <p className="mt-3 text-[11px] text-muted-foreground">
        As 5 que mais voltaram, só entre as que têm 2 ou mais ocorrências.
      </p>
    </Cartao>
  )
}

function IaAnalista({ ia }: { ia: Dashboard["ia"] }) {
  const itens: [string, number, string][] = [
    ["Concordou", ia.ia_concordou, "Analista escolheu exatamente o conjunto de tipos de falha sugerido pela IA"],
    ["Discordou", ia.ia_discordou, "O conjunto de tipos de falha escolhido é diferente do sugerido pela IA"],
    ["Sem sugestão", ia.ia_sem_sugestao, "IA analisou, mas não sugeriu um tipo"],
    ["IA não usada", ia.ia_nao_usada, "Laudo emitido sem análise por IA"],
  ]
  return (
    <Cartao titulo="IA x analista">
      <div className="flex flex-col gap-5 md:flex-row md:items-start">
        <div className="md:w-56">
          <div className="text-[10px] text-muted-foreground">Taxa de concordância</div>
          {ia.taxa_concordancia === null ? (
            <div className="mt-1 text-sm font-semibold text-muted-foreground">
              Sem dados suficientes
            </div>
          ) : (
            <>
              <div className="mt-1 text-3xl leading-none font-bold">
                {porcentagem(ia.taxa_concordancia)}
              </div>
              <div className="mt-1 text-[10.5px] text-muted-foreground">
                {ia.ia_concordou} de {ia.ia_concordou + ia.ia_discordou} laudos com sugestão
              </div>
            </>
          )}
        </div>
        <dl className="grid flex-1 grid-cols-2 gap-3 md:grid-cols-4">
          {itens.map(([rotulo, valor, dica]) => (
            <div key={rotulo} className="rounded-lg border bg-muted/40 px-3 py-2.5" title={dica}>
              <dt className="text-[10px] text-muted-foreground">{rotulo}</dt>
              <dd className="mt-1 text-xl leading-none font-bold">{valor}</dd>
            </div>
          ))}
        </dl>
      </div>
      <p className="mt-4 text-[11px] text-muted-foreground">
        Sugestão de apoio: a decisão final é do analista.
      </p>
    </Cartao>
  )
}

function Cartao({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className="rounded-xl border bg-card px-5 py-4">
      <h2 className={rotuloClasse}>{titulo}</h2>
      <div className="mt-3">{children}</div>
    </section>
  )
}

function Numero({
  rotulo,
  valor,
  ponto,
  alerta = false,
}: {
  rotulo: string
  valor: number
  ponto?: string
  alerta?: boolean
}) {
  return (
    <div
      className={cn(
        "rounded-xl border bg-card px-4.5 py-3.25",
        alerta && "border-amber-500 bg-amber-50 dark:border-orange-500/30 dark:bg-orange-500/10"
      )}
    >
      <div className="flex items-center gap-1.5 text-[10px] leading-tight font-semibold tracking-wider text-muted-foreground uppercase">
        {ponto && <span className={cn("size-1.5 shrink-0 rounded-full", ponto)} />}
        {alerta && <TriangleAlert className="size-3 shrink-0 text-amber-600 dark:text-orange-400" />}
        {rotulo}
      </div>
      <div
        className={cn(
          "mt-1.5 text-2xl leading-none font-bold",
          alerta && "text-amber-800 dark:text-orange-300"
        )}
      >
        {valor}
      </div>
    </div>
  )
}

function Barras({ itens, vazio }: { itens: { rotulo: string; total: number }[]; vazio: string }) {
  const max = Math.max(0, ...itens.map((i) => i.total))
  if (max === 0) return <p className="text-[13px] text-muted-foreground">{vazio}</p>
  return (
    <div className="flex flex-col gap-2.5">
      {itens.map((i) => (
        <Barra key={i.rotulo} rotulo={i.rotulo} total={i.total} max={max} />
      ))}
    </div>
  )
}

function Barra({ rotulo, total, max }: { rotulo: string; total: number; max: number }) {
  const largura = max > 0 ? (total / max) * 100 : 0
  return (
    <div>
      <div className="flex items-baseline justify-between gap-2 text-xs">
        <span>{rotulo}</span>
        <span className="font-mono font-semibold">{total}</span>
      </div>
      <div className="mt-1 h-2 overflow-hidden rounded-full bg-muted" aria-hidden>
        <div className="h-full rounded-full bg-primary" style={{ width: `${largura}%` }} />
      </div>
    </div>
  )
}

function DashboardSkeleton() {
  return (
    <>
      <div className="grid grid-cols-2 gap-3.5 md:grid-cols-3 xl:grid-cols-6">
        {Array.from({ length: 6 }, (_, i) => (
          <Skeleton key={i} className="h-17 rounded-xl" />
        ))}
      </div>
      <div className="grid grid-cols-1 gap-3.5 lg:grid-cols-3">
        {Array.from({ length: 3 }, (_, i) => (
          <Skeleton key={i} className="h-44 rounded-xl" />
        ))}
      </div>
      <Skeleton className="h-36 rounded-xl" />
    </>
  )
}
