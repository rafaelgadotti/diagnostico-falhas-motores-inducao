import { carregarAuth, limparAuth } from "./auth"

export const API_BASE_URL = "http://127.0.0.1:8000"

export type StatusOcorrencia =
  | "aberta"
  | "em_analise"
  | "aguardando_info"
  | "concluida"

export type PerfilUsuario = "tecnico" | "analista" | "admin"

export interface Motor {
  id: number
  numero_serie: string
  codigo_interno_famac: string | null
  codigo_sap_weg: string | null
  modelo: string
  fabricante: string
  potencia_cv: number
}

export interface Tecnico {
  id: number
  nome: string
  email: string
  perfil: PerfilUsuario
  ativo: boolean
}

export interface Ocorrencia {
  id: number
  motor: Motor
  tecnico: Tecnico
  cliente_nome: string
  status: StatusOcorrencia
  relato_tecnico: string
  data_abertura: string
  data_conclusao: string | null
}

export type TipoEvidencia = "foto" | "video" | "audio" | "documento" | "etiqueta_motor"

export interface Evidencia {
  id: number
  tipo: TipoEvidencia
  caminho_arquivo: string
  enviado_em: string
}

export interface OcorrenciaDetalhe extends Ocorrencia {
  evidencias: Evidencia[]
}

export type CategoriaFalha = "eletrica" | "mecanica"

export interface TipoFalha {
  id: number
  nome: string
  categoria: CategoriaFalha
  descricao: string | null
}

export type Desfecho =
  | "devolucao"
  | "reembolso"
  | "conserto_interno"
  | "encaminhado_fabricante"
  | "outro"

// Sem sessão válida, a única saída é voltar ao login: limpa a sessão e recarrega
// para o App.tsx renderizar a LoginPage. A promise nunca resolve, para a tela
// não piscar a mensagem de erro enquanto o reload acontece.
// A trava evita reloads repetidos quando várias chamadas em paralelo recebem 401.
let encerrandoSessao = false

function encerrarSessao(): Promise<never> {
  if (!encerrandoSessao) {
    encerrandoSessao = true
    limparAuth()
    window.location.reload()
  }
  return new Promise<never>(() => {})
}

export async function apiFetch(path: string, options?: RequestInit): Promise<Response> {
  // carregarAuth() já trata token ausente ou expirado (e limpa o storage).
  const auth = carregarAuth()
  if (!auth) return encerrarSessao()

  // Headers normaliza objeto, array ou instância de Headers vindos em options.
  const headers = new Headers(options?.headers)
  headers.set("Authorization", `Bearer ${auth.access_token}`)

  const response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers })
  if (response.status === 401) return encerrarSessao()
  return response
}

export async function getOcorrencias(): Promise<Ocorrencia[]> {
  const response = await apiFetch("/ocorrencias")
  if (!response.ok) {
    throw new Error(`A API respondeu com status ${response.status}`)
  }
  return response.json()
}

export async function getOcorrencia(id: string): Promise<OcorrenciaDetalhe> {
  const response = await apiFetch(`/ocorrencias/${encodeURIComponent(id)}`)
  if (!response.ok) {
    throw new Error(`A API respondeu com status ${response.status}`)
  }
  return response.json()
}

export async function getTiposFalha(): Promise<TipoFalha[]> {
  const response = await apiFetch("/tipos_falha")
  if (!response.ok) {
    throw new Error(`A API respondeu com status ${response.status}`)
  }
  return response.json()
}

export interface Usuario {
  id: number
  nome: string
  email: string
  perfil: PerfilUsuario
  ativo: boolean
}

export interface TokenResponse {
  access_token: string
  token_type: string
  usuario: Usuario
}

export async function login(email: string, senha: string): Promise<TokenResponse> {
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, senha }),
    })
  } catch {
    throw new Error("Não foi possível conectar ao servidor. Verifique sua conexão.")
  }

  if (!response.ok) {
    const corpo = await response.json().catch(() => null)
    throw new Error(corpo?.detail ?? "Não foi possível entrar. Tente novamente.")
  }

  return response.json()
}
