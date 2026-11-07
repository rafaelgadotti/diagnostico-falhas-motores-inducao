import { useState, type FormEvent } from "react"
import { Award, TriangleAlert } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NeuralNetworkPattern } from "@/components/NeuralNetworkPattern"
import { login, type TokenResponse } from "@/lib/api"
import { salvarAuth } from "@/lib/auth"
import logo from "@/assets/Logo_site_1.png"

interface LoginPageProps {
  onLoginSuccess: (auth: TokenResponse) => void
}

export function LoginPage({ onLoginSuccess }: LoginPageProps) {
  const [email, setEmail] = useState("")
  const [senha, setSenha] = useState("")
  const [carregando, setCarregando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setErro(null)

    if (!email.trim() || !senha.trim()) {
      setErro("Preencha e-mail e senha.")
      return
    }

    setCarregando(true)
    try {
      const auth = await login(email, senha)
      salvarAuth(auth)
      onLoginSuccess(auth)
    } catch (err) {
      setErro(err instanceof Error ? err.message : "Não foi possível entrar. Tente novamente.")
    } finally {
      setCarregando(false)
    }
  }

  return (
    <div className="dark relative flex min-h-screen bg-background text-foreground">
      {/* A largura fica sempre em 40%: o conteúdo encolhe junto, em vez de alargar o painel. */}
      <div className="relative hidden w-2/5 min-w-0 shrink-0 flex-col items-center justify-center bg-[#006557] p-6 md:flex lg:p-10">
        <div className="relative z-20 flex w-full max-w-xs flex-col items-center gap-6">
          <div className="flex size-17 items-center justify-center rounded-full border border-white/30 bg-white/12">
            <Award className="size-8 text-white" />
          </div>
          <div className="flex w-full items-center justify-center rounded-2xl bg-white px-6 py-6 shadow-xl lg:px-12 lg:py-8">
            <img src={logo} alt="FAMAC" className="h-auto w-full max-w-52" />
          </div>
          <p className="text-center text-sm font-medium text-white/85">
            Assistência técnica inteligente
          </p>
        </div>

        {/* Linha luminosa presa à borda do próprio painel: as duas nunca se desencontram. */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 right-0 z-10 w-0.5 translate-x-1/2"
          style={{ backgroundColor: "#00967f", boxShadow: "0 0 12px 1px #00967f" }}
        />
      </div>

      <div className="relative flex flex-1 items-center justify-center overflow-hidden bg-background p-6">
        <NeuralNetworkPattern className="pointer-events-none absolute inset-0 h-full w-full" />

        <div className="relative z-20 w-full max-w-sm">
          <h1 className="text-2xl font-bold text-foreground">Entrar</h1>
          <p className="mt-1.5 text-sm text-muted-foreground">
            Acesso restrito a colaboradores FAMAC.
          </p>

          <form onSubmit={handleSubmit} className="mt-7 flex flex-col gap-4" noValidate>
            <div className="flex flex-col gap-1.5">
              <label htmlFor="email" className="text-xs font-semibold text-foreground/80">
                E-mail
              </label>
              <Input
                id="email"
                type="email"
                required
                autoComplete="username"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="nome@famac.ind.br"
                className="h-10 bg-card"
              />
            </div>

            <div className="flex flex-col gap-1.5">
              <label htmlFor="senha" className="text-xs font-semibold text-foreground/80">
                Senha
              </label>
              <Input
                id="senha"
                type="password"
                required
                autoComplete="current-password"
                value={senha}
                onChange={(e) => setSenha(e.target.value)}
                className="h-10 bg-card"
              />
            </div>

            {erro && (
              <div
                role="alert"
                className="flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300"
              >
                <TriangleAlert className="size-3.5 shrink-0" />
                {erro}
              </div>
            )}

            <Button type="submit" disabled={carregando} className="mt-2 h-10 w-full text-sm font-semibold">
              {carregando ? "Entrando..." : "Entrar"}
            </Button>
          </form>
        </div>
      </div>
    </div>
  )
}
