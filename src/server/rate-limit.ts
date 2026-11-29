import 'server-only'
import { createHmac } from 'node:crypto'
import { isIP } from 'node:net'
import type { NextRequest } from 'next/server'
import { HttpError } from './http'
import { prisma } from './db'
import { requiredEnv } from './env'

export type Limite = { nome: string; max: number; janelaMs: number }
export const LIMITES = {
  login: { nome: 'login', max: 10, janelaMs: 15 * 60_000 },
  senha: { nome: 'senha', max: 5, janelaMs: 15 * 60_000 },
  cadastro: { nome: 'cadastro', max: 10, janelaMs: 60 * 60_000 },
} satisfies Record<string, Limite>

export function ipDaRequisicao(req: NextRequest) {
  // No ingresso público do Render, Cloudflare valida este cabeçalho.
  // Não usar o primeiro XFF fornecido pelo cliente. Tráfego privado exige proxy confiável próprio.
  if (process.env.RENDER === 'true') {
    const ip = req.headers.get('cf-connecting-ip')?.trim()
    return ip && isIP(ip) ? ip : 'desconhecido'
  }
  // Só confiar na cadeia encaminhada pela infraestrutura. O número de proxies é configurável.
  const cadeia = (req.headers.get('x-forwarded-for') || '').split(',').map(s => s.trim())
  const saltos = Number(process.env.RATE_LIMIT_PROXY_HOPS || '1')
  const ip = Number.isInteger(saltos) && saltos >= 1 ? cadeia[cadeia.length - saltos] : undefined
  return ip && isIP(ip) ? ip : 'desconhecido'
}

async function consumir(limite: Limite, tipo: string, identificador: string) {
  const digest = createHmac('sha256', requiredEnv('APP_KEY')).update(tipo + ':' + identificador).digest('hex')
  const chave = limite.nome + ':' + digest
  try {
    // Uma única escrita atômica: funciona entre processos e sobrevive a reinícios.
    const [r] = await prisma.$queryRaw<{ total: number; retry_after: number }[]>`
      INSERT INTO public.limites_tentativas (chave, total, expira_em)
      VALUES (${chave}, 1, CURRENT_TIMESTAMP + (${limite.janelaMs}::double precision * interval '1 millisecond'))
      ON CONFLICT (chave) DO UPDATE SET
        total = CASE WHEN limites_tentativas.expira_em <= CURRENT_TIMESTAMP THEN 1
          ELSE LEAST(limites_tentativas.total + 1, ${limite.max + 1}) END,
        expira_em = CASE WHEN limites_tentativas.expira_em <= CURRENT_TIMESTAMP
          THEN CURRENT_TIMESTAMP + (${limite.janelaMs}::double precision * interval '1 millisecond')
          ELSE limites_tentativas.expira_em END
      RETURNING total, GREATEST(1, CEIL(EXTRACT(EPOCH FROM (expira_em - CURRENT_TIMESTAMP))))::int AS retry_after
    `
    if (!r) throw new Error('Contador indisponível')
    if (r.total > limite.max) throw new HttpError(429, { message: 'Muitas tentativas. Tente novamente em alguns minutos.', retryAfter: r.retry_after })
  } catch (e) {
    if (e instanceof HttpError) throw e
    console.error('[rate-limit] Contador indisponível')
    throw new HttpError(503, { message: 'Autenticação temporariamente indisponível. Tente novamente em instantes.' })
  }
}

export async function limitarTentativas(req: NextRequest, limite: Limite) {
  await consumir(limite, 'ip', ipDaRequisicao(req))
}

export async function limitarConta(limite: Limite, identificador: string) {
  await consumir(limite, 'conta', identificador.trim().toLowerCase())
}

/** Limpeza limitada, chamada pelo cron existente; nunca remove janelas válidas. */
export async function limparLimitesVencidos() {
  return prisma.$executeRaw`DELETE FROM public.limites_tentativas
    WHERE chave IN (SELECT chave FROM public.limites_tentativas WHERE expira_em < CURRENT_TIMESTAMP ORDER BY expira_em LIMIT 1000)`
}
