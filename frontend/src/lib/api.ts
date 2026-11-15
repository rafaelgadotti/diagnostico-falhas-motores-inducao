import { carregarAuth, limparAuth } from "./auth"

const API_BASE_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/+$/, "")

export type StatusOcorrencia =
  | "aberta"
  | "em_analise"
  | "aguardando_info"
  | "concluida"

export type PerfilUsuario = "tecnico" | "analista" | "admin"

export interface Motor {
  id: number
  codigo_produto_famac: string | null
  numero_op: string | null
  numero_serie: string | null
  codigo_interno_famac: string | null
  codigo_sap_weg: string | null
  modelo: string | null
  fabricante: string | null
  potencia_cv: number | null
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
  numero_rat: string | null
  status: StatusOcorrencia
  relato_tecnico: string
  data_abertura: string
  data_conclusao: string | null
  atualizada_em: string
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
  | "cortesia"
  | "outro"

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
  const auth = carregarAuth()
  if (!auth) return encerrarSessao()

  const headers = new Headers(options?.headers)
  headers.set("Authorization", `Bearer ${auth.access_token}`)

  const response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers })
  if (response.status === 401) return encerrarSessao()
  return response
}

export class ApiError extends Error {
  status: number
  detail: unknown

  constructor(status: number, detail: unknown) {
    super(typeof detail === "string" ? detail : `A API respondeu com status ${status}`)
    this.status = status
    this.detail = detail
  }
}

async function erroDaResposta(response: Response): Promise<ApiError> {
  const corpo = await response.json().catch(() => null)
  return new ApiError(response.status, corpo?.detail ?? null)
}

export interface MotorNovo {
  codigo_produto_famac: string
  numero_op: string
  numero_serie?: string | null
  codigo_interno_famac?: string | null
  codigo_sap_weg?: string | null
  modelo?: string | null
  fabricante?: string | null
  potencia_cv?: number | null
}

