export type Tema = "claro" | "escuro"

const STORAGE_KEY = "famac.tema"

// Sem escolha salva (ou localStorage indisponível) = escuro, como sempre foi.
export function lerTema(): Tema {
  try {
    return localStorage.getItem(STORAGE_KEY) === "claro" ? "claro" : "escuro"
  } catch {
    return "escuro"
  }
}

export function aplicarTema(tema: Tema) {
  document.documentElement.classList.toggle("dark", tema === "escuro")
}

export function definirTema(tema: Tema): Tema {
  try {
    localStorage.setItem(STORAGE_KEY, tema)
  } catch {
    // Sem armazenamento: a escolha vale só nesta sessão.
  }
  aplicarTema(tema)
  return tema
}
