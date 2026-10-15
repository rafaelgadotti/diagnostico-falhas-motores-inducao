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

export function alternarTema(atual: Tema): Tema {
  const novo: Tema = atual === "escuro" ? "claro" : "escuro"
  try {
    localStorage.setItem(STORAGE_KEY, novo)
  } catch {
    // Sem armazenamento: a troca vale só nesta sessão.
  }
  aplicarTema(novo)
  return novo
}
