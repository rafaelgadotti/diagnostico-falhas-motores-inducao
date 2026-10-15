// Mesmas regras de normalizar_codigo_produto / normalizar_numero_op do backend.
// O backend continua sendo quem decide; aqui é só para avisar antes de enviar.

export type Normalizado = { ok: true; valor: string } | { ok: false; erro: string }

export const MSG_CODIGO_BOMBA = "O código da bomba tem 8 dígitos, ex.: 4121.1006."
export const MSG_NUMERO_OP = "A OP deve ter só números, ex.: 142295."

export function normalizarCodigoBomba(texto: string): Normalizado {
  const achado = /^(\d{4})\.?(\d{4})$/.exec(texto.trim())
  if (!achado) return { ok: false, erro: MSG_CODIGO_BOMBA }
  return { ok: true, valor: `${achado[1]}.${achado[2]}` }
}

export function normalizarNumeroOp(texto: string): Normalizado {
  const limpo = texto.trim()
  if (!/^\d{1,10}$/.test(limpo)) return { ok: false, erro: MSG_NUMERO_OP }
  return { ok: true, valor: limpo }
}

export const TIPOS_IMAGEM_ACEITOS = ["image/jpeg", "image/png", "image/webp"]
export const TAMANHO_MAXIMO_BYTES = 10 * 1024 * 1024

// Devolve a mensagem de erro, ou null se o arquivo pode ser enviado.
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
    return `"${arquivo.name}": o arquivo passa de 10 MB.`
  }
  return null
}
