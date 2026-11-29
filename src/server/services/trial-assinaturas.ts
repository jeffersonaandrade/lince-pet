import 'server-only'
import { DateTime } from 'luxon'
import { Prisma } from '@/generated/prisma/client'
import { prisma } from '@/server/db'
import { creating, updating } from '@/server/lucid'
import { PLANO_PADRAO, assinanteDaAssinatura, assinaturasDo, bloquearAssinante, definirPlano } from './assinante'
import { avisarUsuario, type Aviso } from './aviso-usuario'

const FUSO = 'America/Sao_Paulo'
const DIAS_AVISO = new Set([15, 7, 1, 0])
const duplicado = (e: unknown) => e instanceof Prisma.PrismaClientKnownRequestError && e.code === 'P2002'

function dataPt(date: Date) {
  return DateTime.fromJSDate(date).setZone(FUSO).toFormat('dd/MM/yyyy')
}

/** Avisos idempotentes de 15, 7, 1 e 0 dias; trials sem aceite expiram em Free. */
export async function processarTrialsAssinatura(agora = DateTime.now().setZone(FUSO)) {
  const resumo = { avaliadas: 0, avisos: 0, expiradas: 0, falhas: 0 }
  const ate = agora.plus({ days: 16 }).toJSDate()
  const trials = await prisma.subscription.findMany({
    where: { status: 'active', trialEnd: { not: null, lte: ate }, asaasSubscriptionId: null },
    include: {
      veterinario: { select: { user: { select: { id: true, email: true, nome: true, notificarEmail: true } } } },
      clinica: { select: { user: { select: { id: true, email: true, nome: true, notificarEmail: true } } } },
      prestador: { select: { user: { select: { id: true, email: true, nome: true, notificarEmail: true } } } },
    },
  })

  for (const trial of trials) {
    resumo.avaliadas++
    const trialEnd = trial.trialEnd!
    const fimLocal = DateTime.fromJSDate(trialEnd).setZone(FUSO)
    const diasRestantes = Math.floor(fimLocal.startOf('day').diff(agora.startOf('day'), 'days').days)
    const dono = assinanteDaAssinatura(trial)
    const user = trial.veterinario?.user ?? trial.clinica?.user ?? trial.prestador?.user
    if (!dono || !user) continue

    const optou = await prisma.subscription.findFirst({
      where: { ...assinaturasDo(dono), id: { not: trial.id }, asaasSubscriptionId: { not: null }, status: { in: ['pending', 'active', 'past_due', 'cancel_pending'] } },
      select: { id: true },
    })
    if (!optou && (DIAS_AVISO.has(diasRestantes) || diasRestantes < 0)) {
      const diasChave = diasRestantes < 0 ? -1 : diasRestantes
      const titulo = diasRestantes < 0
        ? 'Seu trial terminou; seu plano voltou ao Free'
        : diasRestantes === 0 ? 'Hoje termina seu trial Pro'
          : `Seu trial Pro termina em ${diasRestantes} ${diasRestantes === 1 ? 'dia' : 'dias'}`
      const mensagem = diasRestantes < 0
        ? 'Como você não confirmou a continuidade do Pro no último dia do trial, o acesso voltou ao plano Free. Nenhuma assinatura recorrente foi criada no Asaas.'
        : diasRestantes === 0
          ? `Hoje, ${dataPt(trialEnd)}, é o último dia do seu trial Pro. Se quiser continuar, confirme no painel até 23:59 (horário de Brasília). Sem essa confirmação, seu plano volta ao Free e nenhuma cobrança recorrente será criada.`
          : `Seu trial Pro termina em ${dataPt(trialEnd)}. Você poderá decidir no último dia se quer continuar. Sem confirmação, seu plano volta ao Free e nenhuma cobrança recorrente será criada.`
      const aviso: Aviso = {
        tipo: `TRIAL_PRO_FIM_${diasChave}`,
        titulo,
        mensagem,
        actionData: { subscriptionId: trial.id, daysBefore: diasChave },
        detalhes: [['Fim do trial', dataPt(trialEnd)], ['Decisão', 'Disponível no último dia do trial']],
      }

      try {
        await prisma.$transaction(async tx => {
          await tx.subscriptionTrialReminder.create({ data: { subscriptionId: trial.id, daysBefore: diasChave } })
          await tx.notification.create({ data: creating({
            userId: user.id, type: aviso.tipo, title: aviso.titulo, message: aviso.mensagem,
            isRead: 0, actionData: aviso.actionData as Prisma.InputJsonValue,
          }) })
        })
        await avisarUsuario(user, aviso, { notificarNoApp: false })
        resumo.avisos++
      } catch (error) {
        if (!duplicado(error)) {
          resumo.falhas++
          console.error(`[Trial] Falha ao avisar assinatura ${trial.id}:`, error)
        }
      }
    }

    if (trialEnd <= agora.toJSDate()) {
      try {
        await prisma.$transaction(async tx => {
          await bloquearAssinante(tx, dono)
          const atual = await tx.subscription.findFirst({ where: { id: trial.id, status: 'active', trialEnd: { lte: agora.toJSDate() }, asaasSubscriptionId: null } })
          if (!atual) return
          await tx.subscription.update({ where: { id: atual.id }, data: updating({ status: 'expired', canceledAt: agora.toJSDate() }) })
          const outraAtiva = await tx.subscription.count({ where: { ...assinaturasDo(dono), status: 'active', id: { not: atual.id }, asaasSubscriptionId: { not: null } } })
          if (outraAtiva === 0) await definirPlano(tx, dono, PLANO_PADRAO[dono.tipo], false)
        })
        resumo.expiradas++
      } catch (error) {
        resumo.falhas++
        console.error(`[Trial] Falha ao expirar assinatura ${trial.id}:`, error)
      }
    }
  }

  return resumo
}
