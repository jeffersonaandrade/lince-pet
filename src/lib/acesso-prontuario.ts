/** Somente atendimentos ainda abertos concedem acesso ao histórico completo. */
export const STATUS_ATENDIMENTO_ATIVO = ['pendente', 'confirmado', 'agendado', 'marcado', 'em andamento', 'em_andamento']

export function atendimentoAtivo(status?: string | null) {
  return STATUS_ATENDIMENTO_ATIVO.includes(status?.toLowerCase().trim() ?? '')
}

export function acessoPorEncaminhamento(e: {
  status: string
  destinoTipo: string
  compartilharProntuario?: boolean
  agendamentoDestino?: { status: string; endedAt?: Date | null } | null
}) {
  return e.status === 'aceito' &&
    (e.destinoTipo !== 'prestador' || e.compartilharProntuario === true) &&
    Boolean(e.agendamentoDestino && !e.agendamentoDestino.endedAt && atendimentoAtivo(e.agendamentoDestino.status))
}
