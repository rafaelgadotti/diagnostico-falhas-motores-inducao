import { useState } from "react"

export const ITENS_POR_PAGINA = 10

/**
 * Paginação no navegador: a lista inteira já está carregada e só um pedaço é exibido.
 * `chave` deve mudar quando a busca ou o filtro mudam: a página volta para a 1.
 */
export function usePaginacao<T>(itens: T[], chave: string, porPagina = ITENS_POR_PAGINA) {
  const [estado, setEstado] = useState({ chave, pagina: 1 })
  // Ajuste durante o render (padrão do React para "resetar estado quando uma prop muda").
  if (estado.chave !== chave) setEstado({ chave, pagina: 1 })

  const totalPaginas = Math.max(1, Math.ceil(itens.length / porPagina))
  const pagina = Math.min(estado.chave === chave ? estado.pagina : 1, totalPaginas)
  const inicio = (pagina - 1) * porPagina
  return {
    pagina,
    totalPaginas,
    inicio,
    fim: Math.min(inicio + porPagina, itens.length),
    visiveis: itens.slice(inicio, inicio + porPagina),
    irPara: (p: number) => setEstado({ chave, pagina: Math.min(Math.max(1, p), totalPaginas) }),
  }
}
