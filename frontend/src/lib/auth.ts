import type { TokenResponse } from "./api"

const STORAGE_KEY = "famac.auth"

export type Auth = TokenResponse

function decodificarExpiracaoJwt(token: string): number | null {
  try {
    const payloadBase64Url = token.split(".")[1]
    if (!payloadBase64Url) return null
    const base64 = payloadBase64Url.replace(/-/g, "+").replace(/_/g, "/")
    const padding = base64.length % 4 === 0 ? "" : "=".repeat(4 - (base64.length % 4))
    const payload = JSON.parse(atob(base64 + padding))
    return typeof payload.exp === "number" ? payload.exp : null
  } catch {
    return null
  }
}

export function salvarAuth(auth: Auth) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(auth))
}

export function carregarAuth(): Auth | null {
  try {
    const bruto = localStorage.getItem(STORAGE_KEY)
    if (!bruto) return null

    const auth = JSON.parse(bruto) as Auth
    const exp = decodificarExpiracaoJwt(auth.access_token)
    if (exp === null || exp * 1000 <= Date.now()) {
      limparAuth()
      return null
    }

    return auth
  } catch {
    return null
  }
}

export function limparAuth() {
  localStorage.removeItem(STORAGE_KEY)
}
