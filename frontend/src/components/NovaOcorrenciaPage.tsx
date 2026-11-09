import { useEffect, useRef, useState, type ReactNode } from "react"
import { useNavigate } from "react-router-dom"
import {
  ArrowLeft,
  CircleCheck,
  CircleX,
  ImagePlus,
  Info,
  LoaderCircle,
  Search,
  TriangleAlert,
  X,
} from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import {
  ApiError,
  buscarHistoricoMotobomba,
  buscarMotor,
  criarMotor,
  criarOcorrencia,
  enviarEvidencia,
  type Motor,
  type MotobombaHistorico,
  type VerificacaoMotobomba,
  verificarMotobomba,
  type TipoEvidencia,
} from "@/lib/api"
import {
  erroCaractereCodigoBomba,
  erroCaractereNumeroOp,
  erroExcessoNumeroOp,
  erroCaractereNumeroRat,
  normalizarCodigoBomba,
  normalizarNumeroOp,
  normalizarNumeroRat,
  validarImagem,
} from "@/lib/motor"
import {
  codigoComRat,
  codigoOcorrencia,
  formatarData,
  statusConfig,
} from "@/lib/ocorrencias"
import { MIN_CARACTERES_RELATO, TAMANHO_MAXIMO_MB } from "@/lib/constantes"
import { cn } from "@/lib/utils"

const rotuloClasse =
  "text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"
// Título de seção: maior e sem caixa alta, para não se confundir com os rótulos dos campos.
const tituloSecao = "text-sm font-semibold text-foreground"

// Mesmo padrão claro/escuro dos badges de status.
const avisoClasses = {
  erro: "border-red-400 bg-red-50 text-red-800 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300",
  sucesso:
    "border-emerald-500 bg-emerald-50 text-emerald-800 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-300",
  aviso:
    "border-amber-500 bg-amber-50 text-amber-800 dark:border-orange-500/30 dark:bg-orange-500/10 dark:text-orange-300",
  info: "border-blue-500 bg-blue-50 text-blue-800 dark:border-blue-500/30 dark:bg-blue-500/10 dark:text-blue-300",
}

const textoErroClasse = "text-xs text-red-700 dark:text-red-400"

type StatusArquivo = "pendente" | "enviando" | "enviada" | "falhou"

interface Arquivo {
  id: number
  file: File
  url: string
  status: StatusArquivo
  erro?: string
}

type Verificacao =
  | { estado: "nenhuma" }
  | { estado: "verificando" }
  | { estado: "erro"; mensagem: string }
  // Motobomba = código; a OP é a unidade. historico null = a consulta falhou (a tela segue sem ele).
  // par: código + OP já existem | codigo: código existe, OP nova | novo: código novo.
  | { estado: "par"; info: VerificacaoMotobomba; motor: Motor; historico: MotobombaHistorico | null }
  | { estado: "codigo"; info: VerificacaoMotobomba; historico: MotobombaHistorico | null }
  | { estado: "novo" }

function mensagemDeErro(erro: unknown): string {
  if (erro instanceof ApiError) {
    const d = erro.detail
    if (typeof d === "string") return d
    if (Array.isArray(d) && d.length > 0 && typeof d[0]?.msg === "string") {
      return String(d[0].msg).replace(/^Value error, /, "")
    }
    if (d && typeof d === "object" && "mensagem" in d) {
      return String((d as { mensagem: unknown }).mensagem)
    }
    if (erro.status === 403) return "Seu perfil não tem permissão para esta ação."
    return `O servidor respondeu com erro ${erro.status}.`
  }
  return "Não foi possível conectar ao servidor. Verifique sua conexão."
}

