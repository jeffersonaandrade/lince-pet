ALTER TABLE veterinarios
  ADD COLUMN atendimento_cidade VARCHAR(100),
  ADD COLUMN atendimento_estado VARCHAR(2),
  ADD COLUMN atendimento_bairro VARCHAR(100),
  ADD COLUMN raio_km INTEGER;

ALTER TABLE prestadores
  ADD COLUMN atendimento_cidade VARCHAR(100),
  ADD COLUMN atendimento_estado VARCHAR(2),
  ADD COLUMN atendimento_bairro VARCHAR(100);

-- Não copiar cidade/bairro do cadastro residencial: a área de atendimento
-- precisa ser informada pelo profissional e não pode ser inferida da residência.
