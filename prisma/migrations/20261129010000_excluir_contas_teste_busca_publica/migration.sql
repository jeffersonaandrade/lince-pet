ALTER TABLE public.users
  ADD COLUMN IF NOT EXISTS is_test_account BOOLEAN NOT NULL DEFAULT false;

UPDATE public.users
SET is_test_account = true
WHERE lower(email) IN (
  'tutor@lincepet.com',
  'veterinario@lincepet.com',
  'clinica@lincepet.com',
  'prestador@lincepet.com'
);
