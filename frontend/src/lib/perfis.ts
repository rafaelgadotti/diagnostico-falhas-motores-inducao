import type { PerfilUsuario } from "@/lib/api"

// Perfis que podem cadastrar motobomba, ocorrência e evidência (espelha
// exigir_analista_ou_admin no backend; o backend é quem de fato bloqueia).
const PERFIS_QUE_ESCREVEM: readonly PerfilUsuario[] = ["analista", "admin"]

export function podeEscrever(perfil: PerfilUsuario): boolean {
  return PERFIS_QUE_ESCREVEM.includes(perfil)
}
