"use client";

import { useState } from 'react';
import { AssinaturasService, type StatusAssinatura } from '@/services/assinaturas/assinaturas';
import { LinkPagamento } from './LinkPagamento';

const dataBrasilia = (date: Date) => new Intl.DateTimeFormat('en-CA', {
  timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit', day: '2-digit',
}).format(date);

export function DecidirContinuacaoTrial({ status }: { status: StatusAssinatura }) {
  const [aceito, setAceito] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [resposta, setResposta] = useState<string | null>(null);
  const [checkout, setCheckout] = useState(false);
  const trialEnd = status.trialEnd ? new Date(status.trialEnd) : null;
  const assinaturaTrial = status.subscription;
  const podeDecidir = Boolean(
    status.emTeste && trialEnd && assinaturaTrial && !assinaturaTrial.asaasSubscriptionId &&
    dataBrasilia(trialEnd) === dataBrasilia(new Date()) && status.plan?.priceCents,
  );

  if (!podeDecidir || !assinaturaTrial || !status.plan) return null;
  const trialSubscriptionId = assinaturaTrial.id;
  const trialPriceCents = status.plan.priceCents;

  async function confirmar() {
    if (!aceito || enviando) return;
    setEnviando(true);
    setErro(null);
    try {
      const resultado = await AssinaturasService().continuarTrial({
        subscriptionId: trialSubscriptionId,
        valorConfirmadoCentavos: trialPriceCents,
        aceite: true,
      });
      setCheckout(Boolean(resultado.checkoutUrl));
      setResposta(`Continuidade confirmada. O trial termina em ${trialEnd!.toLocaleDateString('pt-BR', { timeZone: 'America/Sao_Paulo' })}; a primeira fatura vence em ${new Date(`${resultado.primeiraFatura}T12:00:00`).toLocaleDateString('pt-BR', { timeZone: 'America/Sao_Paulo' })}.`);
    } catch {
      setErro('Não foi possível registrar sua escolha. Atualize a página e tente novamente.');
    } finally {
      setEnviando(false);
    }
  }

  return <div className="space-y-3 rounded-xl border border-orange-300 bg-orange-50 p-4">
    <h3 className="font-semibold text-slate-900">Hoje é o último dia do seu trial Pro</h3>
    <p className="text-sm text-slate-700">Se quiser continuar, confirme hoje a assinatura mensal de {(status.plan.priceCents / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })}. A primeira fatura vence após o fim do trial. Sem confirmação, seu plano volta ao Free e nenhuma assinatura recorrente será criada.</p>
    {resposta ? <p role="status" className="text-sm text-emerald-800">{resposta}</p> : <>
      <label className="flex items-start gap-2 text-sm font-medium text-slate-800">
        <input type="checkbox" checked={aceito} disabled={enviando} onChange={e => setAceito(e.target.checked)} className="mt-1" />
        Confirmo que quero continuar no Pro e autorizo a assinatura mensal pelo valor informado, com início após o trial.
      </label>
      {erro ? <p role="alert" className="text-sm text-red-700">{erro}</p> : null}
      <button type="button" onClick={confirmar} disabled={!aceito || enviando} className="rounded-lg bg-orange-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">
        {enviando ? 'Registrando...' : 'Continuar no Pro após o trial'}
      </button>
    </>}
    {checkout ? <LinkPagamento /> : null}
  </div>;
}
