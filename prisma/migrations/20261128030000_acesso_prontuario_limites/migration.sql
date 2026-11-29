ALTER TABLE "encaminhamentos" ADD COLUMN IF NOT EXISTS "compartilhar_prontuario" BOOLEAN NOT NULL DEFAULT false;

CREATE TABLE IF NOT EXISTS "limites_tentativas" (
  "chave" VARCHAR(100) PRIMARY KEY,
  "total" INTEGER NOT NULL CHECK ("total" > 0),
  "expira_em" TIMESTAMPTZ(3) NOT NULL
);
CREATE INDEX IF NOT EXISTS "limites_tentativas_expira_em_idx" ON "limites_tentativas" ("expira_em");
ALTER TABLE "limites_tentativas" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON "limites_tentativas" FROM PUBLIC;
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
    REVOKE ALL ON "limites_tentativas" FROM anon;
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
    REVOKE ALL ON "limites_tentativas" FROM authenticated;
  END IF;
END $$;
