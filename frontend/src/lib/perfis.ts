import type { PerfilUsuario } from "@/lib/api"

// Perfis que podem criar motor, ocorrência e evidência (espelha
// exigir_analista_ou_admin no backend; o backend é quem de fato bloqueia).
export const PERFIS_QUE_ESCREVEM: readonly PerfilUsuario[] = ["analista", "admin"]

export function podeEscrever(perfil: PerfilUsuario): boolean {
  return PERFIS_QUE_ESCREVEM.includes(perfil)
}
