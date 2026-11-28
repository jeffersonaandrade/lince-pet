# Segurança: acesso temporário ao prontuário e limites compartilhados

## Regras implementadas

- O tutor proprietário mantém acesso ao prontuário do próprio pet.
- Veterinário/clínica acessam o histórico completo enquanto houver consulta aberta do pet sob sua responsabilidade. Consulta concluída/cancelada não concede esse acesso.
- Encaminhamento recebido exige aceite e um atendimento vinculado ainda aberto.
- Para prestador, exige também autorização explícita de compartilhamento, escolhida pelo remetente ao encaminhar. A opção começa desmarcada. Para veterinário/clínica, o compartilhamento é automático.
- Encaminhamentos legados para prestador ficam sem autorização por padrão; não se presume consentimento anterior.
- `endedAt` preenchido também encerra o acesso, mesmo se o status estiver desatualizado.
- As mesmas verificações protegem os links dos laudos. Anotações privadas não entram no histórico compartilhado.
- O servidor revalida cada requisição. A interface oculta o botão quando não há permissão, atualiza a lista ao ganhar foco e permite atualização manual; painéis abertos revalidam o histórico a cada minuto.
- Documento já baixado não pode ser recolhido. URLs já assinadas de laudo continuam válidas pelo prazo restante de até 60 segundos.

## Limites de autenticação sem novo serviço pago

- Contadores em `public.limites_tentativas`, compartilhados entre instâncias e reinícios.
- UPSERT atômico no PostgreSQL, janela e relógio definidos pelo banco, incremento saturado após bloqueio.
- Chaves HMAC com APP_KEY: sem IP ou e-mail em claro.
- Limites de IP: login 10/15 minutos, senha 5/15 minutos, cadastro 10/hora. Login e esquecimento de senha possuem também contador por conta normalizada.
- Falha do banco retorna 503: não há fallback que permita autenticação ilimitada.
- Todas as chamadas ao limitador agora aguardam a escrita no banco.
- O cron existente `/api/cron/lembretes-whatsapp` limpa até 1000 contadores vencidos por execução. Precisa continuar sendo chamado pelo agendador externo com CRON_SECRET.
- No ingresso público do Render, usa `CF-Connecting-IP`. Fora dele, `RATE_LIMIT_PROXY_HOPS` seleciona o IP pela direita do XFF (padrão 1). Não confiar nesses cabeçalhos se o serviço passar a receber tráfego privado de origens não confiáveis.
- Não é proteção contra DDoS volumétrico. Há consumo de banco, sem contratação de Redis.

## Banco e publicação

- Migration Prisma: `20261128030000_acesso_prontuario_limites`.
- O mesmo SQL foi aplicado pelo MCP ao projeto Lince Pet (`prezaxlfnpzirpbaodns`), nome Supabase `acesso_prontuario_limites`.
- SQL idempotente para permitir que o deploy registre a migration no histórico Prisma mesmo após a aplicação pelo MCP.
- RLS da nova tabela habilitado; privilégios removidos de PUBLIC, anon e authenticated. O backend usa a conexão privilegiada existente.
- Verificação real do contador (saturação e renovação) em transação com rollback; nenhum registro de teste ficou no banco.
- Nenhum atendimento de cliente foi alterado. O novo comportamento de autorização depende da publicação do código.

## Outras correções de segurança presentes nesta entrega

- Contas `ativo = 0` não recebem novos tokens e são rejeitadas na validação de sessões existentes.
- CSP reforçada com base-uri e object-src; teste de segurança incluído no CI.

## Limites da validação

- Revisão orientada pelos recursos instalados do ECC e testes locais de regressão, além das verificações SQL pelo MCP.
- Não houve pentest completo do domínio publicado, nem teste visual de navegador com contas reais.
- Ao reativar uma conta, um token antigo ainda não expirado pode voltar a ser aceito se tokenVersion não mudar. Para revogação permanente, a operação administrativa de desativação deve incrementar essa versão.
- Liberação ocorre enquanto o atendimento permanecer aberto no sistema. Um atendimento pendente esquecido precisa ser cancelado/encerrado pela operação; não foi criado prazo automático adicional.

## Resultado das verificações

- Suíte Vitest completa: 1749 testes passaram; 48 testes de contrato/integração ignorados pela configuração existente.
- Regressões de segurança: 15 testes passaram.
- TypeScript: sem erros.
- ESLint: sem erros; 50 avisos na execução completa (incluem avisos de efeitos React).
- SQL no Supabase: contador atômico, teto e renovação da janela verificados em transação revertida; nenhum dado fictício persistido.
- RLS e ausência de privilégios de anon/authenticated confirmadas por consulta ao catálogo.
- Advisor do Supabase: somente aviso informativo de RLS sem policy, esperado para tabelas acessadas exclusivamente pelo backend privilegiado; a tabela nova não tem privilégios públicos.
- Migration aplicada ao banco; código local ainda sem commit, push ou deploy nesta sessão.
