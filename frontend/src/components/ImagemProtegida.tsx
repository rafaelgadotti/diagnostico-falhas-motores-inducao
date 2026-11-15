import { useEffect, useState, type ReactNode } from "react"

import { apiFetch } from "@/lib/api"
import { cn } from "@/lib/utils"

type Estado = { caminho: string; url: string | null; falhou: boolean }

export function ImagemProtegida({
  caminho,
  alt,
  className,
  fallback,
}: {
  caminho: string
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

  const atual = estado.caminho === caminho ? estado : null

  if (atual?.falhou) return <>{fallback}</>
  if (!atual?.url) {
    return <div aria-label={`Carregando ${alt}`} className={cn("animate-pulse bg-muted", className)} />
  }
  return <img src={atual.url} alt={alt} className={className} />
}