function Aviso({
  tipo,
  children,
  className,
}: {
  tipo: keyof typeof avisoClasses
  children: ReactNode
  className?: string
}) {
  const Icone =
    tipo === "sucesso" ? CircleCheck : tipo === "info" ? Info : TriangleAlert
  return (
    <div
      role={tipo === "erro" ? "alert" : "status"}
      className={cn(
        "flex items-start gap-2.5 rounded-lg border px-3.5 py-2.5 text-xs",
        avisoClasses[tipo],
        className
      )}
    >
      <Icone className="mt-0.5 size-3.5 shrink-0" />
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  )
}

function Campo({
  rotulo,
  htmlFor,
  dica,
  erro,
  children,
}: {
  rotulo: string
  htmlFor: string
  dica?: string
  erro?: string | null
  children: ReactNode
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={htmlFor} className={rotuloClasse}>
        {rotulo}
      </label>
      {children}
      {erro ? (
        <p id={`${htmlFor}-erro`} className={textoErroClasse}>
          {erro}
        </p>
      ) : (
        dica && <p className="text-[11px] text-muted-foreground">{dica}</p>
      )}
    </div>
  )
}

function Miniatura({
  item,
  onRemover,
  className,
}: {
  item: Arquivo
  onRemover?: () => void
  className?: string
}) {
  return (
    <div
      className={cn(
        "relative aspect-square overflow-hidden rounded-lg border bg-muted/40",
        className
      )}
    >
      <img src={item.url} alt={item.file.name} className="size-full object-cover" />
      {item.status === "enviando" && (
        <div className="absolute inset-0 flex items-center justify-center bg-background/60">
          <LoaderCircle className="size-5 animate-spin text-foreground" />
        </div>
      )}
      {item.status === "enviada" && (
        <CircleCheck
          aria-label="Enviada"
          className="absolute right-1 bottom-1 size-4 rounded-full bg-background text-emerald-700 dark:text-emerald-400"
        />
      )}
      {item.status === "falhou" && (
        <CircleX
          aria-label="Falhou"
          className="absolute right-1 bottom-1 size-4 rounded-full bg-background text-red-600 dark:text-red-400"
        />
      )}
      {onRemover && (
        <button
          type="button"
          onClick={onRemover}
          aria-label={`Remover ${item.file.name}`}
          title="Remover"
          className="absolute top-1 right-1 flex size-5 items-center justify-center rounded-full bg-background/90 text-foreground shadow-sm outline-none hover:bg-background focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          <X className="size-3" />
        </button>
      )}
    </div>
  )
}

// "1 ocorrência anterior" / "2 ocorrências anteriores"
function contar(n: number, singular: string, plural: string): string {
  return `${n} ${n === 1 ? singular : plural}`
}

