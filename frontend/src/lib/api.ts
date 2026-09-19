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
