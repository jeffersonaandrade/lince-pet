import { describe, it, expect, beforeEach, vi } from 'vitest'
import { NextRequest } from 'next/server'
const db = vi.hoisted(() => ({ $queryRaw: vi.fn(), $executeRaw: vi.fn() }))
vi.mock('@/server/db', () => ({ prisma: db }))
import { limitarTentativas, limitarConta, ipDaRequisicao, type Limite } from '@/server/rate-limit'
const LIMITE: Limite = { nome: 'teste', max: 3, janelaMs: 60_000 }
const req = (ip: string) => new NextRequest('http://x/api/auth/login', { headers: { 'x-forwarded-for': ip } })
beforeEach(() => { vi.resetAllMocks(); process.env.APP_KEY = 'test-key-only'; delete process.env.RATE_LIMIT_PROXY_HOPS; delete process.env.RENDER })
describe('contador compartilhado', () => {
  it('usa UPSERT atômico e não grava o IP em claro', async () => {
    db.$queryRaw.mockResolvedValue([{ total: 3, retry_after: 60 }])
    await limitarTentativas(req('1.1.1.1'), LIMITE)
    const [sql, ...params] = db.$queryRaw.mock.calls[0]
    expect(sql.join('?')).toContain('ON CONFLICT')
    expect(sql.join('?')).toContain('CURRENT_TIMESTAMP')
    expect(params[0]).toMatch(/^teste:[a-f0-9]{64}$/)
    expect(params).not.toContain('1.1.1.1')
  })
  it('retorna 429 ao exceder o limite e informa a janela restante', async () => {
    db.$queryRaw.mockResolvedValue([{ total: 4, retry_after: 17 }])
    await expect(limitarTentativas(req('1.1.1.1'), LIMITE)).rejects.toMatchObject({ status: 429, body: { retryAfter: 17 } })
  })
  it('falha fechada se o banco estiver indisponível', async () => {
    db.$queryRaw.mockRejectedValue(new Error('offline'))
    await expect(limitarTentativas(req('1.1.1.1'), LIMITE)).rejects.toMatchObject({ status: 503 })
  })
  it('normaliza a conta e mantém seu contador separado do IP', async () => {
    db.$queryRaw.mockResolvedValue([{ total: 1, retry_after: 60 }])
    await limitarConta(LIMITE, ' User@Example.invalid ')
    await limitarConta(LIMITE, 'user@example.invalid')
    await limitarTentativas(req('1.1.1.1'), LIMITE)
    expect(db.$queryRaw.mock.calls[0][1]).toBe(db.$queryRaw.mock.calls[1][1])
    expect(db.$queryRaw.mock.calls[0][1]).not.toBe(db.$queryRaw.mock.calls[2][1])
  })
  it('não confia no prefixo forjado do XFF; permite configurar a cadeia', () => {
    expect(ipDaRequisicao(req('fake, 203.0.113.4'))).toBe('203.0.113.4')
    process.env.RATE_LIMIT_PROXY_HOPS = '2'
    expect(ipDaRequisicao(req('fake, 203.0.113.4, 10.0.0.1'))).toBe('203.0.113.4')
    expect(ipDaRequisicao(req('fake'))).toBe('desconhecido')
  })
  it('no Render usa o IP validado pelo ingresso público, sem confiar no XFF', () => {
    process.env.RENDER = 'true'
    const r = new NextRequest('https://app.test/api/auth/login', { headers: { 'cf-connecting-ip': '203.0.113.8', 'x-forwarded-for': '198.51.100.99, 10.0.0.1' } })
    expect(ipDaRequisicao(r)).toBe('203.0.113.8')
    expect(ipDaRequisicao(req('198.51.100.99'))).toBe('desconhecido')
  })
})
