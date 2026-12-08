import { ApiRequest, HttpError, ok, route } from '@/server/http'
import { requireUser } from '@/server/auth/session'
import { prisma } from '@/server/db'
import type { NextRequest } from 'next/server'

async function pedidoDoProfissional(req: NextRequest, id: string) {
  const request = await ApiRequest.from(req)
  const user = await requireUser(request, ['prestador'])
  const pedido = await prisma.agendamento.findFirst({
    where: { id, prestador: { userId: user.id } },
    select: { id: true, prestadorId: true, status: true },
  })
  if (!pedido || !pedido.prestadorId) throw new HttpError(404, { message: 'Atendimento não encontrado.' })
  return { request, pedido }
}

export const GET = route<{ id: string }>(async (req, { id }) => {
  await pedidoDoProfissional(req, id)
  const rows = await prisma.$queryRaw<{ texto: string }[]>`
    SELECT texto FROM anotacoes_prestador WHERE agendamento_id = ${id} LIMIT 1
  `
  return ok({ texto: rows[0]?.texto ?? '' })
})

export const PUT = route<{ id: string }>(async (req, { id }) => {
  const { request, pedido } = await pedidoDoProfissional(req, id)
  if (!['em andamento', 'realizado'].includes(pedido.status))
    throw new HttpError(409, { message: 'Inicie o atendimento antes de registrar a anotação.' })
  const texto = request.body.texto
  if (typeof texto !== 'string' || !texto.trim() || texto.trim().length > 5000)
    throw new HttpError(422, { message: 'A anotação deve ter entre 1 e 5000 caracteres.' })
  await prisma.$executeRaw`
    INSERT INTO anotacoes_prestador (agendamento_id, prestador_id, texto)
    VALUES (${id}, ${pedido.prestadorId}, ${texto.trim()})
    ON CONFLICT (agendamento_id) DO UPDATE SET texto = EXCLUDED.texto, updated_at = CURRENT_TIMESTAMP
  `
  return ok({ texto: texto.trim() })
})