function HistoricoMotor({ historico, op }: { historico: MotobombaHistorico; op: string }) {
  // Outra OP é outra unidade: o alerta de "em andamento" vale só para a mesma OP.
  const emAndamento = historico.ocorrencias.filter((o) => o.status !== "concluida" && o.numero_op === op)
  return (
    <div className="flex flex-col gap-2.5">
      <div className="rounded-lg border bg-muted/40 px-3.5 py-2.5">
        <div className={rotuloClasse}>
          Ocorrências anteriores desta motobomba ({historico.total_ocorrencias}, todas as OPs)
        </div>
        {historico.ocorrencias.length === 0 ? (
          <div className="mt-1.5 text-xs text-muted-foreground">Nenhuma ocorrência anterior.</div>
        ) : (
          <ul className="mt-1.5 flex flex-col gap-1">
            {historico.ocorrencias.slice(0, 5).map((o) => (
              <li key={o.id} className="flex flex-wrap items-baseline gap-x-2 text-xs">
                <span className="font-mono text-[11px]">{codigoComRat(o)}</span>
                <span className="font-mono text-[11px] text-muted-foreground">OP {o.numero_op ?? "—"}</span>
                <span className="font-medium">{o.cliente_nome}</span>
                <span className="text-muted-foreground">
                  {formatarData(o.data_abertura)} · {statusConfig[o.status].label}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
      {emAndamento.length > 0 && (
        <Aviso tipo="aviso">
          Já existe ocorrência em andamento para esta motobomba com esta OP (
          {emAndamento
            .slice(0, 3)
            .map((o) => codigoOcorrencia(o.id))
            .join(", ")}
          ). Confira se não é a mesma antes de criar.
        </Aviso>
      )}
    </div>
  )
}

export function NovaOcorrenciaPage() {
  const navigate = useNavigate()

  const [codigo, setCodigo] = useState("")
  const [op, setOp] = useState("")
  const [tocouCodigo, setTocouCodigo] = useState(false)
  const [tocouOp, setTocouOp] = useState(false)
  // Clicou em "Verificar motobomba" com código/OP incompletos: aí os erros aparecem mesmo vazios.
  const [pediuVerificar, setPediuVerificar] = useState(false)
  const [verificacao, setVerificacao] = useState<Verificacao>({ estado: "nenhuma" })

  const [etiqueta, setEtiqueta] = useState<Arquivo | null>(null)
  const [fotos, setFotos] = useState<Arquivo[]>([])
  const [errosArquivo, setErrosArquivo] = useState<string[]>([])

  const [cliente, setCliente] = useState("")
  const [tocouRelato, setTocouRelato] = useState(false)
  const [rat, setRat] = useState("")
  const [tocouRat, setTocouRat] = useState(false)
  const [relato, setRelato] = useState("")

  const [enviando, setEnviando] = useState(false)
  const [etapa, setEtapa] = useState("")
  const [erroEnvio, setErroEnvio] = useState<string | null>(null)
  const [motorCriado, setMotorCriado] = useState<Motor | null>(null)
  const [ocorrenciaId, setOcorrenciaId] = useState<number | null>(null)

  const proximoId = useRef(1)
  const urlsAtivas = useRef(new Set<string>())

  // Libera as URLs de miniatura ao sair da tela.
  useEffect(() => {
    const urls = urlsAtivas.current
    return () => {
      urls.forEach((u) => URL.revokeObjectURL(u))
      urls.clear()
    }
  }, [])

  function novoArquivo(file: File): Arquivo {
    const url = URL.createObjectURL(file)
    urlsAtivas.current.add(url)
    return { id: proximoId.current++, file, url, status: "pendente" }
  }

  function liberar(item: Arquivo | null) {
    if (!item) return
    URL.revokeObjectURL(item.url)
    urlsAtivas.current.delete(item.url)
  }

  const codigoNorm = normalizarCodigoBomba(codigo)
  const opNorm = normalizarNumeroOp(op)
  // Caractere inválido aparece na hora e tem prioridade. O erro de tamanho/formato aparece ao
  // sair do campo, mas só se ele tiver algo digitado: campo vazio não fica vermelho por ter
  // recebido um clique (o que falta é listado ao lado do botão de enviar). A exceção é clicar em
  // "Verificar motobomba" sem preencher.
  const mostrarFormato = (tocou: boolean, valor: string) => pediuVerificar || (tocou && valor.trim() !== "")
  const codigoErroVisivel =
    erroCaractereCodigoBomba(codigo) ??
    (mostrarFormato(tocouCodigo, codigo) && !codigoNorm.ok ? codigoNorm.erro : null)
  const opErroVisivel =
    erroCaractereNumeroOp(op) ??
    erroExcessoNumeroOp(op) ??
    (mostrarFormato(tocouOp, op) && !opNorm.ok ? opNorm.erro : null)

  const ratNorm = normalizarNumeroRat(rat)
  const ratErroVisivel =
    erroCaractereNumeroRat(rat) ?? (tocouRat && !ratNorm.ok ? ratNorm.erro : null)

  const travado = enviando || ocorrenciaId !== null
  const clienteValido = cliente.trim() !== ""
  const relatoValido = relato.trim().length >= MIN_CARACTERES_RELATO
  // Só avisa quando há texto curto demais; vazio entra na lista do que falta.
  const relatoErro =
    tocouRelato && relato.trim() !== "" && !relatoValido
      ? `Descreva o problema com pelo menos ${MIN_CARACTERES_RELATO} caracteres.`
      : null
  const motorPronto =
    verificacao.estado === "par" || verificacao.estado === "codigo" || verificacao.estado === "novo"

  // Com a ocorrência já criada, o que falta é só reenviar arquivos.
  const pendencias: string[] = []
  if (ocorrenciaId !== null) {
    // nada a validar
  } else if (!etiqueta) pendencias.push("anexar a foto da etiqueta")
  if (ocorrenciaId === null && !motorPronto) pendencias.push("verificar a motobomba")
  if (ocorrenciaId === null && !clienteValido) pendencias.push("o cliente")
  if (ocorrenciaId === null && !relatoValido) pendencias.push("o relato")
  if (ocorrenciaId === null && fotos.length === 0) pendencias.push("anexar ao menos uma foto da avaria")

  function mudarCodigo(valor: string) {
    setCodigo(valor)
    setVerificacao({ estado: "nenhuma" })
  }

  function mudarOp(valor: string) {
    setOp(valor)
    setVerificacao({ estado: "nenhuma" })
  }

  // Ao sair do campo com valor válido, o texto é reescrito já normalizado.
  function sairDoCodigo() {
    setTocouCodigo(true)
    if (codigoNorm.ok && codigoNorm.valor !== codigo) setCodigo(codigoNorm.valor)
  }

  function sairDaRat() {
    setTocouRat(true)
    if (ratNorm.ok && (ratNorm.valor ?? "") !== rat) setRat(ratNorm.valor ?? "")
  }

  function sairDaOp() {
    setTocouOp(true)
    if (opNorm.ok && opNorm.valor !== op) setOp(opNorm.valor)
  }

  async function verificarMotor() {
    if (!codigoNorm.ok || !opNorm.ok) {
      setPediuVerificar(true)
      return
    }
    setVerificacao({ estado: "verificando" })
    try {
      const info = await verificarMotobomba(codigoNorm.valor, opNorm.valor)
      if (!info.codigo_existe) {
        setVerificacao({ estado: "novo" })
        return
      }
      // O histórico (todas as OPs do código) é complementar: se falhar, segue só com o aviso.
      const historico = await buscarHistoricoMotobomba(info.codigo_produto_famac).catch(() => null)
      if (info.par_existe && info.motor) {
        setVerificacao({ estado: "par", info, motor: info.motor, historico })
      } else {
        setVerificacao({ estado: "codigo", info, historico })
      }
    } catch (e) {
      setVerificacao({ estado: "erro", mensagem: mensagemDeErro(e) })
    }
  }

  function escolherEtiqueta(lista: FileList | null) {
    const arquivo = lista?.[0]
    if (!arquivo) return
    const erro = validarImagem(arquivo)
    if (erro) {
      setErrosArquivo([erro])
      return
    }
    setErrosArquivo([])
    liberar(etiqueta)
    setEtiqueta(novoArquivo(arquivo))
  }

  function adicionarFotos(lista: FileList | null) {
    if (!lista || lista.length === 0) return
    const erros: string[] = []
    const novos: Arquivo[] = []
    for (const arquivo of Array.from(lista)) {
      const erro = validarImagem(arquivo)
      if (erro) erros.push(erro)
      else novos.push(novoArquivo(arquivo))
    }
    setErrosArquivo(erros)
    if (novos.length > 0) setFotos((atual) => [...atual, ...novos])
  }

  function removerFoto(item: Arquivo) {
    liberar(item)
    setFotos((atual) => atual.filter((f) => f.id !== item.id))
  }

  function atualizarFoto(id: number, mudanca: Partial<Arquivo>) {
    setFotos((atual) => atual.map((f) => (f.id === id ? { ...f, ...mudanca } : f)))
  }

  async function enviarArquivo(
    item: Arquivo,
    id: number,
    tipo: TipoEvidencia,
    atualizar: (m: Partial<Arquivo>) => void
  ): Promise<boolean> {
    atualizar({ status: "enviando", erro: undefined })
    try {
      await enviarEvidencia(id, item.file, tipo)
      atualizar({ status: "enviada" })
      return true
    } catch (e) {
      atualizar({ status: "falhou", erro: mensagemDeErro(e) })
      return false
    }
  }

  async function enviar() {
    if (enviando || !codigoNorm.ok || !opNorm.ok || !ratNorm.ok || !etiqueta) return
    setEnviando(true)
    setErroEnvio(null)

    try {
      let id = ocorrenciaId
      if (id === null) {
        // 1. motobomba (linha código + OP)
        let motor: Motor | null =
          motorCriado ?? (verificacao.estado === "par" ? verificacao.motor : null)
        if (!motor) {
          setEtapa("Cadastrando a motobomba…")
          try {
            motor = await criarMotor({
              codigo_produto_famac: codigoNorm.valor,
              numero_op: opNorm.valor,
            })
          } catch (e) {
            // 409: alguém cadastrou o mesmo par nesse intervalo. Usa o que existe.
            if (e instanceof ApiError && e.status === 409) {
              motor = await buscarMotor(codigoNorm.valor, opNorm.valor)
              if (!motor) throw e
            } else {
              throw e
            }
          }
          setMotorCriado(motor)
        }

        // 2. ocorrência
        setEtapa("Criando a ocorrência…")
        const ocorrencia = await criarOcorrencia({
          motor_id: motor.id,
          cliente_nome: cliente.trim(),
          relato_tecnico: relato.trim(),
          numero_rat: ratNorm.valor,
        })
        id = ocorrencia.id
        setOcorrenciaId(id)
      }

      // 3 e 4. arquivos, um por vez; só os que ainda não foram enviados.
      let falhas = 0
      if (etiqueta.status !== "enviada") {
        setEtapa("Enviando a foto da etiqueta…")
        const ok = await enviarArquivo(etiqueta, id, "etiqueta_motor", (m) =>
          setEtiqueta((atual) => (atual ? { ...atual, ...m } : atual))
        )
        if (!ok) falhas++
      }
      const pendentes = fotos.filter((f) => f.status !== "enviada")
      for (let i = 0; i < pendentes.length; i++) {
        setEtapa(`Enviando foto ${i + 1} de ${pendentes.length}…`)
        const ok = await enviarArquivo(pendentes[i], id, "foto", (m) =>
          atualizarFoto(pendentes[i].id, m)
        )
        if (!ok) falhas++
      }

      if (falhas === 0) {
        // Volta ao painel do analista; a nova ocorrência aparece na lista com o aviso.
        navigate("/", { state: { aviso: `Ocorrência ${codigoOcorrencia(id)} criada.` } })
        return
      }
      setEtapa("")
    } catch (e) {
      setErroEnvio(mensagemDeErro(e))
      setEtapa("")
    }
    setEnviando(false)
  }

  const todos = [...(etiqueta ? [etiqueta] : []), ...fotos]
  const falhados = todos.filter((a) => a.status === "falhou")
  const enviados = todos.filter((a) => a.status === "enviada").length
  const totalEtapas = 2 + todos.length
  const feitas = (motorCriado || verificacao.estado === "par" || ocorrenciaId ? 1 : 0) +
    (ocorrenciaId ? 1 : 0) +
    enviados
  const parcial = ocorrenciaId !== null && !enviando && falhados.length > 0

  // Os botões de recuperação ficam no fim da página; leva o analista até eles.
  const avisoParcialRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (parcial) avisoParcialRef.current?.scrollIntoView({ block: "center" })
  }, [parcial])

  return (
    <div className="mx-auto flex w-full max-w-400 flex-col gap-3.5 p-8">
      <div>
        <Button
          variant="ghost"
          size="sm"
          className="-ml-2 gap-1.5 text-xs text-muted-foreground"
          onClick={() => navigate("/")}
          disabled={enviando}
        >
          <ArrowLeft className="size-3.5" />
          Voltar
        </Button>
      </div>

      <header className="mb-2">
        <h1 className="text-xl leading-tight font-bold tracking-tight">
          Nova ocorrência
        </h1>
        <p className="mt-1 text-xs text-muted-foreground">
          Anexe a foto da etiqueta e das avarias recebidas da assistência técnica e informe o código da motobomba e a OP.
        </p>
      </header>

      {errosArquivo.length > 0 && (
        <Aviso tipo="erro">
          <ul className="list-inside list-disc">
            {errosArquivo.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        </Aviso>
      )}

      {/* a. Motobomba */}
      <section className="rounded-xl border bg-card px-5 py-4">
        <h2 className={cn(tituloSecao, "mb-1 border-b pb-2.5")}>Motobomba</h2>
        <div className="mt-4 flex flex-col gap-5 sm:flex-row">
          <div className="w-full sm:w-52">
            <span className={rotuloClasse}>Etiqueta da motobomba</span>
            <div className="mt-1.5">
              {etiqueta ? (
                <Miniatura
                  item={etiqueta}
                  className="aspect-4/3 w-full"
                  onRemover={
                    travado
                      ? undefined
                      : () => {
                          liberar(etiqueta)
                          setEtiqueta(null)
                        }
                  }
                />
              ) : (
                <div className="flex aspect-4/3 w-full items-center justify-center rounded-lg border border-dashed px-3 text-center text-[11px] text-muted-foreground">
                  Nenhuma foto anexada.
                </div>
              )}
              <input
                id="arquivo-etiqueta"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="sr-only"
                tabIndex={-1}
                onChange={(e) => {
                  escolherEtiqueta(e.target.files)
                  e.target.value = ""
                }}
              />
              <Button
                variant="outline"
                size="sm"
                className="mt-2 w-full gap-1.5 text-xs"
                disabled={travado}
                onClick={() => document.getElementById("arquivo-etiqueta")?.click()}
              >
                <ImagePlus className="size-3.5" />
                {etiqueta ? "Trocar foto" : "Anexar foto da etiqueta"}
              </Button>
            </div>
          </div>

          <div className="flex flex-1 flex-col gap-4">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <Campo
                rotulo="Cód. da motobomba"
                htmlFor="codigo-bomba"
                dica="8 dígitos, ex.: 4121.1006"
                erro={codigoErroVisivel}
              >
                <Input
                  id="codigo-bomba"
                  value={codigo}
                  onChange={(e) => mudarCodigo(e.target.value)}
                  onBlur={sairDoCodigo}
                  disabled={travado}
                  inputMode="numeric"
                  autoComplete="off"
                  placeholder="4121.1006"
                  aria-invalid={codigoErroVisivel ? true : undefined}
                  aria-describedby={codigoErroVisivel ? "codigo-bomba-erro" : undefined}
                  className="h-8.5 font-mono text-[13px]"
                />
              </Campo>
              <Campo
                rotulo="Nº da OP"
                htmlFor="numero-op"
                dica="6 números, ex.: 123456"
                erro={opErroVisivel}
              >
                <Input
                  id="numero-op"
                  value={op}
                  onChange={(e) => mudarOp(e.target.value)}
                  onBlur={sairDaOp}
                  disabled={travado}
                  inputMode="numeric"
                  autoComplete="off"
                  placeholder="123456"
                  aria-invalid={opErroVisivel ? true : undefined}
                  aria-describedby={opErroVisivel ? "numero-op-erro" : undefined}
                  className="h-8.5 font-mono text-[13px]"
                />
              </Campo>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Button
                variant="outline"
                className="h-8.5 gap-2 text-xs font-semibold"
                disabled={travado || verificacao.estado === "verificando"}
                onClick={verificarMotor}
              >
                {verificacao.estado === "verificando" ? (
                  <LoaderCircle className="size-4 animate-spin" />
                ) : (
                  <Search className="size-4" />
                )}
                Verificar motobomba
              </Button>
            </div>

            {verificacao.estado === "par" && (
              <Aviso tipo="sucesso">
                <div className="font-semibold">Motobomba já cadastrada com esta OP.</div>
                <div className="mt-0.5">
                  {contar(verificacao.info.ocorrencias_do_par, "ocorrência anterior", "ocorrências anteriores")}.
                </div>
              </Aviso>
            )}
            {verificacao.estado === "codigo" && (
              <Aviso tipo="info">
                <div className="font-semibold">
                  Motobomba já cadastrada (código{" "}
                  <span className="font-mono">{verificacao.info.codigo_produto_famac}</span>,{" "}
                  {contar(verificacao.info.ocorrencias_do_codigo, "ocorrência", "ocorrências")} em outras OPs).
                </div>
                <div className="mt-0.5">Esta OP será registrada ao enviar.</div>
              </Aviso>
            )}
            {(verificacao.estado === "par" || verificacao.estado === "codigo") && verificacao.historico && (
              <HistoricoMotor historico={verificacao.historico} op={verificacao.info.numero_op} />
            )}
            {verificacao.estado === "novo" && (
              <Aviso tipo="info">
                <div className="font-semibold">Motobomba nova.</div>
                <div className="mt-0.5">Será cadastrada ao enviar.</div>
              </Aviso>
            )}
            {verificacao.estado === "erro" && (
              <Aviso tipo="erro">{verificacao.mensagem}</Aviso>
            )}
          </div>
        </div>
      </section>

      {/* b. Ocorrência */}
      <section className="rounded-xl border bg-card px-5 py-4">
        <h2 className={cn(tituloSecao, "mb-1 border-b pb-2.5")}>Ocorrência</h2>
        <div className="mt-4 flex flex-col gap-4">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-[1fr_20rem]">
            <Campo rotulo="Cliente" htmlFor="cliente">
              <Input
                id="cliente"
                value={cliente}
                onChange={(e) => setCliente(e.target.value)}
                disabled={travado}
                autoComplete="off"
                className="h-8.5 text-[13px]"
              />
            </Campo>
            <Campo
              rotulo="Nº da RAT (opcional)"
              htmlFor="numero-rat"
              dica="Número do relatório de assistência técnica, se já existir. Só números."
              erro={ratErroVisivel}
            >
              <Input
                id="numero-rat"
                value={rat}
                onChange={(e) => setRat(e.target.value)}
                onBlur={sairDaRat}
                disabled={travado}
                inputMode="numeric"
                autoComplete="off"
                aria-invalid={ratErroVisivel ? true : undefined}
                aria-describedby={ratErroVisivel ? "numero-rat-erro" : undefined}
                className="h-8.5 font-mono text-[13px]"
              />
            </Campo>
          </div>
          <Campo
            rotulo="Relato"
            htmlFor="relato"
            dica={`O que o cliente relatou ou o que foi observado (mínimo ${MIN_CARACTERES_RELATO} caracteres).`}
            erro={relatoErro}
          >
            <Textarea
              id="relato"
              value={relato}
              onChange={(e) => setRelato(e.target.value)}
              onBlur={() => setTocouRelato(true)}
              disabled={travado}
              aria-invalid={relatoErro ? true : undefined}
              aria-describedby={relatoErro ? "relato-erro" : undefined}
              placeholder="Descreva o problema…"
              className="min-h-24 text-[13px] md:text-[13px]"
            />
          </Campo>
        </div>
      </section>

      {/* c. Fotos da avaria */}
      <section className="rounded-xl border bg-card px-5 py-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className={tituloSecao}>
            Fotos da avaria{fotos.length > 0 && ` (${fotos.length})`}
          </h2>
          <input
            id="arquivo-fotos"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            multiple
            className="sr-only"
            tabIndex={-1}
            onChange={(e) => {
              adicionarFotos(e.target.files)
              e.target.value = ""
            }}
          />
          <Button
            variant="outline"
            size="sm"
            className="gap-1.5 text-xs"
            disabled={enviando}
            onClick={() => document.getElementById("arquivo-fotos")?.click()}
          >
            <ImagePlus className="size-3.5" />
            Anexar fotos
          </Button>
        </div>
        {fotos.length === 0 ? (
          <p className="mt-3 text-[13px] text-muted-foreground">
            Anexe ao menos uma foto da avaria enviada pela assistência técnica (JPEG, PNG ou WebP, até {TAMANHO_MAXIMO_MB} MB cada).
          </p>
        ) : (
          <div className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-5 lg:grid-cols-8">
            {fotos.map((f) => (
              <Miniatura
                key={f.id}
                item={f}
                onRemover={
                  enviando || f.status === "enviada" ? undefined : () => removerFoto(f)
                }
              />
            ))}
          </div>
        )}
      </section>

      {/* Envio */}
      {enviando && (
        <div
          role="status"
          className="rounded-xl border bg-card px-5 py-4"
          aria-live="polite"
        >
          <div className="flex items-center gap-2.5 text-[13px]">
            <LoaderCircle className="size-4 animate-spin text-primary" />
            <span>{etapa || "Enviando…"}</span>
          </div>
          <div
            className="mt-3 h-1.5 overflow-hidden rounded-full bg-muted"
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={totalEtapas}
            aria-valuenow={feitas}
          >
            <div
              className="h-full rounded-full bg-primary transition-[width]"
              style={{ width: `${Math.round((feitas / totalEtapas) * 100)}%` }}
            />
          </div>
        </div>
      )}

      {erroEnvio && (
        <Aviso tipo="erro">
          <div className="font-semibold">Não foi possível concluir o envio.</div>
          <div className="mt-0.5">{erroEnvio}</div>
          {ocorrenciaId === null && (
            <div className="mt-0.5">Nada foi enviado ainda; confira os dados e tente de novo.</div>
          )}
        </Aviso>
      )}

      {parcial && ocorrenciaId !== null && (
        <div ref={avisoParcialRef}>
        <Aviso tipo="aviso">
          <div className="font-semibold">
            A ocorrência foi criada, mas {falhados.length}{" "}
            {falhados.length === 1 ? "arquivo não foi enviado" : "arquivos não foram enviados"}.
          </div>
          <ul className="mt-1 list-inside list-disc">
            {falhados.map((a) => (
              <li key={a.id}>
                <span className="font-mono">{a.file.name}</span>
                {a.erro && <span>: {a.erro}</span>}
              </li>
            ))}
          </ul>
          <div className="mt-3 flex flex-wrap gap-2">
            <Button size="sm" className="text-xs" onClick={enviar}>
              Tentar novamente
            </Button>
            <Button
              size="sm"
              variant="outline"
              className="text-xs"
              onClick={() => navigate(`/ocorrencias/${ocorrenciaId}`)}
            >
              Abrir a ocorrência
            </Button>
          </div>
        </Aviso>
        </div>
      )}

      {!parcial && (
        <footer className="flex flex-wrap items-center justify-end gap-3 border-t pt-4">
          {pendencias.length > 0 && !enviando && (
            <span className="text-xs text-muted-foreground">
              Falta: {pendencias.join(", ")}.
            </span>
          )}
          <Button
            className="h-8.5 gap-2 px-3.5 text-xs font-semibold"
            disabled={enviando || pendencias.length > 0 || !ratNorm.ok}
            onClick={enviar}
          >
            {enviando && <LoaderCircle className="size-4 animate-spin" />}
            {enviando ? "Enviando…" : ocorrenciaId !== null ? "Concluir envio" : "Criar ocorrência"}
          </Button>
        </footer>
      )}
    </div>
  )
}
