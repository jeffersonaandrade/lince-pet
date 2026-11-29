import { beforeEach, describe, expect, it, vi } from 'vitest'
import { DateTime } from 'luxon'

const db = vi.hoisted(() => {
  const m = {
    $executeRaw: vi.fn(),
    $transaction: vi.fn(),
    subscription: { findMany: vi.fn(), findFirst: vi.fn(), update: vi.fn(), count: vi.fn() },
    subscriptionTrialReminder: { create: vi.fn() },
    notification: { create: vi.fn() },
    veterinario: { update: vi.fn() },
    clinica: { update: vi.fn() },
    prestador: { update: vi.fn() },
  }
  m.$transaction.mockImplementation((fn: (tx: typeof m) => unknown) => fn(m))
  return m
})
vi.mock('@/server/db', () => ({ prisma: db }))
const avisa = vi.hoisted(() => ({ avisarUsuario: vi.fn() }))
vi.mock('@/server/services/aviso-usuario', async original => ({ ...await original<typeof import('@/server/services/aviso-usuario')>(), ...avisa }))

import { processarTrialsAssinatura } from '@/server/services/trial-assinaturas'

const end = new Date('2027-02-28T02:59:59.999Z') // 27/02/2027 23:59:59.999 em Brasília
const trial = {
  id: 'trial-1', veterinarioId: 'vet-1', clinicaId: null, prestadorId: null,
  status: 'active', trialEnd: end, asaasSubscriptionId: null,
  veterinario: { user: { id: 'user-1', email: 'vet@example.com', nome: 'Ana', notificarEmail: 1 } },
  clinica: null,
  prestador: null,
}

beforeEach(() => {
  vi.clearAllMocks()
  db.$transaction.mockImplementation((fn: (tx: typeof db) => unknown) => fn(db))
  db.subscription.findMany.mockResolvedValue([trial])
  db.subscription.findFirst.mockResolvedValue(null)
  db.subscription.count.mockResolvedValue(0)
  avisa.avisarUsuario.mockResolvedValue(undefined)
})

describe('avisos e encerramento do trial promocional', () => {
  it.each([
    ['2027-02-12T12:00:00-03:00', 15],
    ['2027-02-20T12:00:00-03:00', 7],
    ['2027-02-26T12:00:00-03:00', 1],
    ['2027-02-27T12:00:00-03:00', 0],
  ])('envia aviso idempotente com %s dias de antecedência', async (agora, dias) => {
    const result = await processarTrialsAssinatura(DateTime.fromISO(agora as string))
    expect(result.avisos).toBe(1)
    expect(db.subscriptionTrialReminder.create).toHaveBeenCalledWith({ data: { subscriptionId: 'trial-1', daysBefore: dias } })
    expect(db.notification.create).toHaveBeenCalledTimes(1)
    expect(avisa.avisarUsuario).toHaveBeenCalledWith(trial.veterinario.user, expect.objectContaining({ tipo: `TRIAL_PRO_FIM_${dias}` }), { notificarNoApp: false })
  })

  it('não envia lembrete se a cliente já confirmou a continuidade', async () => {
    db.subscription.findFirst.mockResolvedValue({ id: 'paid-1' })
    const agora = new Date('2027-02-20T12:00:00-03:00')
    const result = await processarTrialsAssinatura(DateTime.fromJSDate(agora))
    expect(result.avisos).toBe(0)
    expect(db.subscriptionTrialReminder.create).not.toHaveBeenCalled()
  })

  it('no dia seguinte, sem opt-in, encerra o trial e volta ao plano Free', async () => {
    db.subscription.findFirst.mockResolvedValueOnce(null).mockResolvedValueOnce(trial)
    db.subscription.count.mockResolvedValue(0)
    const result = await processarTrialsAssinatura(DateTime.fromISO('2027-02-28T12:00:00-03:00'))
    expect(result.expiradas).toBe(1)
    expect(db.subscription.update).toHaveBeenCalledWith(expect.objectContaining({ where: { id: 'trial-1' }, data: expect.objectContaining({ status: 'expired' }) }))
    expect(db.veterinario.update).toHaveBeenCalledWith(expect.objectContaining({ where: { id: 'vet-1' }, data: expect.objectContaining({ subscriptionPlanCode: 'free' }) }))
  })
})
