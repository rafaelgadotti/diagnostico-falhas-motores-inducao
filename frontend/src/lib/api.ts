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

export async function getOcorrencias(): Promise<Ocorrencia[]> {
  const response = await fetch(`${API_BASE_URL}/ocorrencias`)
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
