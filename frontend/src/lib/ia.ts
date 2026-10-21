import type { CasoParecido, PreDiagnostico, ScoresIA } from "@/lib/api"

export const ROTULOS_IA = ["bobinagem_estator", "rolamento"] as const
export type RotuloIA = (typeof ROTULOS_IA)[number]

export const NOME_ROTULO: Record<RotuloIA, string> = {
  bobinagem_estator: "Bobinagem/Estator",
  rolamento: "Rolamento",
}

// Mesmo valor do LIMIAR_FOTO provisório do backend: acima disso as fotos "indicam" o tipo.
const LIMIAR_FOTO_INDICA = 0.5
const VIZINHOS = 5

// Por que não houve sugestão pré-selecionada.
export function motivoSemSugestao(p: PreDiagnostico): string {
  const { texto, foto } = p
  if (!texto.disponivel && !foto.disponivel) {
    return "o relato e as fotos não puderam ser analisados."
  }
  if (!texto.disponivel) {
    return `o relato não pôde ser analisado${texto.motivo ? ` (${minuscula(texto.motivo)})` : ""}; só as fotos foram usadas.`
  }
  if (!foto.disponivel) {
    return `as fotos não puderam ser analisadas${foto.motivo ? ` (${minuscula(foto.motivo)})` : ""}; só o relato foi usado.`
  }
  return "as fontes divergem ou não apontam com segurança o mesmo tipo de falha."
}

function minuscula(texto: string): string {
  return texto.replace(/\.$/, "").replace(/^./, (c) => c.toLowerCase())
}

// "4 de 5 casos parecidos são deste tipo", por tipo.
export function frasesRelato(scores: ScoresIA): { rotulo: string; frase: string }[] {
  return ROTULOS_IA.map((r) => ({
    rotulo: NOME_ROTULO[r],
    frase: `${Math.round(scores[r] * VIZINHOS)} de ${VIZINHOS} casos parecidos são deste tipo`,
  }))
}

// "indicam" / "não indicam", por tipo (sem percentuais).
export function frasesFotos(scores: ScoresIA): { rotulo: string; indica: boolean }[] {
  return ROTULOS_IA.map((r) => ({ rotulo: NOME_ROTULO[r], indica: scores[r] >= LIMIAR_FOTO_INDICA }))
}

export function tipoDoCaso(c: CasoParecido): string {
  if (c.bobinagem_estator && c.rolamento) return "Bobinagem/Estator e Rolamento"
  if (c.bobinagem_estator) return NOME_ROTULO.bobinagem_estator
  if (c.rolamento) return NOME_ROTULO.rolamento
  return "Outro tipo"
}
