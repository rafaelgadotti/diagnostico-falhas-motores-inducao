import type { PerfilUsuario } from "@/lib/api"

const PERFIS_QUE_ESCREVEM: readonly PerfilUsuario[] = ["analista", "admin"]

export function podeEscrever(perfil: PerfilUsuario): boolean {
  return PERFIS_QUE_ESCREVEM.includes(perfil)
}
