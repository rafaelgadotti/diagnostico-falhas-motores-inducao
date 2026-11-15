import { useState } from "react"

const ITENS_POR_PAGINA = 10

export function usePaginacao<T>(itens: T[], chave: string, porPagina = ITENS_POR_PAGINA) {
  const [estado, setEstado] = useState({ chave, pagina: 1 })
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
