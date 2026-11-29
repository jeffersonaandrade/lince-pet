-- Converte para trial Pro as contas veterinarias e de prestadores criadas
-- durante a campanha que permaneceram no plano Free.
-- A janela local (America/Sao_Paulo) equivale a [27/11 03:00, 30/11 03:00) UTC.
-- O trial de 90 dias comeca na aplicacao desta migration; nenhuma assinatura
-- nem cobranca e criada no Asaas. Contas de teste e quem ja usou trial/pagou
-- continuam fora da conversao.
WITH janela AS (
  SELECT
    TIMESTAMP '2026-11-27 03:00:00' AS inicio_utc,
    TIMESTAMP '2026-11-30 03:00:00' AS fim_utc
),
relogio AS (
  SELECT
    date_trunc('second', CURRENT_TIMESTAMP AT TIME ZONE 'UTC') AS inicio_trial,
    date_trunc(
      'second',
      timezone(
        'UTC',
        (
          date_trunc('day', CURRENT_TIMESTAMP AT TIME ZONE 'America/Sao_Paulo')
          + interval '90 days'
          + interval '1 day'
          - interval '1 second'
        ) AT TIME ZONE 'America/Sao_Paulo'
      )
    ) AS fim_trial
),
candidatos AS MATERIALIZED (
  SELECT 'veterinario'::text AS tipo, v.id AS perfil_id, v.user_id, p.id AS plan_id, p.code AS plan_code
  FROM veterinarios v
  JOIN users u ON u.id = v.user_id
  JOIN subscription_plans p ON p.code = 'vet_pro' AND p.active = 1
  CROSS JOIN janela j
  WHERE u.created_at >= j.inicio_utc
    AND u.created_at < j.fim_utc
    AND u.is_test_account = false
    AND v.subscription_plan_code = 'free'
    AND NOT EXISTS (
      SELECT 1 FROM subscriptions s
      WHERE s.veterinario_id = v.id
        AND (s.asaas_subscription_id IS NOT NULL OR s.trial_end IS NOT NULL)
    )

  UNION ALL

  SELECT 'prestador'::text AS tipo, pr.id AS perfil_id, pr.user_id, p.id AS plan_id, p.code AS plan_code
  FROM prestadores pr
  JOIN users u ON u.id = pr.user_id
  JOIN subscription_plans p ON p.code = 'pro' AND p.active = 1
  CROSS JOIN janela j
  WHERE u.created_at >= j.inicio_utc
    AND u.created_at < j.fim_utc
    AND u.is_test_account = false
    AND pr.subscription_plan_code = 'free'
    AND NOT EXISTS (
      SELECT 1 FROM subscriptions s
      WHERE s.prestador_id = pr.id
        AND (s.asaas_subscription_id IS NOT NULL OR s.trial_end IS NOT NULL)
    )
),
free_encerradas AS (
  UPDATE subscriptions s
  SET status = 'canceled',
      canceled_at = r.inicio_trial,
      updated_at = r.inicio_trial
  FROM candidatos c
  CROSS JOIN relogio r
  JOIN subscription_plans free_plan ON free_plan.code = 'free'
  WHERE s.plan_id = free_plan.id
    AND s.status IN ('active', 'pending')
    AND s.asaas_subscription_id IS NULL
    AND (
      (c.tipo = 'veterinario' AND s.veterinario_id = c.perfil_id)
      OR (c.tipo = 'prestador' AND s.prestador_id = c.perfil_id)
    )
  RETURNING s.id
),
veterinarios_atualizados AS (
  UPDATE veterinarios v
  SET subscription_plan_code = c.plan_code,
      updated_at = r.inicio_trial
  FROM candidatos c
  CROSS JOIN relogio r
  WHERE c.tipo = 'veterinario' AND v.id = c.perfil_id
  RETURNING v.id
),
prestadores_atualizados AS (
  UPDATE prestadores pr
  SET subscription_plan_code = c.plan_code,
      updated_at = r.inicio_trial
  FROM candidatos c
  CROSS JOIN relogio r
  WHERE c.tipo = 'prestador' AND pr.id = c.perfil_id
  RETURNING pr.id
),
trials_criados AS (
  INSERT INTO subscriptions (
    id, veterinario_id, prestador_id, plan_id, status, billing_type,
    current_period_start, current_period_end, trial_end, created_at, updated_at
  )
  SELECT
    gen_random_uuid()::text,
    CASE WHEN c.tipo = 'veterinario' THEN c.perfil_id ELSE NULL END,
    CASE WHEN c.tipo = 'prestador' THEN c.perfil_id ELSE NULL END,
    c.plan_id,
    'active',
    NULL,
    r.inicio_trial,
    r.fim_trial,
    r.fim_trial,
    r.inicio_trial,
    r.inicio_trial
  FROM candidatos c
  CROSS JOIN relogio r
  RETURNING id
)
SELECT
  (SELECT count(*) FROM veterinarios_atualizados) AS veterinarios_convertidos,
  (SELECT count(*) FROM prestadores_atualizados) AS prestadores_convertidos,
  (SELECT count(*) FROM free_encerradas) AS assinaturas_free_encerradas,
  (SELECT count(*) FROM trials_criados) AS trials_criados;
