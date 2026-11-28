import { describe, it, expect } from 'vitest'
import { acessoPorEncaminhamento } from '@/lib/acesso-prontuario'
const ativo = { status: 'aceito', destinoTipo: 'prestador', compartilharProntuario: true, agendamentoDestino: { status: 'confirmado', endedAt: null } }
describe('acesso clínico temporário', () => {
  it('exige autorização explícita para prestador', () => {
    expect(acessoPorEncaminhamento(ativo)).toBe(true)
    expect(acessoPorEncaminhamento({ ...ativo, compartilharProntuario: false })).toBe(false)
    expect(acessoPorEncaminhamento({ ...ativo, compartilharProntuario: undefined })).toBe(false)
  })
  it.each(['enviado', 'recusado'])('recusa encaminhamento %s mesmo com agendamento', status => {
    expect(acessoPorEncaminhamento({ ...ativo, status })).toBe(false)
  })
  it('aceite sozinho não libera; ausência de agendamento bloqueia', () => {
    expect(acessoPorEncaminhamento({ ...ativo, agendamentoDestino: null })).toBe(false)
  })
  it.each(['realizado', 'cancelado', 'cancelada', 'concluido', 'desconhecido'])('revoga no atendimento %s', status => {
    expect(acessoPorEncaminhamento({ ...ativo, agendamentoDestino: { status, endedAt: null } })).toBe(false)
  })
  it('endedAt encerra mesmo com status desatualizado', () => {
    expect(acessoPorEncaminhamento({ ...ativo, agendamentoDestino: { status: 'confirmado', endedAt: new Date() } })).toBe(false)
  })
  it.each(['clinica', 'veterinario'])('%s compartilha automaticamente, apenas com aceite e vínculo ativo', destinoTipo => {
    expect(acessoPorEncaminhamento({ ...ativo, destinoTipo, compartilharProntuario: false })).toBe(true)
    expect(acessoPorEncaminhamento({ ...ativo, destinoTipo, status: 'enviado' })).toBe(false)
  })
})
