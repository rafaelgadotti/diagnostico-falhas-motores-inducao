import { TAMANHO_MAXIMO_BYTES, TAMANHO_MAXIMO_MB } from "@/lib/constantes"

export type Normalizado = { ok: true; valor: string } | { ok: false; erro: string }

const MSG_CODIGO_BOMBA = "O código da motobomba tem 8 dígitos, ex.: 4121.1006."
const MSG_NUMERO_RAT = "O número da RAT aceita só números (3 a 7 dígitos)."
const MSG_NUMERO_OP = "A OP deve ter só números, ex.: 123456."
const MSG_NUMERO_OP_TAMANHO = "A OP tem 6 dígitos, ex.: 123456."

export function normalizarCodigoBomba(texto: string): Normalizado {
  const achado = /^(\d{4})\.?(\d{4})$/.exec(texto.trim())
  if (!achado) return { ok: false, erro: MSG_CODIGO_BOMBA }
  return { ok: true, valor: `${achado[1]}.${achado[2]}` }
}

function nomeDoCaractere(c: string): string {
  return /\s/.test(c) ? "espaço" : c
}

export function erroCaractereCodigoBomba(texto: string): string | null {
  const c = Array.from(texto.trim()).find((x) => !/[\d.]/.test(x))
  return c === undefined ? null : `O código só aceita números e ponto. Remova o caractere “${nomeDoCaractere(c)}”.`
}

export function erroCaractereNumeroOp(texto: string): string | null {
  const c = Array.from(texto.trim()).find((x) => !/\d/.test(x))
  return c === undefined ? null : `A OP aceita só números. Remova “${nomeDoCaractere(c)}”.`
}

export function erroCaractereNumeroRat(texto: string): string | null {
  const c = Array.from(texto.trim()).find((x) => !/\d/.test(x))
  return c === undefined ? null : `A RAT aceita só números. Remova “${nomeDoCaractere(c)}”.`
}

export type NormalizadoOpcional = { ok: true; valor: string | null } | { ok: false; erro: string }

export function normalizarNumeroRat(texto: string): NormalizadoOpcional {
  const limpo = texto.trim()
  if (limpo === "") return { ok: true, valor: null }
  const semZeros = limpo.replace(/^0+/, "")
  if (!/^\d{3,7}$/.test(limpo) || semZeros === "") return { ok: false, erro: MSG_NUMERO_RAT }
  return { ok: true, valor: semZeros }
}

export function erroExcessoNumeroOp(texto: string): string | null {
  const limpo = texto.trim()
  return /^\d+$/.test(limpo) && limpo.length > 6 ? "A OP tem 6 dígitos. Remova o excesso." : null
}

export function normalizarNumeroOp(texto: string): Normalizado {
  const limpo = texto.trim()
  if (limpo !== "" && !/^\d+$/.test(limpo)) return { ok: false, erro: MSG_NUMERO_OP }
  if (!/^\d{6}$/.test(limpo)) return { ok: false, erro: MSG_NUMERO_OP_TAMANHO }
  return { ok: true, valor: limpo }
}

const TIPOS_IMAGEM_ACEITOS = ["image/jpeg", "image/png", "image/webp"]

export function validarImagem(arquivo: File): string | null {
  const nome = arquivo.name.toLowerCase()
  if (/\.(heic|heif)$/.test(nome) || /^image\/hei[cf]/.test(arquivo.type)) {
    return `"${arquivo.name}": o formato HEIC (iPhone) não é aceito. Envie JPEG, PNG ou WebP.`
  }
  if (!TIPOS_IMAGEM_ACEITOS.includes(arquivo.type)) {
    return `"${arquivo.name}": formato não aceito. Envie JPEG, PNG ou WebP.`
  }
  if (arquivo.size === 0) {
    return `"${arquivo.name}": o arquivo está vazio.`
  }
  if (arquivo.size > TAMANHO_MAXIMO_BYTES) {
    return `"${arquivo.name}": o arquivo passa de ${TAMANHO_MAXIMO_MB} MB.`
  }
  return null
}
