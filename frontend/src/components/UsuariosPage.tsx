import { useEffect, useState, type FormEvent, type ReactNode } from "react"
import { LoaderCircle, TriangleAlert, UserPlus } from "lucide-react"

import { Mensagem } from "@/components/Mensagem"
import { Badge } from "@/components/ui/badge"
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import {
  SENHA_MINIMO,
  alterarAtivoUsuario,
  criarUsuario,
  getUsuarios,
  mensagemDaApi,
  type PerfilUsuario,
  type Usuario,
} from "@/lib/api"
import { cn } from "@/lib/utils"

const rotuloClasse =
  "text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"

const perfilLabels: Record<PerfilUsuario, string> = {
  tecnico: "Técnico",
  analista: "Analista",
  admin: "Admin",
}

type PerfilNovo = "analista" | "admin"
const perfilItems: Record<PerfilNovo, string> = { analista: "Analista", admin: "Admin" }

type Carga = { estado: "carregando" } | { estado: "erro" } | { estado: "pronto"; usuarios: Usuario[] }

export function UsuariosPage({ usuarioAtualId }: { usuarioAtualId: number }) {
  const [carga, setCarga] = useState<Carga>({ estado: "carregando" })
  const [tentativa, setTentativa] = useState(0)
  const [aviso, setAviso] = useState<string | null>(null)
  const [alvo, setAlvo] = useState<Usuario | null>(null)
  const [alterando, setAlterando] = useState(false)
  const [erroAlteracao, setErroAlteracao] = useState<string | null>(null)

  useEffect(() => {
    let cancelado = false
    getUsuarios()
      .then((usuarios) => {
        if (!cancelado) setCarga({ estado: "pronto", usuarios })
      })
      .catch(() => {
        if (!cancelado) setCarga({ estado: "erro" })
      })
    return () => {
      cancelado = true
    }
  }, [tentativa])

  function recarregar() {
    setTentativa((t) => t + 1)
  }

  async function confirmarAlteracao() {
    if (!alvo || alterando) return
    setAlterando(true)
    setErroAlteracao(null)
    try {
      const atualizado = await alterarAtivoUsuario(alvo.id, !alvo.ativo)
      setCarga((c) =>
        c.estado === "pronto"
          ? { ...c, usuarios: c.usuarios.map((u) => (u.id === atualizado.id ? atualizado : u)) }
          : c
      )
      setAviso(`${atualizado.nome} ${atualizado.ativo ? "foi ativado" : "foi desativado"}.`)
      setAlvo(null)
    } catch (e) {
      setErroAlteracao(mensagemDaApi(e, "Não foi possível alterar o usuário."))
    } finally {
      setAlterando(false)
    }
  }

  const usuarios = carga.estado === "pronto" ? carga.usuarios : []

  return (
    <div className="mx-auto flex w-full max-w-400 flex-col gap-3.5 p-8">
      <header className="mb-2">
        <h1 className="text-xl leading-tight font-bold tracking-tight">Usuários</h1>
        <p className="mt-1 text-xs text-muted-foreground">
          Cadastro de analistas e administradores. Usuário desativado não consegue entrar.
        </p>
      </header>

      <NovoUsuario
        onCriado={(u) => {
          setAviso(`${u.nome} foi cadastrado.`)
          recarregar()
        }}
      />

      {aviso && <Mensagem tipo="info">{aviso}</Mensagem>}

      {carga.estado === "erro" && (
        <div
          role="alert"
          className="flex flex-wrap items-center gap-3 rounded-xl border border-red-400 bg-red-50 px-4 py-3 text-sm text-red-800 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300"
        >
          <TriangleAlert className="size-4 shrink-0 text-red-600 dark:text-red-400" />
          <span className="flex-1">Não foi possível carregar os usuários.</span>
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setCarga({ estado: "carregando" })
              recarregar()
            }}
          >
            Tentar novamente
          </Button>
        </div>
      )}

      <div className="overflow-hidden rounded-xl border bg-card">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              {["Nome", "E-mail", "Perfil", "Situação", ""].map((t, i) => (
                <TableHead
                  key={i}
                  className="h-9 px-4 first:pl-5 last:pr-5 text-[10px] font-semibold tracking-wider text-muted-foreground uppercase"
                >
                  {t}
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {carga.estado === "carregando" &&
              Array.from({ length: 3 }, (_, i) => (
                <TableRow key={i} className="hover:bg-transparent">
                  {Array.from({ length: 5 }, (_, j) => (
                    <TableCell key={j} className="px-4 py-3 first:pl-5 last:pr-5">
                      <Skeleton className="h-3.5 w-24" />
                    </TableCell>
                  ))}
                </TableRow>
              ))}

            {usuarios.map((u) => {
              const proprio = u.id === usuarioAtualId
              return (
                <TableRow key={u.id} className={cn(!u.ativo && "text-muted-foreground")}>
                  <TableCell className="px-4 py-3 first:pl-5 text-xs font-semibold">
                    {u.nome}
                    {proprio && <span className="ml-1.5 font-normal text-muted-foreground">(você)</span>}
                  </TableCell>
                  <TableCell className="px-4 py-3 font-mono text-[12px]">{u.email}</TableCell>
                  <TableCell className="px-4 py-3 text-[12.5px]">{perfilLabels[u.perfil]}</TableCell>
                  <TableCell className="px-4 py-3">
                    <Badge
                      variant="outline"
                      className={cn(
                        "h-4.5 px-2 text-[10.5px]",
                        u.ativo
                          ? "border-emerald-500 bg-emerald-100 text-emerald-800 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-300"
                          : "bg-muted text-muted-foreground"
                      )}
                    >
                      {u.ativo ? "Ativo" : "Desativado"}
                    </Badge>
                  </TableCell>
                  <TableCell className="px-4 py-3 last:pr-5 text-right">
                    {proprio ? (
                      <span className="text-[11px] text-muted-foreground">—</span>
                    ) : (
                      <Button
                        variant={u.ativo ? "outline" : "default"}
                        size="sm"
                        className="h-7 px-2.5 text-[11px]"
                        onClick={() => {
                          setErroAlteracao(null)
                          setAlvo(u)
                        }}
                      >
                        {u.ativo ? "Desativar" : "Ativar"}
                      </Button>
                    )}
                  </TableCell>
                </TableRow>
              )
            })}

            {carga.estado === "pronto" && usuarios.length === 0 && (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={5} className="py-10 text-center text-[13px] text-muted-foreground">
                  Nenhum usuário cadastrado.
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </div>

      <Dialog open={alvo !== null} onOpenChange={(a) => !a && !alterando && setAlvo(null)}>
        <DialogContent>
          {alvo && (
            <>
              <DialogHeader>
                <DialogTitle>{alvo.ativo ? "Desativar" : "Ativar"} {alvo.nome}?</DialogTitle>
                <DialogDescription>
                  {alvo.ativo
                    ? "O usuário perde o acesso na hora: não consegue entrar e a sessão aberta deixa de valer. Os registros dele continuam no sistema."
                    : "O usuário volta a conseguir entrar com a senha que já tinha."}
                </DialogDescription>
              </DialogHeader>
              {erroAlteracao && <Mensagem tipo="erro">{erroAlteracao}</Mensagem>}
              <DialogFooter>
                <Button variant="outline" disabled={alterando} onClick={() => setAlvo(null)}>
                  Cancelar
                </Button>
                <Button
                  variant={alvo.ativo ? "destructive" : "default"}
                  disabled={alterando}
                  onClick={confirmarAlteracao}
                  className="gap-1.5"
                >
                  {alterando && <LoaderCircle className="size-4 animate-spin" />}
                  {alvo.ativo ? "Desativar" : "Ativar"}
                </Button>
              </DialogFooter>
            </>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}

function NovoUsuario({ onCriado }: { onCriado: (u: Usuario) => void }) {
  const [nome, setNome] = useState("")
  const [email, setEmail] = useState("")
  const [perfil, setPerfil] = useState<PerfilNovo>("analista")
  const [senha, setSenha] = useState("")
  const [enviando, setEnviando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  const senhaCurta = senha.length > 0 && senha.length < SENHA_MINIMO
  const podeEnviar = nome.trim() !== "" && email.trim() !== "" && senha.length >= SENHA_MINIMO

  async function enviar(e: FormEvent) {
    e.preventDefault()
    if (!podeEnviar || enviando) return
    setEnviando(true)
    setErro(null)
    try {
      const criado = await criarUsuario({ nome: nome.trim(), email: email.trim(), senha, perfil })
      setNome("")
      setEmail("")
      setSenha("")
      setPerfil("analista")
      onCriado(criado)
    } catch (e) {
      setErro(mensagemDaApi(e, "Não foi possível cadastrar o usuário."))
    } finally {
      setEnviando(false)
    }
  }

  return (
    <form onSubmit={enviar} className="rounded-xl border bg-card px-5 py-4">
      <h2 className={rotuloClasse}>Novo usuário</h2>
      <div className="mt-3 grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Campo rotulo="Nome" htmlFor="u-nome">
          <Input
            id="u-nome"
            value={nome}
            onChange={(e) => setNome(e.target.value)}
            maxLength={120}
            autoComplete="off"
            className="h-8.5 bg-card text-[13px]"
          />
        </Campo>
        <Campo rotulo="E-mail" htmlFor="u-email">
          <Input
            id="u-email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            maxLength={120}
            autoComplete="off"
            placeholder="nome@famac.ind.br"
            className="h-8.5 bg-card text-[13px]"
          />
        </Campo>
        <Campo rotulo="Perfil" htmlFor="u-perfil">
          <Select
            value={perfil}
            items={perfilItems}
            onValueChange={(v) => setPerfil((v as PerfilNovo | null) ?? "analista")}
          >
            <SelectTrigger id="u-perfil" className="h-8.5 w-full bg-card text-[13px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent alignItemWithTrigger={false} align="start">
              {Object.entries(perfilItems).map(([valor, label]) => (
                <SelectItem key={valor} value={valor}>
                  {label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </Campo>
        <Campo rotulo="Senha inicial" htmlFor="u-senha">
          <Input
            id="u-senha"
            type="password"
            value={senha}
            onChange={(e) => setSenha(e.target.value)}
            autoComplete="new-password"
            aria-invalid={senhaCurta || undefined}
            className="h-8.5 bg-card text-[13px]"
          />
          <span
            className={cn("text-[10.5px]", senhaCurta ? "text-destructive" : "text-muted-foreground")}
          >
            Mínimo de {SENHA_MINIMO} caracteres.
          </span>
        </Campo>
      </div>

      {erro && (
        <Mensagem tipo="erro" className="mt-4">
          {erro}
        </Mensagem>
      )}

      <div className="mt-4 flex justify-end border-t pt-4">
        <Button type="submit" disabled={!podeEnviar || enviando} className="h-8.5 gap-2 px-3.5 text-xs font-semibold">
          {enviando ? <LoaderCircle className="size-4 animate-spin" /> : <UserPlus className="size-4" />}
          Cadastrar usuário
        </Button>
      </div>
    </form>
  )
}

function Campo({
  rotulo,
  htmlFor,
  children,
}: {
  rotulo: string
  htmlFor: string
  children: ReactNode
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={htmlFor} className={rotuloClasse}>
        {rotulo}
      </label>
      {children}
    </div>
  )
}
