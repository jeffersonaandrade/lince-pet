import { codigoPlanoIndividual, limitePlanoIndividual } from '@/lib/freemium'
import { usoAtualVeterinario } from '@/server/services/cotas-veterinario'
import { prisma } from '@/server/db'
import { ApiRequest, forbidden, ok, route } from '@/server/http'
import { requireUser } from '@/server/auth/session'
import { AsaasService, getPendingInvoiceUrl, respostaDoAsaas } from '@/server/services/asaas'
import { assinanteDe, assinaturasDo } from '@/server/services/assinante'
import { statusLabel } from '@/server/services/assinatura-regras'
import { usoMensalPrestador } from '@/server/services/cotas-prestador'
import { urlFaturaAsaas } from '@/lib/pagamento-navegacao'
import { diasTesteDisponiveis } from '@/server/services/assinaturas'

export const GET = route(async (req) => {
  const request = await ApiRequest.from(req)
  const user = await requireUser(request, ['veterinario', 'clinica', 'prestador'])
  const assinante = assinanteDe(user)
  if (!assinante) return forbidden({ message: 'Apenas veterinários, clínicas e profissionais podem ver status' })

  const [currentPlan, subs, cancelamento] = await Promise.all([
    prisma.subscriptionPlan.findUnique({ where: { code: assinante.tipo === 'clinica' ? assinante.planoAtual || assinante.planoPadrao : codigoPlanoIndividual(assinante.planoAtual) } }),
    prisma.subscription.findMany({ where: assinaturasDo(assinante), orderBy: { createdAt: 'desc' }, take: 10 }),
    prisma.asaasCancelamento.findFirst({ where: { concluidoEm: null, subscription: assinaturasDo(assinante) }, orderBy: { motivo: 'desc' }, select: { motivo: true, solicitadoEm: true } }),
  ])

  const vigente = subs.find((s) => s.status === 'active' || s.status === 'past_due')
  const pendente = subs.find((s) => s.status === 'pending')
  const subscription = vigente ?? pendente ?? subs[0] ?? null
  const diasTeste = await diasTesteDisponiveis(assinante, currentPlan?.trialDays ?? (assinante.tipo === 'clinica' ? 14 : 0))

  const emTeste = Boolean(vigente?.status === 'active' && vigente.trialEnd && vigente.trialEnd > new Date())
  const aPagar = pendente ?? (vigente?.status === 'past_due' || emTeste ? vigente : null)
  let checkoutUrl: string | null = null
  if (aPagar?.asaasSubscriptionId && !cancelamento && request.text('incluir_fatura') !== '0') {
    try {
      checkoutUrl = urlFaturaAsaas(await getPendingInvoiceUrl(new AsaasService(), aPagar.asaasSubscriptionId))
    } catch (e) {
      console.error('[Assinaturas.status] Falha ao buscar fatura em aberto:', respostaDoAsaas(e))
    }
  }

  return ok({
    acessoCortesia: Boolean(currentPlan && currentPlan.priceCents > 0 && !subs.some(s => ['active', 'pending', 'past_due', 'cancel_pending'].includes(s.status))),
    plan: currentPlan ? { ...currentPlan, monthlyAppointmentLimit: assinante.tipo === 'clinica' ? currentPlan.monthlyAppointmentLimit : limitePlanoIndividual(assinante.planoAtual, currentPlan.monthlyAppointmentLimit) } : null,
    usage: { used: assinante.tipo === 'prestador' ? await usoMensalPrestador(prisma, assinante.id) : assinante.tipo === 'veterinario' ? await usoAtualVeterinario(assinante.id) : assinante.usado, limit: assinante.tipo === 'clinica' ? currentPlan?.monthlyAppointmentLimit ?? null : currentPlan ? limitePlanoIndividual(assinante.planoAtual, currentPlan.monthlyAppointmentLimit) : null },
    subscription,
    statusLabel: statusLabel(subscription?.status),
    pendingPlanId: pendente && vigente ? pendente.planId : null,
    emTeste,
    trialEnd: emTeste ? vigente!.trialEnd : null,
    testeDisponivel: diasTeste > 0,
    diasTesteDisponiveis: diasTeste,
    checkoutUrl,
    cancelamentoPendente: Boolean(cancelamento),
    cancelamentoSolicitado: cancelamento?.motivo === 'usuario',
  })
})
