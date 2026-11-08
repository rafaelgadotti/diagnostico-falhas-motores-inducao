import { useEffect, useMemo, useRef, useState, type ReactNode } from "react"
import { useNavigate, useParams } from "react-router-dom"
import {
  ArrowLeft,
  Check,
  FileCheck,
  ImageOff,
  LoaderCircle,
  Sparkles,
  Trash2,
  TriangleAlert,
} from "lucide-react"

import { AnaliseIACard } from "@/components/AnaliseIACard"
import { BaixarPdfButton } from "@/components/BaixarPdfButton"
import { ExcluirOcorrenciaDialog } from "@/components/ExcluirOcorrenciaDialog"
import { ImagemProtegida } from "@/components/ImagemProtegida"
import { Mensagem } from "@/components/Mensagem"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import {
  ApiError,
  aguardarInformacao,
  assumirAnalise,
  emitirLaudo,
  excluirOcorrencia,
  getLaudo,
  getOcorrencia,
  getPreDiagnostico,
  getTiposFalha,
  mensagemDaApi,
  retomarAnalise,
  type CategoriaFalha,
  type Desfecho,
  type Evidencia,
  type Laudo,
  type Ocorrencia,
  type OcorrenciaDetalhe,
  type PerfilUsuario,
  type PreDiagnostico,
  type TipoFalha,
} from "@/lib/api"
import {
  codigoComRat,
  codigoOcorrencia,
  desfechoLabels,
  formatarData,
  statusConfig,
  tituloMotor,
} from "@/lib/ocorrencias"
import { podeEscrever } from "@/lib/perfis"
import { TEXTO_BASE_IMPROCEDENTE } from "@/lib/textoBase"
import { cn, iniciais } from "@/lib/utils"

const categoriaLabels: Record<CategoriaFalha, string> = {
  eletrica: "Elétrica",
  mecanica: "Mecânica",
}

const desfechoItems = desfechoLabels

type Parecer = "procedente" | "improcedente"

const rotuloClasse =
  "text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"

function nomeArquivo(caminho: string): string {
  return caminho.split(/[\\/]/).pop() || caminho
}

type DadosTela = {
  ocorrencia: OcorrenciaDetalhe
  tiposFalha: TipoFalha[]
  preDiag: PreDiagnostico | null
  laudo: Laudo | null
}

type Carga =
  | { estado: "carregando" }
  | { estado: "erro" }
  | ({ estado: "pronto" } & DadosTela)

// Ids dos tipos sugeridos pela IA (todos, do mais para o menos confiante).
function idsSugeridos(p: PreDiagnostico | null): string[] {
  if (!p) return []
  const lista = p.sugestoes?.length ? p.sugestoes : p.sugestao ? [p.sugestao] : []
  return lista.map((s) => String(s.tipo_falha_id))
}

type OrigemTipo = "ia" | "analista" | null

// Ocorrência, tipos de falha, pré-diagnóstico e laudo, em paralelo. O pré-diagnóstico é
// complementar: se falhar (que não seja um 404), a tela segue sem ele.
function carregarTela(id: string): Promise<DadosTela> {
  return Promise.all([
    getOcorrencia(id),
    getTiposFalha(),
    getPreDiagnostico(id).catch(() => null),
    getLaudo(id),
  ]).then(([ocorrencia, tiposFalha, preDiag, laudo]) => ({ ocorrencia, tiposFalha, preDiag, laudo }))
}

export function OcorrenciaDetalhePage({ perfil }: { perfil: PerfilUsuario }) {
  const { id = "" } = useParams()
  // A key garante estado limpo (carga e formulário) ao trocar de ocorrência.
  return <Detalhe key={id} id={id} perfil={perfil} />
}

