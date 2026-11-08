import { useEffect, useState, type ReactNode } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import { ArrowLeft, ChevronRight, ExternalLink, ImageOff, TriangleAlert } from "lucide-react"

import { BaixarPdfButton } from "@/components/BaixarPdfButton"
import { ImagemProtegida } from "@/components/ImagemProtegida"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog"
import { Skeleton } from "@/components/ui/skeleton"
import { getLaudo, getLaudos, getOcorrencia, type Evidencia, type Laudo, type OcorrenciaDetalhe } from "@/lib/api"
import { codigoOcorrencia, desfechoLabels, formatarData, garantiaClasse } from "@/lib/ocorrencias"
import { cn } from "@/lib/utils"

const rotuloClasse = "text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"

type Carga =
  | { estado: "carregando" }
  | { estado: "nao_encontrado" }
  | { estado: "erro" }
  | { estado: "pronto"; laudo: Laudo; ocorrencia: OcorrenciaDetalhe }

/** O endereço usa o número do laudo; a busca do Histórico devolve a ocorrência dele. */
async function carregar(numero: string): Promise<Carga> {
  const achado = (await getLaudos(numero)).find((l) => l.numero_laudo === numero)
  if (!achado) return { estado: "nao_encontrado" }
  const id = achado.ocorrencia_id
  const [laudo, ocorrencia] = await Promise.all([getLaudo(id), getOcorrencia(String(id))])
  return laudo ? { estado: "pronto", laudo, ocorrencia } : { estado: "nao_encontrado" }
}

function nomeArquivo(caminho: string): string {
  return caminho.split("/").pop() ?? caminho
}

export function LaudoPage() {
  const { numero = "" } = useParams()
  return <Tela key={numero} numero={numero} />
}

