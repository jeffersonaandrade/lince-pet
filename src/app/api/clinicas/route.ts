import type { Prisma } from '@/generated/prisma/client'
import { prisma } from '@/server/db'
import { ApiRequest, ok, route } from '@/server/http'
import {
  clinicaPublica,
  especialidadesPorEntidade,
  mediaAvaliacoes,
  usuarioPublico,
} from '@/server/services/clinicas'

export const GET = route(async (req) => {
  const request = await ApiRequest.from(req)
  const [search, cidade, estado, plano] = ['search', 'cidade', 'estado', 'plano'].map((campo) => request.text(campo))
  const AND: Prisma.ClinicaWhereInput[] = []

  const like = (valor: string) => ({ contains: valor, mode: 'insensitive' as const })
  if (search) AND.push({ OR: [{ nomeClinica: like(search) }, { descricao: like(search) }] })
  if (cidade) AND.push({ cidade: like(cidade) })
  if (estado) AND.push({ estado })
  if (plano) AND.push({ clinicaPlanos: { some: { plano: { name: like(plano) } } } })

  const clinicas = await prisma.clinica.findMany({
    where: { AND, user: { is: { isTestAccount: false } } },
    include: {
      user: true,
      clinicaPlanos: { include: { plano: true } },
      avaliacoes: { where: { estrelasClinica: { not: null } } },
    },
  })
  const especialidades = await especialidadesPorEntidade(
    clinicas.map((c) => c.id),
    'clinica'
  )

  return ok(
    clinicas.map(({ user, clinicaPlanos, avaliacoes, ...clinica }) => {
      const { rating, totalReviews } = mediaAvaliacoes(avaliacoes.map((a) => a.estrelasClinica))
      return {
        ...clinicaPublica(clinica),
        user: usuarioPublico(user),
        especialidades: especialidades.get(clinica.id) ?? [],
        planos: clinicaPlanos.map((cp) => ({
          ...cp.plano,
          categoriasAceitas: cp.categoriasAceitas?.trim() || null,
        })),
        avaliacoes,
        rating: rating || 0.0,
        totalReviews,
      }
    })
  )
})
