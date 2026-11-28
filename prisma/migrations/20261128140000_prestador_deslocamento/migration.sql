-- Deslocamento configurável do prestador (mesma semântica do veterinário: 0–240 min).
ALTER TABLE "prestadores" ADD COLUMN IF NOT EXISTS "deslocamento_min" INTEGER NOT NULL DEFAULT 40;
