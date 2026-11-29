-- A tabela e usada somente pelo processamento server-side dos avisos de trial.
-- Negar acesso via Data API aos papeis de clientes e manter acesso do backend.
ALTER TABLE public.subscription_trial_reminders ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.subscription_trial_reminders FROM anon, authenticated;
GRANT ALL ON TABLE public.subscription_trial_reminders TO service_role;

DROP POLICY IF EXISTS subscription_trial_reminders_backend_only
  ON public.subscription_trial_reminders;

CREATE POLICY subscription_trial_reminders_backend_only
  ON public.subscription_trial_reminders
  FOR ALL
  TO service_role
  USING (true)
  WITH CHECK (true);
