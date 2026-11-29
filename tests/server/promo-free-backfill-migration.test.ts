import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'

const sql = readFileSync(
  new URL('../../prisma/migrations/20261129160000_converter_free_campanha_para_trial/migration.sql', import.meta.url),
  'utf8',
)

describe('migration de conversao do Free da campanha', () => {
  it('considera somente contas criadas na janela de Brasilia e os perfis com plano Free', () => {
    expect(sql).toContain("TIMESTAMP '2026-11-27 03:00:00'")
    expect(sql).toContain("TIMESTAMP '2026-11-30 03:00:00'")
    expect(sql).toContain("v.subscription_plan_code = 'free'")
    expect(sql).toContain("pr.subscription_plan_code = 'free'")
    expect(sql).toContain("u.is_test_account = false")
    expect(sql).toContain("p.code = 'vet_pro'")
    expect(sql).toContain("p.code = 'pro'")
  })

  it('cria trial local de 90 dias sem vincular recorrencia Asaas', () => {
    expect(sql).toContain("interval '90 days'")
    expect(sql).toContain("'active'")
    expect(sql).toContain('current_period_start, current_period_end, trial_end')
    expect(sql).not.toMatch(/asaas_subscription_id\s*,/i)
    expect(sql).toContain('s.asaas_subscription_id IS NOT NULL OR s.trial_end IS NOT NULL')
  })
})
