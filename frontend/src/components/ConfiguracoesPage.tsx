import { useState } from "react"
import { Check, Moon, Sun, type LucideIcon } from "lucide-react"

import type { PerfilUsuario, Usuario } from "@/lib/api"
import { definirTema, lerTema, type Tema } from "@/lib/tema"
import { cn } from "@/lib/utils"

const rotuloClasse = "text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"

const perfilLabels: Record<PerfilUsuario, string> = {
  tecnico: "Técnico",
  analista: "Analista",
  admin: "Admin",
}

const opcoesTema: { valor: Tema; rotulo: string; descricao: string; icone: LucideIcon }[] = [
  { valor: "claro", rotulo: "Claro", descricao: "Fundo claro, menu em verde FAMAC.", icone: Sun },
  { valor: "escuro", rotulo: "Escuro", descricao: "Fundo escuro, mais confortável à noite.", icone: Moon },
]

export function ConfiguracoesPage({ usuario }: { usuario: Usuario }) {
  const [tema, setTema] = useState(lerTema)

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-5 p-8">
      <div>
        <h1 className="text-xl leading-tight font-bold tracking-tight">Configurações</h1>
        <p className="mt-1 text-xs text-muted-foreground">
          Preferências deste navegador e dados da sua conta.
        </p>
      </div>

      <section className="rounded-xl border bg-card px-5 py-4">
        <h2 className={rotuloClasse}>Aparência</h2>
        <p className="mt-1 text-xs text-muted-foreground">
          A escolha fica salva neste navegador.
        </p>
        <div role="radiogroup" aria-label="Tema" className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
          {opcoesTema.map(({ valor, rotulo, descricao, icone: Icone }) => {
            const ativo = tema === valor
            return (
              <button
                key={valor}
                type="button"
                role="radio"
                aria-checked={ativo}
                onClick={() => setTema(definirTema(valor))}
                className={cn(
                  "flex items-start gap-3 rounded-lg border px-3.5 py-3 text-left transition-colors",
                  ativo ? "border-primary bg-primary/10" : "hover:bg-muted"
                )}
              >
                <Icone className="mt-0.5 size-4 shrink-0" />
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold">{rotulo}</span>
                  <span className="block text-xs text-muted-foreground">{descricao}</span>
                </span>
                {ativo && <Check className="mt-0.5 size-4 shrink-0 text-primary" />}
              </button>
            )
          })}
        </div>
      </section>

      <section className="rounded-xl border bg-card px-5 py-4">
        <h2 className={rotuloClasse}>Conta</h2>
        <dl className="mt-3 grid grid-cols-1 gap-3 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-xs text-muted-foreground">Nome</dt>
            <dd className="font-medium break-words">{usuario.nome}</dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">E-mail</dt>
            <dd className="font-medium break-all">{usuario.email}</dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">Perfil</dt>
            <dd className="font-medium">{perfilLabels[usuario.perfil]}</dd>
          </div>
        </dl>
      </section>
    </div>
  )
}
