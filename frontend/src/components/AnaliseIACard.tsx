import { useEffect, useRef, useState } from "react"
import { LoaderCircle, Sparkles } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Mensagem } from "@/components/Mensagem"
import { ApiError, analisarComIA, type PreDiagnostico } from "@/lib/api"
import { frasesFotos, frasesRelato, motivoSemSugestao, tipoDoCaso } from "@/lib/ia"

const rotuloClasse =
  "text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"

// Limite de espera da análise. Com os modelos já carregados ela leva menos de 1 s; a primeira
// após ligar o servidor sem pré-carga pode levar dezenas de segundos.
const LIMITE_ANALISE_MS = 120_000
// A partir daqui, a mensagem passa a mostrar o tempo decorrido.
const AVISO_DEMORA_S = 10

function mensagemDeErroIA(erro: unknown): string {
  if (erro instanceof DOMException && erro.name === "AbortError") {
    return "A análise demorou mais que o esperado e foi interrompida. Tente de novo em instantes ou siga manualmente."
  }
  if (erro instanceof ApiError) {
    if (erro.status === 503) return "IA indisponível neste servidor. Você pode seguir manualmente."
    if ((erro.status === 409 || erro.status === 422) && typeof erro.detail === "string") return erro.detail
  }
  return "Não foi possível concluir a análise. Você pode seguir manualmente."
}

export function AnaliseIACard({
  ocorrenciaId,
  resultado,
  podeAnalisar,
  onResultado,
}: {
  ocorrenciaId: number
  resultado: PreDiagnostico | null
  podeAnalisar: boolean
  onResultado: (r: PreDiagnostico) => void
}) {
  const [analisando, setAnalisando] = useState(false)
  const [segundos, setSegundos] = useState(0)
  const [erro, setErro] = useState<string | null>(null)
  // A ref bloqueia o segundo clique na hora; o estado só muda no próximo render.
  const emCursoRef = useRef(false)
  const abortarRef = useRef<AbortController | null>(null)
  const saiuDaTelaRef = useRef(false)

  // Ao sair da tela, cancela a espera (o servidor conclui por conta própria).
  useEffect(() => {
    saiuDaTelaRef.current = false
    return () => {
      saiuDaTelaRef.current = true
      abortarRef.current?.abort()
    }
  }, [])

  useEffect(() => {
    if (!analisando) return
    const inicio = Date.now()
    const timer = window.setInterval(() => setSegundos(Math.floor((Date.now() - inicio) / 1000)), 1000)
    return () => window.clearInterval(timer)
  }, [analisando])

  async function analisar() {
    if (emCursoRef.current) return
    emCursoRef.current = true
    const controle = new AbortController()
    abortarRef.current = controle
    const limite = window.setTimeout(() => controle.abort(), LIMITE_ANALISE_MS)
    setSegundos(0)
    setAnalisando(true)
    setErro(null)
    try {
      const resultado = await analisarComIA(ocorrenciaId, controle.signal)
      if (!saiuDaTelaRef.current) onResultado(resultado)
    } catch (e) {
      // Saiu da tela no meio: nada a mostrar. Abortado pelo limite: mostra o aviso.
      if (!saiuDaTelaRef.current) setErro(mensagemDeErroIA(e))
    } finally {
      window.clearTimeout(limite)
      emCursoRef.current = false
      setAnalisando(false)
    }
  }

  return (
    <section className="rounded-xl border bg-card px-5 py-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className={rotuloClasse}>Análise por IA</h2>
          <p className="mt-2 text-xs text-muted-foreground">
            Opcional. A sugestão não substitui a decisão do analista.
          </p>
        </div>
        {podeAnalisar && (
          <Button
            variant="outline"
            size="sm"
            className="gap-1.5 text-xs"
            disabled={analisando}
            onClick={analisar}
          >
            {analisando ? (
              <LoaderCircle className="size-3.5 animate-spin" />
            ) : (
              <Sparkles className="size-3.5" />
            )}
            {resultado ? "Analisar novamente" : "Analisar com IA"}
          </Button>
        )}
      </div>

      {analisando && (
        <p role="status" className="mt-3 text-xs text-muted-foreground">
          {segundos < AVISO_DEMORA_S
            ? "Analisando…"
            : `Carregando os modelos de IA (${segundos} s)… isso só acontece na primeira análise após ligar o servidor.`}
        </p>
      )}

      {erro && (
        <Mensagem tipo="erro" className="mt-3">
          {erro}
        </Mensagem>
      )}

      {resultado && <Resultado r={resultado} />}
    </section>
  )
}

function Resultado({ r }: { r: PreDiagnostico }) {
  const casos = r.texto.casos_parecidos
  return (
    <div className="mt-4 flex flex-col gap-4">
      <div className="rounded-lg border bg-muted/40 px-3.5 py-3">
        <div className={rotuloClasse}>Sugestão</div>
        {r.sugestao ? (
          <div className="mt-1 text-sm font-semibold">
            {(r.sugestoes?.length ? r.sugestoes : [r.sugestao]).map((s) => s.nome).join(" + ")}
          </div>
        ) : (
          <>
            <div className="mt-1 text-sm font-semibold">Sem sugestão automática</div>
            <div className="mt-0.5 text-xs text-muted-foreground">
              Motivo: {motivoSemSugestao(r)}
            </div>
          </>
        )}
      </div>

      <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2">
        <div>
          <div className={rotuloClasse}>Relato</div>
          {r.texto.disponivel && r.texto.scores ? (
            <ul className="mt-1.5 flex flex-col gap-1 text-xs">
              {frasesRelato(r.texto.scores).map((f) => (
                <li key={f.rotulo}>
                  <span className="font-medium">{f.rotulo}:</span> {f.frase}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-1.5 text-xs text-muted-foreground">
              Indisponível{r.texto.motivo ? `. ${r.texto.motivo}` : "."}
            </p>
          )}
        </div>
        <div>
          <div className={rotuloClasse}>
            Fotos{r.foto.n_fotos ? ` (${r.foto.n_fotos})` : ""}
          </div>
          {r.foto.disponivel && r.foto.scores ? (
            <ul className="mt-1.5 flex flex-col gap-1 text-xs">
              {frasesFotos(r.foto.scores).map((f) => (
                <li key={f.rotulo}>
                  <span className="font-medium">{f.rotulo}:</span>{" "}
                  {f.indica ? "indicam" : "não indicam"}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-1.5 text-xs text-muted-foreground">
              Indisponível{r.foto.motivo ? `. ${r.foto.motivo}` : "."}
            </p>
          )}
        </div>
      </div>

      {casos.length > 0 && (
        <div>
          <div className={rotuloClasse}>Casos parecidos</div>
          <div className="mt-1.5 overflow-hidden rounded-lg border">
            <table className="w-full text-xs">
              <thead className="border-b bg-muted/40 text-left text-muted-foreground">
                <tr>
                  <th className="px-3 py-1.5 font-medium">RAT</th>
                  <th className="px-3 py-1.5 font-medium">Tipo</th>
                  <th className="px-3 py-1.5 text-right font-medium">Similaridade</th>
                </tr>
              </thead>
              <tbody>
                {casos.map((c) => (
                  <tr key={c.rat} className="border-b last:border-b-0">
                    <td className="px-3 py-1.5 font-mono">{c.rat}</td>
                    <td className="px-3 py-1.5">{tipoDoCaso(c)}</td>
                    <td className="px-3 py-1.5 text-right font-mono">
                      {c.similaridade.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <p className="text-[11px] text-muted-foreground">{r.aviso}</p>
    </div>
  )
}
