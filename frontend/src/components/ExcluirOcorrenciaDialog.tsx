import { useState } from "react"
import { LoaderCircle } from "lucide-react"

import { Mensagem } from "@/components/Mensagem"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"

// Confirmação por digitação do código da ocorrência (ex.: OC-0004). Só o admin chega aqui.
export function ExcluirOcorrenciaDialog({
  codigo,
  aberto,
  excluindo,
  erro,
  onFechar,
  onConfirmar,
}: {
  codigo: string
  aberto: boolean
  excluindo: boolean
  erro: string | null
  onFechar: () => void
  onConfirmar: () => void
}) {
  const [digitado, setDigitado] = useState("")
  const confere = digitado.trim().toUpperCase() === codigo.toUpperCase()

  return (
    <Dialog
      open={aberto}
      onOpenChange={(a) => {
        if (!a && !excluindo) {
          setDigitado("")
          onFechar()
        }
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Excluir ocorrência {codigo}</DialogTitle>
          <DialogDescription>
            Isto apaga a ocorrência, as fotos e as análises de IA. A motobomba continua cadastrada.
            Não pode ser desfeito.
          </DialogDescription>
        </DialogHeader>
        <div className="flex flex-col gap-1.5">
          <label
            htmlFor="confirmar-codigo"
            className="text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"
          >
            Digite {codigo} para confirmar
          </label>
          <Input
            id="confirmar-codigo"
            value={digitado}
            onChange={(e) => setDigitado(e.target.value)}
            autoComplete="off"
            disabled={excluindo}
            className="h-8.5 font-mono text-[13px]"
          />
        </div>
        {erro && <Mensagem tipo="erro">{erro}</Mensagem>}
        <DialogFooter>
          <Button
            variant="outline"
            disabled={excluindo}
            onClick={() => {
              setDigitado("")
              onFechar()
            }}
          >
            Cancelar
          </Button>
          <Button
            variant="destructive"
            disabled={!confere || excluindo}
            onClick={onConfirmar}
            className="gap-1.5"
          >
            {excluindo && <LoaderCircle className="size-4 animate-spin" />}
            Excluir ocorrência
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