function Detalhe({ id, perfil }: { id: string; perfil: PerfilUsuario }) {
  const navigate = useNavigate()
  const [carga, setCarga] = useState<Carga>({ estado: "carregando" })
  const [tentativa, setTentativa] = useState(0)
  const [fotoAberta, setFotoAberta] = useState<Evidencia | null>(null)

  // Tipos de falha marcados, em ordem: o primeiro é o principal.
  const [tiposIds, setTiposIds] = useState<string[]>([])
  // Sempre a seleção atual: a resposta da IA chega depois e não pode ler um valor antigo.
  const tiposIdsRef = useRef<string[]>([])
  function definirTipos(ids: string[]) {
    tiposIdsRef.current = ids
    setTiposIds(ids)
  }
  const [tipoOrigem, setTipoOrigem] = useState<OrigemTipo>(null)
  const origemRef = useRef<OrigemTipo>(null)
  const [parecer, setParecer] = useState<Parecer | null>(null)
  const [desfecho, setDesfecho] = useState<Desfecho | null>(null)
  const [observacoes, setObservacoes] = useState("")

  const [acaoEmCurso, setAcaoEmCurso] = useState<string | null>(null)
  const [erroAcao, setErroAcao] = useState<string | null>(null)
  const [avisoTopo, setAvisoTopo] = useState<string | null>(null)
  const [confirmando, setConfirmando] = useState(false)
  const [enviando, setEnviando] = useState(false)

  const [excluindoAberto, setExcluindoAberto] = useState(false)
  const [excluindo, setExcluindo] = useState(false)
  const [erroExclusao, setErroExclusao] = useState<string | null>(null)

  const escreve = podeEscrever(perfil)
  const ehAdmin = perfil === "admin"

  // Pré-seleciona o(s) tipo(s) sugerido(s), mas nunca sobrescreve uma escolha do analista.
  // Exceção: se o analista desmarcou tudo, não há escolha a preservar e a sugestão volta a valer.
  function aplicarSugestao(p: PreDiagnostico | null) {
    const ids = idsSugeridos(p)
    if (ids.length === 0) return
    if (origemRef.current === "analista" && tiposIdsRef.current.length > 0) return
    origemRef.current = "ia"
    setTipoOrigem("ia")
    definirTipos(ids)
  }

  // Botão "Usar sugestão da IA": troca a escolha do analista pela sugestão.
  function usarSugestao() {
    const ids = idsSugeridos(carga.estado === "pronto" ? carga.preDiag : null)
    if (ids.length === 0) return
    origemRef.current = "ia"
    setTipoOrigem("ia")
    definirTipos(ids)
  }

  // Preencher o diagnóstico é começar a trabalhar: "Aberta" passa a "Em análise" (uma vez só).
  const assumindoRef = useRef(false)
  function assumirSeAberta() {
    if (!escreve || assumindoRef.current) return
    if (carga.estado !== "pronto" || carga.ocorrencia.status !== "aberta") return
    assumindoRef.current = true
    assumirAnalise(id)
      .then((nova) =>
        setCarga((atual) =>
          atual.estado === "pronto" ? { ...atual, ocorrencia: { ...atual.ocorrencia, ...nova } } : atual
        )
      )
      .catch(() => {
        // Sem sucesso, tenta de novo na próxima interação; os botões continuam disponíveis.
        assumindoRef.current = false
      })
  }

  // Improcedente pré-preenche a conclusão com o texto-base (só se o campo estiver vazio);
  // voltar para procedente limpa o texto-base se ele não foi editado.
  function escolherParecer(opcao: Parecer) {
    assumirSeAberta()
    setParecer(opcao)
    if (opcao === "improcedente" && observacoes.trim() === "") {
      setObservacoes(TEXTO_BASE_IMPROCEDENTE)
    } else if (opcao === "procedente" && observacoes === TEXTO_BASE_IMPROCEDENTE) {
      setObservacoes("")
    }
  }

  // Marca/desmarca um tipo. Ao marcar, ele entra no fim (o primeiro marcado é o principal).
  function alternarTipo(tipoId: string) {
    assumirSeAberta()
    origemRef.current = "analista"
    setTipoOrigem("analista")
    const atual = tiposIdsRef.current
    definirTipos(atual.includes(tipoId) ? atual.filter((t) => t !== tipoId) : [...atual, tipoId])
  }

  useEffect(() => {
    let cancelado = false
    carregarTela(id)
      .then((dados) => {
        if (cancelado) return
        setCarga({ estado: "pronto", ...dados })
        aplicarSugestao(dados.preDiag)
      })
      .catch(() => {
        if (!cancelado) setCarga({ estado: "erro" })
      })
    return () => {
      cancelado = true
    }
    // Carrega só quando muda a ocorrência ou numa nova tentativa. aplicarSugestao lê o estado
    // atual por refs, então não precisa (nem deve) disparar a carga de novo a cada render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, tentativa])

  function tentarNovamente() {
    setCarga({ estado: "carregando" })
    setTentativa((t) => t + 1)
  }

  // Recarrega sem piscar o esqueleto (depois de uma ação ou de um 409).
  async function recarregar() {
    try {
      const dados = await carregarTela(id)
      setCarga({ estado: "pronto", ...dados })
      aplicarSugestao(dados.preDiag)
    } catch {
      // mantém o que já está na tela
    }
  }

  const tiposFalha = useMemo(
    () => (carga.estado === "pronto" ? carga.tiposFalha : []),
    [carga]
  )

  const tiposPorCategoria = useMemo(() => {
    const grupos: Record<CategoriaFalha, TipoFalha[]> = { eletrica: [], mecanica: [] }
    for (const t of tiposFalha) grupos[t.categoria].push(t)
    return grupos
  }, [tiposFalha])

  const nomeDoTipo = useMemo(
    () => Object.fromEntries(tiposFalha.map((t) => [String(t.id), t.nome])),
    [tiposFalha]
  )

  async function mudarStatus(nome: string, chamar: (id: string) => Promise<Ocorrencia>) {
    if (acaoEmCurso) return
    setAcaoEmCurso(nome)
    setErroAcao(null)
    setAvisoTopo(null)
    try {
      const nova = await chamar(id)
      setCarga((atual) =>
        atual.estado === "pronto"
          ? { ...atual, ocorrencia: { ...atual.ocorrencia, ...nova } }
          : atual
      )
    } catch (e) {
      setErroAcao(mensagemDaApi(e, "Não foi possível atualizar o status."))
      if (e instanceof ApiError && e.status === 409) await recarregar()
    } finally {
      setAcaoEmCurso(null)
    }
  }

  async function confirmarEmissao() {
    if (enviando || tiposIds.length === 0 || parecer === null || desfecho === null) return
    setEnviando(true)
    setErroAcao(null)
    try {
      await emitirLaudo(id, {
        tipo_falha_id: Number(tiposIds[0]),
        tipos_adicionais_ids: tiposIds.slice(1).map(Number),
        garantia_procedente: parecer === "procedente",
        desfecho,
        detalhes_desfecho: observacoes.trim() || null,
      })
      setConfirmando(false)
      await recarregar()
    } catch (e) {
      setConfirmando(false)
      if (e instanceof ApiError && e.status === 409) {
        setAvisoTopo(
          "Já existe laudo ou decisão registrada para esta ocorrência. A tela foi recarregada."
        )
        await recarregar()
      } else {
        setErroAcao(mensagemDaApi(e, "Não foi possível registrar a decisão."))
      }
    } finally {
      setEnviando(false)
    }
  }

  async function confirmarExclusao() {
    if (excluindo) return
    setExcluindo(true)
    setErroExclusao(null)
    try {
      await excluirOcorrencia(id)
      navigate("/", { state: { aviso: `Ocorrência ${codigoOcorrencia(Number(id))} excluída.` } })
    } catch (e) {
      setErroExclusao(mensagemDaApi(e, "Não foi possível excluir a ocorrência."))
      setExcluindo(false)
    }
  }

  const pronto = carga.estado === "pronto" ? carga : null
  const status = pronto?.ocorrencia.status
  const laudo = pronto?.laudo ?? null
  const concluida = status === "concluida"
  const sugeridos = idsSugeridos(pronto?.preDiag ?? null)
  const igualASugestao =
    sugeridos.length === tiposIds.length && sugeridos.every((t) => tiposIds.includes(t))

  const desfechoOk = desfecho !== null
  const podeEmitir = tiposIds.length > 0 && parecer !== null && desfechoOk
  const rotuloFinal = parecer === "procedente" ? "Registrar decisão" : "Emitir laudo"
  const faltas = [
    tiposIds.length === 0 && "o tipo de falha",
    parecer === null && "o parecer",
    !desfechoOk && "o desfecho",
  ].filter(Boolean)

  return (
    <div className="mx-auto flex w-full max-w-400 flex-col gap-3.5 p-8">
      <div>
        <Button
          variant="ghost"
          size="sm"
          className="-ml-2 gap-1.5 text-xs text-muted-foreground"
          onClick={() => navigate("/")}
        >
          <ArrowLeft className="size-3.5" />
          Voltar
        </Button>
      </div>

      {carga.estado === "carregando" && <DetalheSkeleton />}

      {carga.estado === "erro" && (
        <div
          role="alert"
          className="flex flex-wrap items-center gap-3 rounded-xl border border-destructive bg-destructive/10 px-4 py-3 text-sm text-destructive"
        >
          <TriangleAlert className="size-4 shrink-0" />
          <span className="flex-1">
            Não foi possível carregar a ocorrência. Verifique se ela existe e se o
            servidor está em execução.
          </span>
          <Button variant="outline" size="sm" onClick={tentarNovamente}>
            Tentar novamente
          </Button>
        </div>
      )}

      {pronto && (
        <>
          <Cabecalho ocorrencia={pronto.ocorrencia} />

          {avisoTopo && <Mensagem tipo="info">{avisoTopo}</Mensagem>}

          <MotorEtiqueta ocorrencia={pronto.ocorrencia} onAbrir={setFotoAberta} />

          <section className="grid grid-cols-1 gap-3.5 lg:grid-cols-2">
            <div className="rounded-xl border bg-card px-5 py-4">
              <h2 className={rotuloClasse}>Relato do técnico</h2>
              <p className="mt-3 text-[13px] leading-relaxed whitespace-pre-wrap">
                {pronto.ocorrencia.relato_tecnico}
              </p>
            </div>
            <Evidencias
              evidencias={pronto.ocorrencia.evidencias}
              onAbrir={setFotoAberta}
            />
          </section>

          {((escreve && laudo === null && !concluida) || pronto.preDiag) && (
            <AnaliseIACard
              ocorrenciaId={pronto.ocorrencia.id}
              resultado={pronto.preDiag}
              podeAnalisar={escreve && laudo === null && !concluida}
              onResultado={(r) => {
                // O servidor já passou "Aberta" para "Em análise" ao rodar a IA.
                setCarga((atual) =>
                  atual.estado === "pronto"
                    ? {
                        ...atual,
                        preDiag: r,
                        ocorrencia:
                          atual.ocorrencia.status === "aberta"
                            ? { ...atual.ocorrencia, status: "em_analise" }
                            : atual.ocorrencia,
                      }
                    : atual
                )
                aplicarSugestao(r)
              }}
            />
          )}

          {laudo ? (
            <LaudoCard laudo={laudo} />
          ) : escreve && !concluida ? (
            <section className="rounded-xl border bg-card px-5 py-4">
              <h2 className={rotuloClasse}>Diagnóstico e parecer</h2>

              <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
                <Campo rotulo="Tipo de falha">
                  <div role="group" aria-label="Tipo de falha" className="flex flex-col gap-2">
                    {tiposFalha.length === 0 && (
                      <span className="text-xs text-muted-foreground">Nenhum tipo de falha cadastrado.</span>
                    )}
                    {(Object.keys(categoriaLabels) as CategoriaFalha[])
                      .filter((c) => tiposPorCategoria[c].length > 0)
                      .map((c) => (
                        <div key={c} className="flex flex-wrap items-center gap-1.5">
                          <span className="w-16 shrink-0 text-[10.5px] text-muted-foreground">
                            {categoriaLabels[c]}
                          </span>
                          {tiposPorCategoria[c].map((t) => {
                            const marcado = tiposIds.includes(String(t.id))
                            return (
                              <Button
                                key={t.id}
                                type="button"
                                variant={marcado ? "default" : "outline"}
                                aria-pressed={marcado}
                                className="h-7.5 gap-1 px-2.5 text-[12.5px]"
                                onClick={() => alternarTipo(String(t.id))}
                              >
                                {marcado && <Check className="size-3.5" />}
                                {t.nome}
                              </Button>
                            )
                          })}
                        </div>
                      ))}
                  </div>
                  <span className="text-[10.5px] text-muted-foreground">
                    {tiposIds.length > 1
                      ? `Principal: ${nomeDoTipo[tiposIds[0]] ?? "—"} (o primeiro marcado).`
                      : "Marque um ou mais; o primeiro marcado é o principal."}
                  </span>
                  {tiposIds.length > 0 && sugeridos.length > 0 && tipoOrigem !== null && (
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="w-fit rounded-md border bg-muted/40 px-2 py-0.5 text-[10.5px] text-muted-foreground">
                        {tipoOrigem === "ia"
                          ? "Sugerido pela IA"
                          : igualASugestao
                            ? "Igual à sugestão da IA"
                            : "Diferente da sugestão da IA"}
                      </span>
                      {tipoOrigem === "analista" && !igualASugestao && (
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          className="h-6 gap-1 px-2 text-[10.5px]"
                          onClick={usarSugestao}
                        >
                          <Sparkles className="size-3" />
                          Usar sugestão da IA ({sugeridos.map((t) => nomeDoTipo[t] ?? t).join(" + ")})
                        </Button>
                      )}
                    </div>
                  )}
                </Campo>

                <Campo rotulo="Parecer da garantia">
                  <div role="group" aria-label="Parecer da garantia" className="flex gap-2">
                    {(["procedente", "improcedente"] as const).map((opcao) => (
                      <Button
                        key={opcao}
                        variant={parecer === opcao ? "default" : "outline"}
                        aria-pressed={parecer === opcao}
                        className="h-8.5 flex-1 text-[13px]"
                        onClick={() => escolherParecer(opcao)}
                      >
                        {opcao === "procedente" ? "Procedente" : "Improcedente"}
                      </Button>
                    ))}
                  </div>
                </Campo>

                <Campo rotulo="Desfecho" htmlFor="desfecho">
                  <Select
                    value={desfecho}
                    items={desfechoItems}
                    onValueChange={(valor) => {
                      assumirSeAberta()
                      setDesfecho((valor as Desfecho | null) ?? null)
                    }}
                  >
                    <SelectTrigger id="desfecho" className="h-8.5 w-full bg-card text-[13px]">
                      <SelectValue placeholder="Selecione o desfecho" />
                    </SelectTrigger>
                    <SelectContent alignItemWithTrigger={false} align="start">
                      {Object.entries(desfechoItems).map(([valor, label]) => (
                        <SelectItem key={valor} value={valor}>
                          {label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </Campo>

                <Campo
                  rotulo={parecer === "improcedente" ? "Conclusão do laudo" : "Observações"}
                  htmlFor="observacoes"
                  className="md:col-span-2"
                >
                  <Textarea
                    id="observacoes"
                    value={observacoes}
                    onChange={(e) => {
                      assumirSeAberta()
                      setObservacoes(e.target.value)
                    }}
                    placeholder="Detalhes adicionais sobre o diagnóstico..."
                    maxLength={2000}
                    className="min-h-24 text-[13px] md:text-[13px]"
                  />
                  {parecer === "improcedente" && observacoes === TEXTO_BASE_IMPROCEDENTE && (
                    <span className="text-[10.5px] text-muted-foreground">
                      Texto-base provisório. Revise e ajuste antes de emitir; ele vai para o PDF.
                    </span>
                  )}
                </Campo>
              </div>

              {erroAcao && (
                <Mensagem tipo="erro" className="mt-4">
                  {erroAcao}
                </Mensagem>
              )}

              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t pt-4">
                <div className="flex flex-wrap gap-2">
                  {status === "aberta" && (
                    <Button
                      variant="outline"
                      size="sm"
                      className="gap-1.5 text-xs"
                      disabled={acaoEmCurso !== null}
                      onClick={() => mudarStatus("assumir", assumirAnalise)}
                    >
                      {acaoEmCurso === "assumir" && <LoaderCircle className="size-3.5 animate-spin" />}
                      Assumir análise
                    </Button>
                  )}
                  {(status === "aberta" || status === "em_analise") && (
                    <Button
                      variant="outline"
                      size="sm"
                      className="gap-1.5 text-xs"
                      disabled={acaoEmCurso !== null}
                      onClick={() => mudarStatus("aguardar", aguardarInformacao)}
                    >
                      {acaoEmCurso === "aguardar" && <LoaderCircle className="size-3.5 animate-spin" />}
                      Aguardar informação
                    </Button>
                  )}
                  {status === "aguardando_info" && (
                    <Button
                      variant="outline"
                      size="sm"
                      className="gap-1.5 text-xs"
                      disabled={acaoEmCurso !== null}
                      onClick={() => mudarStatus("retomar", retomarAnalise)}
                    >
                      {acaoEmCurso === "retomar" && <LoaderCircle className="size-3.5 animate-spin" />}
                      Retomar análise
                    </Button>
                  )}
                </div>

                <div className="flex flex-wrap items-center justify-end gap-3">
                  {!podeEmitir ? (
                    <span className="text-xs text-muted-foreground">
                      Falta: {faltas.join(", ")}.
                    </span>
                  ) : (
                    parecer === "procedente" && (
                      <span className="text-xs text-muted-foreground">
                        Garantia procedente não gera laudo em PDF.
                      </span>
                    )
                  )}
                  <Button
                    className="h-8.5 gap-2 px-3.5 text-xs font-semibold"
                    disabled={!podeEmitir || enviando}
                    onClick={() => setConfirmando(true)}
                  >
                    <FileCheck className="size-4" />
                    {rotuloFinal}
                  </Button>
                </div>
              </div>
            </section>
          ) : (
            <section className="rounded-xl border bg-card px-5 py-4">
              <h2 className={rotuloClasse}>Diagnóstico e parecer</h2>
              <p className="mt-3 text-[13px] text-muted-foreground">
                {concluida
                  ? "Ocorrência concluída."
                  : "Ainda sem decisão registrada."}
              </p>
            </section>
          )}

          {ehAdmin && (
            <div className="flex flex-wrap items-center justify-end gap-3 pt-1">
              {laudo || concluida ? (
                <span className="text-xs text-muted-foreground">
                  Ocorrência com laudo não pode ser excluída.
                </span>
              ) : (
                <Button
                  variant="destructive"
                  size="sm"
                  className="gap-1.5 text-xs"
                  onClick={() => {
                    setErroExclusao(null)
                    setExcluindoAberto(true)
                  }}
                >
                  <Trash2 className="size-3.5" />
                  Excluir ocorrência
                </Button>
              )}
            </div>
          )}
        </>
      )}

      <Dialog open={confirmando} onOpenChange={(a) => !a && !enviando && setConfirmando(false)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{rotuloFinal}?</DialogTitle>
            <DialogDescription>Depois de emitido, não pode ser alterado.</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" disabled={enviando} onClick={() => setConfirmando(false)}>
              Cancelar
            </Button>
            <Button disabled={enviando} onClick={confirmarEmissao} className="gap-1.5">
              {enviando && <LoaderCircle className="size-4 animate-spin" />}
              Confirmar
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <ExcluirOcorrenciaDialog
        key={excluindoAberto ? "aberto" : "fechado"}
        codigo={codigoOcorrencia(Number(id))}
        aberto={excluindoAberto}
        excluindo={excluindo}
        erro={erroExclusao}
        onFechar={() => setExcluindoAberto(false)}
        onConfirmar={confirmarExclusao}
      />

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
                fallback={
                  <FotoIndisponivel nome={nomeArquivo(fotoAberta.caminho_arquivo)} className="h-48" />
                }
              />
            </>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}

// Laudo ou decisão já registrados: o formulário vira leitura.
function LaudoCard({ laudo }: { laudo: Laudo }) {
  const conclusao = laudo.garantia_procedente ? "Observações" : "Conclusão do laudo"
  const dados: [string, string][] = [
    ["Data", formatarData(laudo.data_emissao)],
    ["Analista", laudo.analista.nome],
    [
      laudo.tipos_falha.length > 1 ? "Tipos de falha" : "Tipo de falha",
      laudo.tipos_falha.map((t) => t.nome).join(" + "),
    ],
    ["Garantia", laudo.garantia_procedente ? "Procedente" : "Improcedente"],
    ["Desfecho", desfechoItems[laudo.desfecho]],
  ]
  return (
    <section className="rounded-xl border bg-card px-5 py-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 className={rotuloClasse}>
          {laudo.garantia_procedente ? "Decisão registrada" : `Laudo ${laudo.numero_laudo}`}
        </h2>
        {laudo.gera_pdf && (
          <BaixarPdfButton ocorrenciaId={laudo.ocorrencia_id} numeroLaudo={laudo.numero_laudo} />
        )}
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-3 md:grid-cols-5">
        {dados.map(([rotulo, valor]) => (
          <div key={rotulo}>
            <dt className="text-[10px] text-muted-foreground">{rotulo}</dt>
            <dd className="mt-0.5 text-[13px]">{valor}</dd>
          </div>
        ))}
      </dl>
      {laudo.detalhes_desfecho && (
        <div className="mt-4">
          <div className="text-[10px] text-muted-foreground">{conclusao}</div>
          <p className="mt-0.5 text-[13px] leading-relaxed whitespace-pre-wrap">
            {laudo.detalhes_desfecho}
          </p>
        </div>
      )}
    </section>
  )
}

function Cabecalho({ ocorrencia: o }: { ocorrencia: OcorrenciaDetalhe }) {
  const status = statusConfig[o.status]

  return (
    <header className="mb-2">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-xl leading-tight font-bold tracking-tight">
          {o.cliente_nome}
          <span className="text-muted-foreground"> · {tituloMotor(o.motor)}</span>
        </h1>
        <Badge
          variant="outline"
          className={cn("h-4.5 gap-1.5 px-2 text-[10.5px]", status.badge)}
        >
          <span className={cn("size-1.5 rounded-full", status.dot)} />
          {status.label}
        </Badge>
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
        <span className="font-mono text-[11px]">{codigoComRat(o)}</span>
        <span aria-hidden>·</span>
        <span className="flex items-center gap-1.5">
          <Avatar className="size-4.5">
            <AvatarFallback className="bg-primary text-[8px] font-semibold text-primary-foreground">
              {iniciais(o.tecnico.nome)}
            </AvatarFallback>
          </Avatar>
          {o.tecnico.nome}
        </span>
        <span aria-hidden>·</span>
        <span>Aberta em {formatarData(o.data_abertura)}</span>
        <span aria-hidden>·</span>
        <span>
          {o.data_conclusao
            ? `Concluída em ${formatarData(o.data_conclusao)}`
            : "Ainda não concluída"}
        </span>
      </div>
    </header>
  )
}

function MotorEtiqueta({
  ocorrencia: o,
  onAbrir,
}: {
  ocorrencia: OcorrenciaDetalhe
  onAbrir: (e: Evidencia) => void
}) {
  // Se houver mais de uma etiqueta enviada, vale a mais recente.
  const etiqueta = o.evidencias
    .filter((e) => e.tipo === "etiqueta_motor")
    .sort((a, b) => b.enviado_em.localeCompare(a.enviado_em))[0]

  const m = o.motor
  // Código da bomba e OP sempre aparecem; os demais só quando têm valor.
  const opcionais: [string, string | null][] = [
    ["Nº de série", m.numero_serie],
    ["Modelo", m.modelo],
    ["Fabricante", m.fabricante],
    [
      "Potência",
      m.potencia_cv === null ? null : `${m.potencia_cv.toLocaleString("pt-BR")} cv`,
    ],
    ["Cód. interno FAMAC", m.codigo_interno_famac],
    ["Cód. SAP WEG", m.codigo_sap_weg],
  ]
  const dados: [string, string][] = [
    ["Código da motobomba", m.codigo_produto_famac || "—"],
    ["Nº da OP", m.numero_op || "—"],
    ...opcionais.filter((par): par is [string, string] => !!par[1]),
  ]

  return (
    <section className="flex flex-col gap-5 rounded-xl border bg-card px-5 py-4 sm:flex-row sm:items-start">
      <div className="flex-1">
        <h2 className={rotuloClasse}>Motobomba</h2>
        <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-3 md:grid-cols-3">
          {dados.map(([rotulo, valor]) => (
            <div key={rotulo}>
              <dt className="text-[10px] text-muted-foreground">{rotulo}</dt>
              <dd className="mt-0.5 font-mono text-[12.5px]">{valor}</dd>
            </div>
          ))}
        </dl>
      </div>
      <div className="w-full sm:w-44">
        <h2 className={rotuloClasse}>Etiqueta da motobomba</h2>
        <div className="mt-3">
          {etiqueta ? (
            <Miniatura
              evidencia={etiqueta}
              onAbrir={() => onAbrir(etiqueta)}
              className="aspect-4/3 w-full"
            />
          ) : (
            <div className="flex aspect-4/3 w-full items-center justify-center rounded-lg border border-dashed px-3 text-center text-[11px] text-muted-foreground">
              Nenhuma etiqueta da motobomba enviada.
            </div>
          )}
        </div>
      </div>
    </section>
  )
}

function Evidencias({
  evidencias,
  onAbrir,
}: {
  evidencias: Evidencia[]
  onAbrir: (e: Evidencia) => void
}) {
  const fotos = evidencias.filter((e) => e.tipo === "foto")

  return (
    <div className="rounded-xl border bg-card px-5 py-4">
      <h2 className={rotuloClasse}>
        Evidências{fotos.length > 0 && ` (${fotos.length})`}
      </h2>
      {fotos.length === 0 ? (
        <p className="mt-3 text-[13px] text-muted-foreground">Nenhuma foto enviada.</p>
      ) : (
        <div className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-4">
          {fotos.map((f) => (
            <Miniatura key={f.id} evidencia={f} onAbrir={() => onAbrir(f)} />
          ))}
        </div>
      )}
    </div>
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

function Campo({
  rotulo,
  htmlFor,
  className,
  children,
}: {
  rotulo: string
  htmlFor?: string
  className?: string
  children: ReactNode
}) {
  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      {htmlFor ? (
        <label htmlFor={htmlFor} className={rotuloClasse}>
          {rotulo}
        </label>
      ) : (
        <span className={rotuloClasse}>{rotulo}</span>
      )}
      {children}
    </div>
  )
}

function DetalheSkeleton() {
  return (
    <>
      <div className="mb-2">
        <Skeleton className="h-6 w-72" />
        <Skeleton className="mt-2.5 h-3 w-96" />
      </div>
      <Skeleton className="h-36 rounded-xl" />
      <div className="grid grid-cols-1 gap-3.5 lg:grid-cols-2">
        <Skeleton className="h-40 rounded-xl" />
        <Skeleton className="h-40 rounded-xl" />
      </div>
      <Skeleton className="h-64 rounded-xl" />
    </>
  )
}
