import type { StatusAssinatura, StatusLabel } from "@/services/assinaturas/assinaturas";
import { LinkPagamento } from './LinkPagamento';
import { DecidirContinuacaoTrial } from './DecidirContinuacaoTrial';

const SELO: Record<StatusLabel, { texto: string; classe: string }> = {
  ativa: { texto: "Ativa", classe: "bg-emerald-100 text-emerald-800" },
  pendente: { texto: "Pagamento pendente", classe: "bg-amber-100 text-amber-800" },
  inadimplente: { texto: "Inadimplente", classe: "bg-red-100 text-red-800" },
  cancelada: { texto: "Cancelada", classe: "bg-slate-200 text-slate-700" },
  cancelamento_pendente: { texto: "Cancelamento em confirmação", classe: "bg-amber-100 text-amber-800" },
};

/** Selo do status da assinatura (reflexo do Asaas) e atalho para pagar a fatura em aberto. */
export function StatusAssinaturaAviso({ status }: { status: StatusAssinatura }) {
  const podePagar = !status.cancelamentoPendente && Boolean(status.checkoutUrl || status.pendingPlanId || ['pending', 'past_due'].includes(status.subscription?.status || ''));
  if (!status.statusLabel && !status.cancelamentoPendente && !podePagar) return null;
  const selo = SELO[status.cancelamentoPendente ? "cancelamento_pendente" : status.statusLabel || 'pendente'];
  const fimTeste = status.emTeste && status.trialEnd ? new Date(status.trialEnd).toLocaleDateString("pt-BR") : null;

  return (
    <div className="mb-6 flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 text-left">
      <div className="flex flex-col gap-1">
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium text-slate-600">Assinatura</span>
          <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${selo.classe}`}>{selo.texto}</span>
        </div>
        {fimTeste && status.subscription?.asaasSubscriptionId === null ? (
          <p className="text-sm text-slate-600">Trial gratuito até {fimTeste}. Você decide no último dia se quer continuar; sem confirmação, o plano volta ao Free e não será criada cobrança recorrente.</p>
        ) : fimTeste ? (
          <p className="text-sm text-slate-600">Trial gratuito até {fimTeste}. Esta assinatura já está vinculada ao Asaas; cancele antes do vencimento se não quiser continuar.</p>
        ) : null}
        {!status.cancelamentoPendente && status.statusLabel === "inadimplente" ? (
          <p className="text-sm text-red-700">A fatura venceu e os recursos do plano foram suspensos. Pague para reativar.</p>
        ) : null}
        {!status.cancelamentoPendente && status.pendingPlanId ? (
          <p className="text-sm text-amber-700">Há uma troca de plano aguardando pagamento.</p>
        ) : null}
        {status.cancelamentoPendente ? (
          <p role="status" className="text-sm text-amber-800">Há um cancelamento aguardando confirmação. A assinatura solicitada ainda pode estar ativa; tentaremos novamente automaticamente.</p>
        ) : null}
      </div>
      <DecidirContinuacaoTrial status={status} />
      {podePagar ? <LinkPagamento /> : null}
    </div>
  );
}
