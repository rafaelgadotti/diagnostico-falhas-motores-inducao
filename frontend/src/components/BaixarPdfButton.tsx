import { useState } from "react"
import { FileDown, LoaderCircle } from "lucide-react"

import { Button } from "@/components/ui/button"
import { baixarPdfLaudo, mensagemDaApi } from "@/lib/api"

export function BaixarPdfButton({
  ocorrenciaId,
  numeroLaudo,
  rotulo = "Baixar PDF",
  className,
}: {
  ocorrenciaId: number
  numeroLaudo: string
  rotulo?: string
  className?: string
}) {
  const [baixando, setBaixando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  async function baixar() {
    if (baixando) return
    setBaixando(true)
    setErro(null)
    try {
      await baixarPdfLaudo(ocorrenciaId, numeroLaudo)
    } catch (e) {
      setErro(mensagemDaApi(e, "Não foi possível baixar o PDF."))
    } finally {
      setBaixando(false)
    }
  }

  return (
    <span className="inline-flex flex-col items-end gap-1">
      <Button
        variant="outline"
        size="sm"
        className={className ?? "gap-1.5 text-xs"}
        disabled={baixando}
        onClick={(e) => {
          // Na tabela do Histórico a linha inteira é clicável.
          e.stopPropagation()
          baixar()
        }}
      >
        {baixando ? (
          <LoaderCircle className="size-3.5 animate-spin" />
        ) : (
          <FileDown className="size-3.5" />
        )}
        {rotulo}
      </Button>
      {erro && (
        <span role="alert" className="text-[10.5px] text-destructive">
          {erro}
        </span>
      )}
    </span>
  )
}