function Tela({ numero }: { numero: string }) {
  const navigate = useNavigate()
  const [carga, setCarga] = useState<Carga>({ estado: "carregando" })
  const [tentativa, setTentativa] = useState(0)
  const [fotoAberta, setFotoAberta] = useState<Evidencia | null>(null)

  useEffect(() => {
    let ativo = true
    carregar(numero)
      .then((c) => ativo && setCarga(c))
      .catch(() => ativo && setCarga({ estado: "erro" }))
    return () => {
      ativo = false
    }
  }, [numero, tentativa])

  const voltar = (
    <Button variant="ghost" size="sm" className="-ml-2 gap-1.5 text-xs" onClick={() => navigate("/historico")}>
      <ArrowLeft className="size-3.5" />
      Voltar ao histórico
    </Button>
  )

  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-3.5 p-8">
      <nav aria-label="Caminho" className="flex items-center gap-1 text-xs text-muted-foreground">
        <Link to="/historico" className="hover:text-foreground hover:underline">
          Histórico
        </Link>
        <ChevronRight className="size-3.5" />
        <span className="font-mono text-foreground">{numero}</span>
      </nav>

      {carga.estado === "carregando" && <LaudoSkeleton />}

      {carga.estado === "nao_encontrado" && (
        <div className="rounded-xl border bg-card px-5 py-8 text-center">
          <p className="text-sm font-medium">Laudo {numero} não encontrado.</p>
          <div className="mt-3">{voltar}</div>
        </div>
      )}

      {carga.estado === "erro" && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-500/30 bg-red-500/10 px-5 py-4 text-sm">
          <span className="flex items-center gap-2">
            <TriangleAlert className="size-4" />
            Não foi possível carregar o laudo.
          </span>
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

      {carga.estado === "pronto" && (
        <Conteudo laudo={carga.laudo} ocorrencia={carga.ocorrencia} voltar={voltar} onAbrir={setFotoAberta} />
      )}

      <Dialog
        open={fotoAberta !== null}
        onOpenChange={(aberto) => {
          if (!aberto) setFotoAberta(null)
        }}
      >
        <DialogContent className="sm:max-w-3xl">
          {fotoAberta && (
            <>
              <DialogTitle className="pr-8 font-mono text-xs text-muted-foreground">
                {nomeArquivo(fotoAberta.caminho_arquivo)}
              </DialogTitle>
              <ImagemProtegida
                caminho={fotoAberta.caminho_arquivo}
                alt={nomeArquivo(fotoAberta.caminho_arquivo)}
                className="max-h-[75vh] min-h-48 w-full rounded-lg object-contain"
                fallback={<FotoIndisponivel nome={nomeArquivo(fotoAberta.caminho_arquivo)} className="h-48" />}
              />
            </>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}

function Conteudo({
  laudo,
  ocorrencia: o,
  voltar,
  onAbrir,
}: {
  laudo: Laudo
  ocorrencia: OcorrenciaDetalhe
  voltar: ReactNode
  onAbrir: (e: Evidencia) => void
}) {
  const garantia = laudo.garantia_procedente ? "procedente" : "improcedente"
  const etiqueta = o.evidencias
    .filter((e) => e.tipo === "etiqueta_motor")
    .sort((a, b) => b.enviado_em.localeCompare(a.enviado_em))[0]
  const fotos = o.evidencias.filter((e) => e.tipo === "foto")

  const dados: [string, string][] = [
    [
      laudo.tipos_falha.length > 1 ? "Tipos de falha" : "Tipo de falha",
      laudo.tipos_falha.map((t) => t.nome).join(" + "),
    ],
    ["Garantia", laudo.garantia_procedente ? "Procedente" : "Improcedente"],
    ["Desfecho", desfechoLabels[laudo.desfecho]],
    ["Analista responsável", laudo.analista.nome],
    ["Emitido em", formatarData(laudo.data_emissao)],
  ]

  return (
    <>
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-xl leading-tight font-bold tracking-tight">
              {laudo.garantia_procedente ? "Decisão" : "Laudo"}{" "}
              <span className="font-mono">{laudo.numero_laudo}</span>
            </h1>
            <Badge variant="outline" className={cn("h-4.5 px-2 text-[10.5px]", garantiaClasse[garantia])}>
              Garantia {garantia}
            </Badge>
          </div>
          <p className="mt-1.5 text-xs text-muted-foreground">
            {o.cliente_nome} · Ocorrência {codigoOcorrencia(o.id)}
            {o.numero_rat && ` · RAT ${o.numero_rat}`}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {laudo.gera_pdf ? (
            <BaixarPdfButton ocorrenciaId={laudo.ocorrencia_id} numeroLaudo={laudo.numero_laudo} />
          ) : (
            <span className="text-xs text-muted-foreground">Garantia procedente: sem PDF</span>
          )}
        </div>
      </header>

      <section className="flex flex-col gap-5 rounded-xl border bg-card px-5 py-4 sm:flex-row sm:items-start">
        <div className="flex-1">
          <h2 className={rotuloClasse}>Diagnóstico e parecer</h2>
          <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-3 md:grid-cols-3">
            {dados.map(([rotulo, valor]) => (
              <div key={rotulo}>
                <dt className="text-[10px] text-muted-foreground">{rotulo}</dt>
                <dd className="mt-0.5 text-[13px] font-medium">{valor}</dd>
              </div>
            ))}
          </dl>
          <h2 className={cn(rotuloClasse, "mt-5")}>Motobomba</h2>
          <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-3 md:grid-cols-3">
            <div>
              <dt className="text-[10px] text-muted-foreground">Código da motobomba</dt>
              <dd className="mt-0.5 font-mono text-[12.5px]">{o.motor.codigo_produto_famac || "—"}</dd>
            </div>
            <div>
              <dt className="text-[10px] text-muted-foreground">Nº da OP</dt>
              <dd className="mt-0.5 font-mono text-[12.5px]">{o.motor.numero_op || "—"}</dd>
            </div>
          </dl>
        </div>
        <div className="w-full sm:w-44">
          <h2 className={rotuloClasse}>Etiqueta</h2>
          <div className="mt-3">
            {etiqueta ? (
              <Miniatura evidencia={etiqueta} onAbrir={() => onAbrir(etiqueta)} className="aspect-4/3 w-full" />
            ) : (
              <div className="flex aspect-4/3 w-full items-center justify-center rounded-lg border border-dashed px-3 text-center text-[11px] text-muted-foreground">
                Sem etiqueta enviada.
              </div>
            )}
          </div>
        </div>
      </section>

      <section className="rounded-xl border bg-card px-5 py-4">
        <h2 className={rotuloClasse}>{laudo.garantia_procedente ? "Observações" : "Conclusão do laudo"}</h2>
        <p className="mt-2 text-[13px] leading-relaxed whitespace-pre-wrap">
          {laudo.detalhes_desfecho || <span className="text-muted-foreground">Sem texto registrado.</span>}
        </p>
      </section>

      <section className="rounded-xl border bg-card px-5 py-4">
        <h2 className={rotuloClasse}>Fotos da avaria{fotos.length > 0 && ` (${fotos.length})`}</h2>
        {fotos.length === 0 ? (
          <p className="mt-3 text-[13px] text-muted-foreground">Nenhuma foto enviada.</p>
        ) : (
          <>
            <div className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-5">
              {fotos.map((f) => (
                <Miniatura key={f.id} evidencia={f} onAbrir={() => onAbrir(f)} />
              ))}
            </div>
            {laudo.gera_pdf && fotos.length > 3 && (
              <p className="mt-2 text-[11px] text-muted-foreground">O PDF do laudo inclui as 3 primeiras fotos.</p>
            )}
          </>
        )}
      </section>

      <div className="flex flex-wrap items-center justify-between gap-3">
        {voltar}
        <Link
          to={`/ocorrencias/${o.id}`}
          className="flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground hover:underline"
        >
          Ver ocorrência {codigoOcorrencia(o.id)}
          <ExternalLink className="size-3.5" />
        </Link>
      </div>
    </>
  )
}

function FotoIndisponivel({ nome, className }: { nome: string; className?: string }) {
  return (
    <div
      title={`Não foi possível carregar ${nome}`}
      className={cn(
        "flex flex-col items-center justify-center gap-1.5 rounded-lg border border-dashed bg-muted/40 p-2 text-muted-foreground",
        className
      )}
    >
      <ImageOff className="size-5" />
      <span className="w-full truncate text-center font-mono text-[10px]">{nome}</span>
    </div>
  )
}

function Miniatura({
  evidencia,
  onAbrir,
  className = "aspect-square",
}: {
  evidencia: Evidencia
  onAbrir: () => void
  className?: string
}) {
  const nome = nomeArquivo(evidencia.caminho_arquivo)
  return (
    <button
      type="button"
      onClick={onAbrir}
      title={nome}
      className={cn(
        "overflow-hidden rounded-lg border bg-muted/40 transition-opacity outline-none hover:opacity-80 focus-visible:ring-3 focus-visible:ring-ring/50",
        className
      )}
    >
      <ImagemProtegida
        caminho={evidencia.caminho_arquivo}
        alt={nome}
        className="size-full object-cover"
        fallback={<FotoIndisponivel nome={nome} className="size-full rounded-none border-0" />}
      />
    </button>
  )
}

function LaudoSkeleton() {
  return (
    <>
      <Skeleton className="h-7 w-80" />
      <Skeleton className="h-40 rounded-xl" />
      <Skeleton className="h-28 rounded-xl" />
      <Skeleton className="h-36 rounded-xl" />
    </>
  )
}
