import { useNavigate } from "react-router-dom"
import { ArrowLeft } from "lucide-react"

import { Button } from "@/components/ui/button"

// Placeholder: a rota existe, o formulário ainda não.
export function NovaOcorrenciaPage() {
  const navigate = useNavigate()

  return (
    <div className="mx-auto flex w-full max-w-400 flex-col gap-3.5 p-8">
      <div>
        <Button
          variant="ghost"
          size="sm"
          className="-ml-2 gap-1.5 text-xs text-muted-foreground"
          onClick={() => navigate("/")}
        >
          <ArrowLeft className="size-3.5" />
          Voltar
        </Button>
      </div>
      <h1 className="text-xl leading-tight font-bold tracking-tight">Nova ocorrência</h1>
      <p className="text-sm text-muted-foreground">Formulário em construção.</p>
    </div>
  )
}