export async function buscarMotor(
  codigoProdutoFamac: string,
  numeroOp: string
): Promise<Motor | null> {
  const params = new URLSearchParams({
    codigo_produto_famac: codigoProdutoFamac,
    numero_op: numeroOp,
  })
  const response = await apiFetch(`/motores/buscar?${params}`)
  if (response.status === 404) return null
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

export interface OcorrenciaResumo {
  id: number
  cliente_nome: string
  status: StatusOcorrencia
  data_abertura: string
  numero_rat: string | null
  tem_laudo: boolean
}

export interface MotobombaResumo {
  codigo_produto_famac: string
  total_ops: number
  total_ocorrencias: number
  total_laudos: number
  ultima_ocorrencia_em: string | null
}

export interface VerificacaoMotobomba {
  codigo_produto_famac: string
  numero_op: string
  par_existe: boolean
  codigo_existe: boolean
  motor: Motor | null
  ocorrencias_do_par: number
  ocorrencias_do_codigo: number
  ops_do_codigo: number
}

export async function verificarMotobomba(
  codigoProdutoFamac: string,
  numeroOp: string
): Promise<VerificacaoMotobomba> {
  const params = new URLSearchParams({ codigo_produto_famac: codigoProdutoFamac, numero_op: numeroOp })
  const response = await apiFetch(`/motores/verificar?${params}`)
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

export interface OcorrenciaDaMotobomba extends OcorrenciaResumo {
  numero_op: string | null
}

export interface MotobombaHistorico extends MotobombaResumo {
  limite: number
  ocorrencias: OcorrenciaDaMotobomba[]
}

export async function buscarHistoricoMotobomba(codigo: string): Promise<MotobombaHistorico | null> {
  const response = await apiFetch(`/motores/codigo/${encodeURIComponent(codigo)}/ocorrencias`)
  if (response.status === 404 || response.status === 422) return null
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

export async function getMotobombas(q?: string, signal?: AbortSignal): Promise<MotobombaResumo[]> {
  const params = q ? `?${new URLSearchParams({ q })}` : ""
  const response = await apiFetch(`/motores${params}`, { signal })
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

export async function criarMotor(dados: MotorNovo): Promise<Motor> {
  const response = await apiFetch("/motores", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dados),
  })
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

export async function criarOcorrencia(dados: {
  motor_id: number
  cliente_nome: string
  relato_tecnico: string
  numero_rat?: string | null
}): Promise<Ocorrencia> {
  const response = await apiFetch("/ocorrencias", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dados),
  })
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

export async function enviarEvidencia(
  ocorrenciaId: number,
  arquivo: File,
  tipo: TipoEvidencia
): Promise<Evidencia> {
  const form = new FormData()
  form.append("arquivo", arquivo)
  form.append("tipo", tipo)
  const response = await apiFetch(`/ocorrencias/${ocorrenciaId}/evidencias`, {
    method: "POST",
    body: form,
  })
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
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

export const SENHA_MINIMO = 8

export async function getUsuarios(): Promise<Usuario[]> {
  const response = await apiFetch("/usuarios")
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

export async function criarUsuario(dados: {
  nome: string
  email: string
  senha: string
  perfil: "admin" | "analista"
}): Promise<Usuario> {
  const response = await apiFetch("/usuarios", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dados),
  })
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

export async function alterarAtivoUsuario(id: number, ativo: boolean): Promise<Usuario> {
  const response = await apiFetch(`/usuarios/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ativo }),
  })
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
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

export interface CasoParecido {
  rat: string
  bobinagem_estator: boolean
  rolamento: boolean
  similaridade: number
  lote: number
}

export interface ScoresIA {
  bobinagem_estator: number
  rolamento: number
}

export interface FonteTexto {
  disponivel: boolean
  motivo: string | null
  scores: ScoresIA | null
  casos_parecidos: CasoParecido[]
}

export interface FonteFoto {
  disponivel: boolean
  motivo: string | null
  n_fotos: number | null
  scores: ScoresIA | null
}

export interface SugestaoIA {
  tipo_falha_id: number
  nome: string
  confianca: number
}

export interface PreDiagnostico {
  ocorrencia_id: number
  gerado_em: string
  texto: FonteTexto
  foto: FonteFoto
  sugestao: SugestaoIA | null
  sugestoes: SugestaoIA[]
  aviso: string
}

export interface LaudoNovo {
  tipo_falha_id: number
  tipos_adicionais_ids?: number[]
  garantia_procedente: boolean
  desfecho: Desfecho
  detalhes_desfecho?: string | null
}

export interface Laudo {
  id: number
  ocorrencia_id: number
  numero_laudo: string
  data_emissao: string
  analista: { id: number; nome: string }
  tipo_falha: { id: number; nome: string }
  tipos_falha: { id: number; nome: string }[]
  garantia_procedente: boolean
  desfecho: Desfecho
  detalhes_desfecho: string | null
  arquivo_pdf: string | null
  gera_pdf: boolean
  ia: string | null
}

async function postVazio<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await apiFetch(path, { method: "POST", signal })
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

export const analisarComIA = (id: number | string, signal?: AbortSignal) =>
  postVazio<PreDiagnostico>(`/ocorrencias/${id}/pre-diagnostico`, signal)

export async function getPreDiagnostico(id: number | string): Promise<PreDiagnostico | null> {
  const response = await apiFetch(`/ocorrencias/${id}/pre-diagnostico`)
  if (response.status === 404) return null
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

export const assumirAnalise = (id: number | string) =>
  postVazio<Ocorrencia>(`/ocorrencias/${id}/assumir`)
export const aguardarInformacao = (id: number | string) =>
  postVazio<Ocorrencia>(`/ocorrencias/${id}/aguardar-informacao`)
export const retomarAnalise = (id: number | string) =>
  postVazio<Ocorrencia>(`/ocorrencias/${id}/retomar`)

export async function emitirLaudo(id: number | string, dados: LaudoNovo): Promise<Laudo> {
  const response = await apiFetch(`/ocorrencias/${id}/laudo`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dados),
  })
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

export async function getLaudo(id: number | string): Promise<Laudo | null> {
  const response = await apiFetch(`/ocorrencias/${id}/laudo`)
  if (response.status === 404) return null
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

export interface LaudoHistorico {
  numero_laudo: string
  data_emissao: string
  ocorrencia_id: number
  codigo_produto_famac: string | null
  numero_op: string | null
  tipo_falha: string
  garantia_procedente: boolean
  desfecho: Desfecho
  analista: string
  tem_pdf: boolean
}

export async function getLaudos(q?: string, signal?: AbortSignal): Promise<LaudoHistorico[]> {
  const params = q ? `?${new URLSearchParams({ q })}` : ""
  const response = await apiFetch(`/laudos${params}`, { signal })
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

export interface Dashboard {
  total_ocorrencias: number
  por_status: Record<StatusOcorrencia, number>
  sem_atualizacao: number
  dias_sem_atualizacao: number
  total_laudos: number
  laudos_por_tipo_falha: { tipo_falha: string; total: number }[]
  por_garantia: { procedente: number; improcedente: number }
  por_desfecho: Record<Desfecho, number>
  ia: {
    ia_nao_usada: number
    ia_sem_sugestao: number
    ia_concordou: number
    ia_discordou: number
    taxa_concordancia: number | null
  }
  total_motobombas: number
  motobombas_reincidentes: Omit<MotobombaResumo, "ultima_ocorrencia_em">[]
}

export async function getDashboard(): Promise<Dashboard> {
  const response = await apiFetch("/dashboard")
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

async function baixarArquivo(path: string, nomeArquivo: string): Promise<void> {
  const response = await apiFetch(path)
  if (!response.ok) throw await erroDaResposta(response)
  const url = URL.createObjectURL(await response.blob())
  try {
    const link = document.createElement("a")
    link.href = url
    link.download = nomeArquivo
    document.body.appendChild(link)
    link.click()
    link.remove()
  } finally {
    setTimeout(() => URL.revokeObjectURL(url), 10_000)
  }
}

export const baixarPdfLaudo = (ocorrenciaId: number | string, numeroLaudo: string) =>
  baixarArquivo(`/ocorrencias/${ocorrenciaId}/laudo/pdf`, `${numeroLaudo}.pdf`)

export async function excluirOcorrencia(
  id: number | string
): Promise<{ excluida: boolean; ocorrencia_id: number; arquivos_removidos: boolean }> {
  const response = await apiFetch(`/ocorrencias/${id}`, { method: "DELETE" })
  if (!response.ok) throw await erroDaResposta(response)
  return response.json()
}

export function mensagemDaApi(erro: unknown, padrao: string): string {
  if (erro instanceof ApiError) {
    const d = erro.detail
    if (typeof d === "string" && d) return d
    if (d && typeof d === "object" && typeof (d as { mensagem?: unknown }).mensagem === "string") {
      return (d as { mensagem: string }).mensagem
    }
    if (Array.isArray(d) && typeof d[0]?.msg === "string") {
      return String(d[0].msg).replace(/^Value error, /, "")
    }
    return padrao
  }
  return "Não foi possível conectar ao servidor. Verifique sua conexão."
}
