import { useEffect, useState, type ReactNode } from "react"

import { apiFetch } from "@/lib/api"
import { cn } from "@/lib/utils"

type Estado = { caminho: string; url: string | null; falhou: boolean }

// /uploads exige token e um <img src> não envia o cabeçalho Authorization: busca com
// apiFetch, mostra por URL de blob e libera o blob ao desmontar ou trocar de imagem.
export function ImagemProtegida({
  caminho,
  alt,
  className,
  fallback,
}: {
  caminho: string // caminho_arquivo da evidência, ex.: "uploads/4/abc.jpg"
  alt: string
  className?: string
  fallback: ReactNode
}) {
  const [estado, setEstado] = useState<Estado>({ caminho, url: null, falhou: false })

  useEffect(() => {
    let cancelado = false
    let url: string | null = null
    apiFetch(`/${caminho}`)
      .then((r) => {
        if (!r.ok) throw new Error(`status ${r.status}`)
        return r.blob()
      })
      .then((blob) => {
        if (cancelado) return
        url = URL.createObjectURL(blob)
        setEstado({ caminho, url, falhou: false })
      })
      .catch(() => {
        if (!cancelado) setEstado({ caminho, url: null, falhou: true })
      })
    return () => {
      cancelado = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [caminho])

  // Ignora o resultado de uma imagem anterior enquanto a nova carrega.
  const atual = estado.caminho === caminho ? estado : null

  if (atual?.falhou) return <>{fallback}</>
  if (!atual?.url) {
    return <div aria-label={`Carregando ${alt}`} className={cn("animate-pulse bg-muted", className)} />
  }
  return <img src={atual.url} alt={alt} className={className} />
}
