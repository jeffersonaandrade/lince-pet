CREATE TABLE IF NOT EXISTS "anotacoes_prestador" (
  "agendamento_id" CHAR(36) PRIMARY KEY REFERENCES "agendamentos"("id") ON DELETE CASCADE,
  "prestador_id" CHAR(36) NOT NULL REFERENCES "prestadores"("id"),
  "texto" TEXT NOT NULL,
  "updated_at" TIMESTAMP(0) NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS "anotacoes_prestador_prestador_id_idx" ON "anotacoes_prestador" ("prestador_id");
