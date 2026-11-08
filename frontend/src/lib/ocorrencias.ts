import type { Desfecho, Motor, StatusOcorrencia } from "@/lib/api"

export const desfechoLabels: Record<Desfecho, string> = {
  devolucao: "Devolução",
  reembolso: "Reembolso",
  conserto_interno: "Conserto Interno",
  encaminhado_fabricante: "Encaminhado ao Fabricante",
  cortesia: "Cortesia",
  outro: "Outro",
}

export const statusConfig: Record<
  StatusOcorrencia,
  { label: string; badge: string; dot: string; chip: string }
> = {
  aberta: {
    label: "Aberta",
    badge:
      "border-amber-500 bg-amber-100 text-amber-800 dark:border-amber-500/30 dark:bg-amber-500/15 dark:text-amber-300",
    dot: "bg-amber-500 dark:bg-amber-400",
    chip: "bg-amber-100 text-amber-800 dark:bg-amber-500/15 dark:text-amber-300",
  },
  em_analise: {
    label: "Em análise",
    badge:
      "border-blue-500 bg-blue-100 text-blue-800 dark:border-blue-500/30 dark:bg-blue-500/15 dark:text-blue-300",
    dot: "bg-blue-500 dark:bg-blue-400",
    chip: "bg-blue-100 text-blue-800 dark:bg-blue-500/15 dark:text-blue-300",
  },
  aguardando_info: {
    label: "Aguardando info",
    badge:
      "border-violet-500 bg-violet-100 text-violet-800 dark:border-violet-500/30 dark:bg-violet-500/15 dark:text-violet-300",
    dot: "bg-violet-500 dark:bg-violet-400",
    chip: "bg-violet-100 text-violet-800 dark:bg-violet-500/15 dark:text-violet-300",
  },
  concluida: {
    label: "Concluída",
    badge:
      "border-emerald-500 bg-emerald-100 text-emerald-800 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-300",
    dot: "bg-emerald-500 dark:bg-emerald-400",
    chip: "bg-emerald-100 text-emerald-800 dark:bg-emerald-500/15 dark:text-emerald-300",
  },
}

// O backend grava datetime.utcnow() e serializa sem fuso; sem o "Z" o JS
// interpretaria a data como horário local.
export function parseDataUtc(iso: string): Date {
  return new Date(/(Z|[+-]\d{2}:?\d{2})$/.test(iso) ? iso : `${iso}Z`)
}

export function formatarData(iso: string): string {
  return parseDataUtc(iso).toLocaleDateString("pt-BR")
}

export function codigoOcorrencia(id: number): string {
  return `OC-${String(id).padStart(4, "0")}`
}

// "OC-0004 · RAT 12345" quando a ocorrência tem número de RAT; senão só o código.
export function codigoComRat(o: { id: number; numero_rat: string | null }): string {
  const codigo = codigoOcorrencia(o.id)
  return o.numero_rat ? `${codigo} · RAT ${o.numero_rat}` : codigo
}

// Motores novos são identificados por código da bomba + OP; os antigos podem
// ter só modelo/série. Todos esses campos podem ser null.
// Principal: código da bomba (ou modelo, nos antigos). Secundário: "OP 123456"
// ou, sem OP, a série. Nunca repete o texto principal.
export function tituloMotor(m: Motor): string {
  return m.codigo_produto_famac || m.modelo || m.numero_serie || "Motobomba sem identificação"
}

export function subtituloMotor(m: Motor): string {
  if (m.numero_op) return `OP ${m.numero_op}`
  if (m.numero_serie && m.numero_serie !== tituloMotor(m)) return m.numero_serie
  return "—"
}

// Selo de garantia (Histórico e tela do laudo).
export const garantiaClasse = {
  procedente:
    "border-emerald-500 bg-emerald-100 text-emerald-800 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-300",
  improcedente:
    "border-red-400 bg-red-50 text-red-800 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300",
}
