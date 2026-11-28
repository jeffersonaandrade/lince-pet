import json
from pathlib import Path
from graphify.build import build_merge
from graphify.cache import save_semantic_cache
from graphify.export import to_json

DOC = "docs/ARQUITETURA.md"
graph_path = Path("graphify-out/graph.json")
g = json.loads(graph_path.read_text(encoding="utf-8"))

keep = ("id", "label", "file_type", "rationale", "source_file", "source_location", "contributor")
doc_nodes = [{k: n.get(k) for k in keep} for n in g["nodes"] if n.get("source_file") == DOC]
doc_ids = {n["id"] for n in doc_nodes}
doc_edges = [
    {k: e.get(k) for k in ("source", "target", "relation", "confidence", "confidence_score", "source_file", "weight")}
    for e in g["links"]
    if e.get("source_file") == DOC
]

def rule(id_, label, rationale):
    return {
        "id": id_, "label": label, "file_type": "rationale", "rationale": rationale,
        "source_file": DOC, "source_location": None, "contributor": "regras-de-negocio",
    }

new_nodes = [
    rule("concept_regras_de_negocio", "Regras de negocio (docs/ARQUITETURA.md)",
         "Toda decisao de negocio nova e registrada na secao Regras de negocio de docs/ARQUITETURA.md e no grafo."),
    rule("rule_bloqueio_pontual_agenda", "Bloqueio pontual de agenda (nao altera grade semanal)",
         "Bloqueio vale so para as datas informadas; a grade semanal (horarios_funcionamento/horarios_online) continua recorrente."),
    rule("rule_bloqueio_diario_ou_periodo", "Bloqueio diario ou por periodo, dia inteiro ou horarios",
         "data_inicio/data_fim YYYY-MM-DD, max 31 dias, sem datas passadas; horarios null = dia inteiro, lista HH:mm = so esses horarios em cada dia."),
    rule("rule_bloqueio_recorrente_semanal", "Bloqueio recorrente toda semana (dias da semana, sem fim opcional)",
         "recorrente=1 + dias_semana (0=domingo) repete o bloqueio a partir de data_inicio; data_fim null = ate remover; sem limite de 31 dias; nao altera a grade do Perfil."),
    rule("rule_bloqueio_intervalo_horarios", "Bloqueio por intervalo de horarios (Das/Ate)",
         "Modal marca todos os horarios de 30 min do intervalo (fim exclusivo) para o vet fechar parte do dia e atender so no restante."),
    rule("rule_bloqueio_quem_pode", "Vet e clinica com vinculo aceito podem bloquear",
         "Veterinario bloqueia a propria agenda; clinica bloqueia vets com veterinario_clinicas.status = aceito, senao 404."),
    rule("rule_bloqueio_cancela_consultas", "Bloqueio cancela consultas no periodo e avisa o tutor",
         "Preview lista consultas pendente/confirmado; ao confirmar cancela com motivo 'Agenda bloqueada pelo profissional', devolve uso mensal e notifica tutor (in-app + e-mail)."),
    rule("rule_bloqueio_sem_estorno", "Sem estorno automatico em consulta cancelada por bloqueio",
         "Consulta paga cancelada pelo bloqueio e estornada manualmente."),
    rule("rule_bloqueio_todos_locais", "Bloqueio vale para todos os locais do vet",
         "O bloqueio e do veterinario, nao do endereco: presencial, online e domicilio. Na tela de agendar, trocar o dia some os horarios ate a disponibilidade nova voltar."),
    rule("rule_bloqueio_trava_backend", "Agendar/reagendar em horario bloqueado retorna 400",
         "POST /agendamentos e PATCH /agendamentos/:id/reagendar recusam horario bloqueado; disponibilidade inclui bloqueados em horarios_ocupados e dia_bloqueado."),
]

anotacao_nodes = [
    rule("rule_anotacao_privada_visibilidade", "Anotacao privada: so o veterinario dono ve e edita",
         "Tabela agendamento_anotacoes (1:1 com consulta); GET/PUT /veterinarios/agendamentos/:id/anotacao; outro vet 404; nunca incluida em rotas de tutor ou clinica."),
    rule("rule_anotacao_quando_pode", "Anotacao liberada a partir do inicio do atendimento",
         "Permitida com started_at preenchido (em andamento) ou consulta concluida, editavel depois; pendente/confirmada/cancelada retorna 400."),
    rule("rule_anotacao_campos", "Campos da anotacao: local, pagamento, plano e observacoes",
         "Local (enderecos, Online, Domicilio ou texto), status pago/pendente/isento, forma pix/cartao/dinheiro/plano_pet/outro, plano so com plano_pet, observacoes ate 5000 caracteres."),
    rule("rule_anotacao_historico_por_pet", "Historico de anotacoes por pet, so do proprio vet",
         "GET /veterinarios/agendamentos/:id/anotacao/historico: anotacoes do mesmo vet em outras consultas do mesmo pet, mais recentes primeiro; anotacoes de outros vets nunca aparecem; visivel em qualquer status exceto cancelada."),
    rule("rule_anotacao_nao_altera_pagamento", "Anotacao nao altera o pagamento real",
         "Campos de pagamento sao registro do vet; payment_status da consulta e Asaas nao mudam."),
]
new_nodes += anotacao_nodes

prontuario_nodes = [
    rule("rule_prontuario_registro_campos", "Registro clinico: 8 campos por consulta",
         "registros_clinicos 1:1 com a consulta: queixa, diagnostico, tratamento, peso 0-500 kg, vacinas/medicacoes, retorno (hoje ou futuro), plano de saude, encaminhamento texto livre; textos ate 5000."),
    rule("rule_prontuario_autor", "Registro clinico: so o vet da consulta escreve",
         "GET/PUT /veterinarios/agendamentos/:id/registro; outro vet 404; mesma janela da anotacao (podeAnotar): a partir do inicio, editavel depois; cancelada sem registro."),
    rule("rule_prontuario_acesso", "Prontuario visivel ao tutor dono e a vets/clinicas com consulta do pet",
         "GET /pets/:id/prontuario: tutor dono ou vet/clinica com consulta nao cancelada (inclusive futura, confirmado pela dona do produto) veem o prontuario inteiro, com registros de outros profissionais; demais 404."),
    rule("rule_prontuario_tutor_ve_tudo", "Tutor ve todos os registros clinicos do pet",
         "Sem marcacao de compartilhamento: todo registro clinico aparece para o tutor dono."),
    rule("rule_prontuario_sem_nota_privada", "Prontuario nunca inclui a anotacao privada do vet",
         "prontuarioDoPet seleciona so agendamento + registroClinico; agendamento_anotacoes fica fora; plano da anotacao e financeiro, plano clinico fica no registro."),
    rule("rule_prontuario_pet_novo_vazio", "Pet novo comeca com prontuario vazio",
         "Linha do tempo = consultas nao canceladas do pet, mais recentes primeiro; sem consultas mostra 'Este pet ainda nao tem registros'."),
]
new_nodes += prontuario_nodes

def edge(s, t, rel="conceptually_related_to"):
    return {"source": s, "target": t, "relation": rel, "confidence": "EXTRACTED",
            "confidence_score": 1.0, "source_file": DOC, "weight": 1.0}

anotacao_rules = [n["id"] for n in anotacao_nodes]
prontuario_rules = [n["id"] for n in prontuario_nodes]
rules = [n["id"] for n in new_nodes[1:] if n["id"] not in anotacao_rules + prontuario_rules]
new_edges = [edge("concept_regras_de_negocio", r) for r in rules]
new_edges += [edge("rule_bloqueio_pontual_agenda", r) for r in rules[1:]]
impl = {
    "src_server_services_bloqueios": rules,
    "src_app_api_agendamentos_disponibilidade_veterinario_id_route": ["rule_bloqueio_trava_backend", "rule_bloqueio_diario_ou_periodo"],
    "src_app_api_agendamentos_route": ["rule_bloqueio_trava_backend"],
    "src_app_api_agendamentos_id_reagendar_route": ["rule_bloqueio_trava_backend"],
    "src_components_bloqueioagenda_bloqueioagendamodal": [
        "rule_bloqueio_cancela_consultas", "rule_bloqueio_diario_ou_periodo",
        "rule_bloqueio_recorrente_semanal", "rule_bloqueio_intervalo_horarios",
    ],
    "src_services_veterinarios_bloqueios": ["rule_bloqueio_recorrente_semanal"],
    "src_app_veterinario_id_page": ["rule_bloqueio_todos_locais", "rule_bloqueio_trava_backend"],
    "src_app_clinicas_id_page": ["rule_bloqueio_todos_locais"],
    "src_hook_tutor_usereagendamento": ["rule_bloqueio_todos_locais", "rule_bloqueio_trava_backend"],
}
new_edges += [edge("concept_regras_de_negocio", r) for r in anotacao_rules]
new_edges += [edge("rule_anotacao_privada_visibilidade", r) for r in anotacao_rules[1:]]
impl.update({
    "src_server_services_anotacoes": anotacao_rules,
    "src_app_api_veterinarios_agendamentos_id_anotacao_route": ["rule_anotacao_privada_visibilidade", "rule_anotacao_quando_pode"],
    "src_components_anotacaoprivada_anotacaoprivada": ["rule_anotacao_campos", "rule_anotacao_privada_visibilidade"],
    "src_components_anotacaoprivada_historicoanotacoes": ["rule_anotacao_historico_por_pet"],
    "src_app_api_veterinarios_agendamentos_id_anotacao_historico_route": ["rule_anotacao_historico_por_pet"],
})
new_edges += [edge("concept_regras_de_negocio", r) for r in prontuario_rules]
new_edges += [edge("rule_prontuario_acesso", r) for r in prontuario_rules if r != "rule_prontuario_acesso"]
new_edges += [edge("rule_prontuario_sem_nota_privada", "rule_anotacao_privada_visibilidade", "references")]
new_edges += [edge("rule_prontuario_autor", "rule_anotacao_quando_pode", "references")]
impl.update({
    "src_server_services_prontuario": prontuario_rules,
    "src_app_api_veterinarios_agendamentos_id_registro_route": ["rule_prontuario_autor", "rule_prontuario_registro_campos"],
    "src_app_api_pets_id_prontuario_route": ["rule_prontuario_acesso", "rule_prontuario_tutor_ve_tudo", "rule_prontuario_sem_nota_privada"],
    "src_components_prontuario_registroclinicoform": ["rule_prontuario_registro_campos", "rule_prontuario_autor"],
    "src_components_prontuario_prontuariopet": ["rule_prontuario_acesso", "rule_prontuario_pet_novo_vazio"],
    "tests_server_prontuario_test": ["rule_prontuario_acesso", "rule_prontuario_sem_nota_privada"],
})

whatsapp_nodes = [
    rule("rule_whatsapp_numero_central", "WhatsApp: um numero central da Lince Pet",
         "Todas as mensagens saem de um unico numero da plataforma para tutores, vets e clinicas; profissional nao conecta numero proprio."),
    rule("rule_whatsapp_provedor_agnostico", "WhatsApp: provedor agnostico (driver por WHATSAPP_PROVIDER)",
         "Interface WhatsAppProvider; padrao 'log' so registra; trocar Z-API/UltraMsg/Evolution = novo driver. Provedor nao oficial tem risco de banimento."),
    rule("rule_whatsapp_eventos_destinatarios", "WhatsApp: eventos e destinatarios",
         "Confirmacao (tutor) e novo agendamento (profissional) na criacao; lembretes 24h/2h (tutor); cancelamento pelo tutor (profissional); cancelamento por bloqueio (tutor); remarcacao (ambos). Profissional = celular do vet ou WhatsApp da clinica."),
    rule("rule_whatsapp_regra_plano", "WhatsApp: so com plano do vet ou da clinica",
         "Envia se o vet OU a clinica da consulta tiver a feature whatsapp_notifications; senao registra ignorado/sem_plano."),
    rule("rule_whatsapp_opt_out", "WhatsApp: opt-out do tutor e do vet no perfil (padrao ligado)",
         "users.notificar_whatsapp em Perfil > Avisos de consulta (tutor e vet); desligado bloqueia so quem desligou, inclusive pelo WhatsApp da clinica; a outra parte continua recebendo."),
    rule("rule_whatsapp_lembretes_24h_2h", "WhatsApp: lembretes 24h e 2h via cron protegido",
         "GET /api/cron/lembretes-whatsapp com Bearer CRON_SECRET a cada 15 min; janela 24h (24h a 2h antes) e 2h (ate o inicio); consulta criada apos a janela abrir pula aquele lembrete."),
    rule("rule_whatsapp_idempotencia", "WhatsApp: envio idempotente e registrado",
         "whatsapp_envios com unique (consulta, evento, destinatario, data+hora); cron repetido nao duplica; remarcacao muda a referencia; status processando/aceito/enviado/falhou/ignorado."),
    rule("rule_whatsapp_nao_bloqueia", "WhatsApp: falha nunca bloqueia o fluxo",
         "Envio em after(), ate 2 tentativas so para erro temporario (429/5xx/rede/timeout 10 s); erro do provedor e registrado e nao derruba agendamento/cancelamento/remarcacao; a conciliacao tenta de novo."),
    rule("rule_whatsapp_fila_conciliacao", "WhatsApp: whatsapp_envios e a fila; cron concilia e reenvia",
         "Texto guardado em mensagem; conciliarEnvios no cron (lote 50): aceito parado 2 min consulta o gateway (enviado/falhou/404 reenvia), processando parado 5 min e falhou/erro_temporario reenviam; limite 3 tentativas (limite_tentativas); so reenvia aviso que ainda faz sentido (consulta futura, ativa e mesma data/hora, senao expirado); update condicional evita reenvio duplo; chave <envio>:<rodada>."),
    rule("rule_whatsapp_gateway_isolado", "WhatsApp: gateway + Evolution em servico Render separado",
         "Repo lince-pet-whatsapp-gateway, imagem unica gateway+Evolution, Render free proprio acordado pelo UptimeRobot; sessao no schema evolution do mesmo Supabase (role evolution_app sem acesso ao public); app usa so WHATSAPP_GATEWAY_URL/TOKEN e nunca toca o schema evolution; cron externo (cron-job.org) a cada 15 min."),
    rule("rule_whatsapp_producao_enderecos", "WhatsApp em producao: URL do gateway e job do cron",
         "WHATSAPP_GATEWAY_URL = https://lince-pet-whatsapp-gateway.onrender.com (tudo parte dela). Job cron-job.org: GET https://lincepet.com.br/api/cron/lembretes-whatsapp a cada 15 min (America/Fortaleza), header Authorization: Bearer CRON_SECRET; test run 200 em 22/10/2026."),
    rule("rule_whatsapp_contas_provisorias", "WhatsApp: Render do gateway e cron-job.org em contas particulares (provisorio)",
         "Hoje em contas pessoais do responsavel tecnico; no futuro a LincePet cria conta propria no cron-job.org e move o gateway para o Render pago da empresa, refazendo variaveis, job, monitores UptimeRobot e WHATSAPP_GATEWAY_URL; sessao no banco, sem novo pareamento se DATABASE_CONNECTION_URI for mantida."),
]
nodes_ids = {n["id"] for n in new_nodes}
new_nodes += [n for n in whatsapp_nodes if n["id"] not in nodes_ids]
whatsapp_rules = [n["id"] for n in whatsapp_nodes]
new_edges += [edge("concept_regras_de_negocio", r) for r in whatsapp_rules]
new_edges += [edge("rule_whatsapp_eventos_destinatarios", r) for r in whatsapp_rules if r != "rule_whatsapp_eventos_destinatarios"]
new_edges += [edge("rule_whatsapp_eventos_destinatarios", "rule_bloqueio_cancela_consultas", "references")]
new_edges += [edge("rule_whatsapp_fila_conciliacao", "rule_whatsapp_idempotencia", "references")]
new_edges += [edge("rule_whatsapp_gateway_isolado", "rule_seguranca_gateway_sem_token_fecha", "references")]
new_edges += [edge("rule_whatsapp_gateway_isolado", r, "references") for r in ("rule_whatsapp_producao_enderecos", "rule_whatsapp_contas_provisorias")]
impl.update({
    "src_server_services_whatsapp": [
        "rule_whatsapp_provedor_agnostico", "rule_whatsapp_numero_central", "rule_whatsapp_nao_bloqueia", "rule_whatsapp_gateway_isolado",
    ],
    "src_server_services_whatsapp_fila": ["rule_whatsapp_fila_conciliacao", "rule_whatsapp_idempotencia"],
    "tests_server_whatsapp_fila_test": ["rule_whatsapp_fila_conciliacao"],
    "src_server_services_whatsapp_mensagens": ["rule_whatsapp_eventos_destinatarios"],
    "src_server_services_whatsapp_notificacoes": [
        "rule_whatsapp_eventos_destinatarios", "rule_whatsapp_regra_plano", "rule_whatsapp_opt_out",
        "rule_whatsapp_idempotencia", "rule_whatsapp_nao_bloqueia", "rule_whatsapp_fila_conciliacao",
    ],
    "src_server_services_whatsapp_lembretes": ["rule_whatsapp_lembretes_24h_2h", "rule_whatsapp_idempotencia"],
    "src_app_api_cron_lembretes_whatsapp_route": ["rule_whatsapp_lembretes_24h_2h", "rule_whatsapp_fila_conciliacao", "rule_whatsapp_producao_enderecos"],
    "netlify_functions_lembretes_whatsapp": ["rule_whatsapp_lembretes_24h_2h"],
    "src_app_api_agendamentos_route": ["rule_bloqueio_trava_backend", "rule_whatsapp_eventos_destinatarios", "rule_whatsapp_nao_bloqueia"],
    "src_app_api_agendamentos_id_cancelar_route": ["rule_whatsapp_eventos_destinatarios", "rule_whatsapp_nao_bloqueia"],
    "src_app_api_agendamentos_id_reagendar_route": ["rule_bloqueio_trava_backend", "rule_whatsapp_eventos_destinatarios"],
    "src_app_api_me_notificacoes_route": ["rule_whatsapp_opt_out"],
    "src_app_dashboard_tutor_perfil_page": ["rule_whatsapp_opt_out"],
    "tests_server_whatsapp_test": whatsapp_rules,
})
new_edges += [edge("src_server_services_bloqueios", "rule_whatsapp_eventos_destinatarios", "implements")]

equipe_nodes = [
    rule("rule_clinica_remove_vinculo", "Clinica remove veterinario = desfaz vinculo (nao apaga conta)",
         "GET /clinicas/professionals e GET /veterinarios listam vinculos 'aceito'; DELETE /clinicas/professionals/:id e DELETE /veterinarios/:id apagam so o vinculo; conta, consultas e historico do vet permanecem; sem vinculo 404."),
]
nodes_ids = {n["id"] for n in new_nodes}
new_nodes += [n for n in equipe_nodes if n["id"] not in nodes_ids]
new_edges += [edge("concept_regras_de_negocio", "rule_clinica_remove_vinculo")]
impl.update({
    "src_server_services_clinica_equipe": ["rule_clinica_remove_vinculo"],
    "src_app_api_veterinarios_route": ["rule_clinica_remove_vinculo"],
    "src_app_api_veterinarios_id_route": ["rule_clinica_remove_vinculo"],
    "src_app_api_clinicas_professionals_route": ["rule_clinica_remove_vinculo"],
    "src_app_api_clinicas_professionals_id_route": ["rule_clinica_remove_vinculo"],
    "tests_server_clinica_equipe_test": ["rule_clinica_remove_vinculo"],
})

site_nodes = [
    rule("rule_site_sem_link_quebrado", "Site: nenhum link com # ou para rota inexistente",
         "Header/Footer so linkam paginas existentes; pagina futura nao tem link; externos em nova aba; garantido por tests/server/site-links.test.ts."),
    rule("rule_site_contatos_config", "Site: contatos e redes em src/config/site.ts",
         "E-mail, WhatsApp e redes centralizados; campo vazio nao vira link ('Em breve'); rede sem URL nao aparece no rodape."),
    rule("rule_site_planos_fonte_unica", "Site: planos de assinatura vem de subscription_plans",
         "/precos, cadastro do vet e alterar-plano listam subscription_plans ativos (GET /api/assinaturas/planos?tipo=). Preco e nome vem do banco; texto e icone em src/config/planos.ts casados pelo code."),
    rule("rule_site_ano_vigente", "Site e e-mails: copyright sempre com o ano vigente",
         "Footer usa AnoAtual (client, nao fica preso ao ano do build); templates de e-mail usam new Date().getFullYear(); teste falha com '(c) 20xx' fixo em src."),
]
nodes_ids = {n["id"] for n in new_nodes}
new_nodes += [n for n in site_nodes if n["id"] not in nodes_ids]
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in site_nodes]
impl.update({
    "src_components_footer_footer": ["rule_site_sem_link_quebrado", "rule_site_contatos_config", "rule_site_ano_vigente"],
    "src_components_footer_anoatual": ["rule_site_ano_vigente"],
    "src_server_emails_appointment_confirmation": ["rule_site_ano_vigente"],
    "src_server_emails_new_appointment_vet": ["rule_site_ano_vigente"],
    "src_server_emails_appointment_rescheduled": ["rule_site_ano_vigente"],
    "src_server_emails_appointment_rescheduled_vet": ["rule_site_ano_vigente"],
    "src_server_emails_appointment_cancellation": ["rule_site_ano_vigente"],
    "src_config_site": ["rule_site_contatos_config"],
    "src_app_contato_page": ["rule_site_contatos_config"],
    "src_config_planos": ["rule_site_planos_fonte_unica"],
    "src_app_precos_page": ["rule_site_planos_fonte_unica"],
    "src_app_dashboard_veterinario_alterar_plano_page": ["rule_site_planos_fonte_unica"],
    "src_app_dashboard_clinica_alterar_plano_page": ["rule_site_planos_fonte_unica"],
    "src_components_assinatura_alterarplano": ["rule_site_planos_fonte_unica"],
    "src_app_signup_veterinario_page": ["rule_site_planos_fonte_unica"],
    "src_app_signup_veterinario_components_veterinariosignup": ["rule_site_planos_fonte_unica"],
    "src_app_api_assinaturas_planos_route": ["rule_site_planos_fonte_unica"],
    "src_server_services_subscription": ["rule_site_planos_fonte_unica"],
    "tests_server_site_links_test": ["rule_site_sem_link_quebrado", "rule_site_ano_vigente"],
})
seed_nodes = [
    rule("rule_seed_banco_vazio", "Seed Prisma popula catalogo de um banco vazio",
         "npx prisma db seed grava planos de assinatura, especialidades oficiais, planos de saude e diferenciais. Sem isso a listagem de planos e o cadastro de especialidades ficam vazios."),
    rule("rule_seed_planos_assinatura", "Planos de assinatura do seed vem de prisma/catalogo.ts",
         "vet_starter (inativo para novas adesoes), vet_pro, starter, clinic, clinic_pro, free, pro e pro_plus (inativo) com preco, limite, features, prioridade, trial e maxVeterinarios. Upsert por code sem trocar id. A tela le esses registros; src/config/planos.ts so guarda texto e icone."),
    rule("rule_seed_demonstracao", "Seed de demonstracao e idempotente e so usa e-mails mockup",
         "prisma db seed cria tutores, vets, clinicas, pets, consultas, avaliacoes, favoritos, prontuario e um bloqueio. Senha senha123 so nas contas novas com e-mail mockup; nao troca senha existente e nao duplica."),
]
nodes_ids = {n["id"] for n in new_nodes}
new_nodes += [n for n in seed_nodes if n["id"] not in nodes_ids]
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in seed_nodes]
impl.update({
    "prisma_seed": ["rule_seed_banco_vazio", "rule_seed_planos_assinatura", "rule_seed_demonstracao"],
    "prisma_demo": ["rule_seed_demonstracao"],
    "prisma_catalogo": ["rule_seed_planos_assinatura"],
    "src_data_especialidades": ["rule_seed_banco_vazio"],
    "tests_server_catalogo_seed_test": ["rule_seed_banco_vazio", "rule_seed_planos_assinatura"],
})
canais_nodes = [
    rule("rule_canais_por_usuario", "Canais de aviso: tutor e vet escolhem e-mail e WhatsApp",
         "GET/PUT /api/me/notificacoes (users.notificar_email, users.notificar_whatsapp, padrao ligado); aviso so sai pelos canais ligados; in-app (sino) sempre ligado."),
    rule("rule_canais_email_codigo_no_painel", "E-mail desligavel; codigo de inicio no painel do tutor",
         "Desligar e-mail corta todos os e-mails de consulta; o codigo de inicio aparece no painel (codigo_inicio em GET /agendamentos) em consultas futuras nao canceladas e nao iniciadas."),
    rule("rule_google_agenda_conexao_e_canal", "Google Agenda: canal ativo = conta conectada",
         "Sem interruptor separado; tutor e vet conectam a propria conta via /api/google/calendar/auth; vet precisa de plano Pro (trava no front)."),
    rule("rule_google_agenda_sincroniza_evento", "Google Agenda: criar/remarcar/cancelar atualiza o evento",
         "Criar insere; remarcar faz PATCH (404/410 cria outro); cancelar pelo tutor ou por bloqueio apaga; id em agendamento_google_eventos; falha nunca derruba o fluxo; 401/403 desliga a integracao."),
    rule("rule_google_agenda_desconectar", "Google Agenda: desconectar para de criar eventos sem apagar historico",
         "POST /api/google/calendar/disconnect revoga o token (melhor esforco) e limpa credenciais; consultas da plataforma e eventos ja criados permanecem."),
    rule("rule_google_agenda_verificacao_oauth", "Google Agenda: verificacao OAuth pendente no Google Cloud",
         "Escopo calendar.events e sensivel; ate o app ser verificado no Google Cloud Console o Google mostra aviso de app nao verificado. Nao se resolve so no codigo (LIN-70). A tela de conectar Agenda avisa e orienta Avançado → continuar na Lince Pet."),
]
nodes_ids = {n["id"] for n in new_nodes}
new_nodes += [n for n in canais_nodes if n["id"] not in nodes_ids]
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in canais_nodes]
new_edges += [edge("rule_canais_por_usuario", "rule_whatsapp_opt_out", "references")]
impl.update({
    "src_server_services_canais_notificacao": ["rule_canais_por_usuario", "rule_google_agenda_conexao_e_canal"],
    "src_app_api_me_notificacoes_route": ["rule_whatsapp_opt_out", "rule_canais_por_usuario"],
    "src_components_preferenciasnotificacao_preferenciasnotificacao": [
        "rule_canais_por_usuario", "rule_google_agenda_conexao_e_canal", "rule_google_agenda_desconectar",
        "rule_google_agenda_verificacao_oauth",
    ],
    "src_server_services_google_calendar": ["rule_google_agenda_sincroniza_evento", "rule_google_agenda_desconectar", "rule_google_agenda_verificacao_oauth"],
    "src_app_api_google_calendar_disconnect_route": ["rule_google_agenda_desconectar"],
    "src_app_api_agendamentos_route": [
        "rule_bloqueio_trava_backend", "rule_whatsapp_eventos_destinatarios", "rule_whatsapp_nao_bloqueia",
        "rule_canais_por_usuario", "rule_canais_email_codigo_no_painel", "rule_google_agenda_sincroniza_evento",
    ],
    "src_app_api_agendamentos_id_cancelar_route": [
        "rule_whatsapp_eventos_destinatarios", "rule_whatsapp_nao_bloqueia", "rule_canais_por_usuario",
        "rule_google_agenda_sincroniza_evento",
    ],
    "src_app_api_agendamentos_id_reagendar_route": [
        "rule_bloqueio_trava_backend", "rule_whatsapp_eventos_destinatarios", "rule_canais_por_usuario",
        "rule_google_agenda_sincroniza_evento",
    ],
    "src_app_dashboard_tutor_appointmentitem": ["rule_canais_email_codigo_no_painel"],
    "tests_server_google_agenda_test": [n["id"] for n in canais_nodes],
})
new_edges += [edge("src_server_services_bloqueios", "rule_google_agenda_sincroniza_evento", "implements")]

prestador_nodes = [
    rule("rule_prestador_conta_generica", "Prestador: conta generica com tipo do catalogo",
         "Tosador, passeador, adestrador, pet sitter e proximos usam user_type prestador; tipo vem de tipos_servico (slug, nome, modalidade); tipo novo = linha no catalogo. Cadastro, onboarding, painel e perfil publico proprios."),
    rule("rule_prestador_um_tipo", "Prestador: um tipo por conta, varios servicos",
         "Cada prestador tem um tipo de servico; dentro dele cadastra servicos_oferecidos com preco e duracao (modalidade duracao)."),
    rule("rule_prestador_sem_dados_vet", "Prestador: sem CRMV, consulta, prontuario ou anotacao",
         "Telas e rotas proprias (prestadores.ts, pedidos-prestador.ts); nao reutiliza a tela de veterinario; pedido sem veterinario_id."),
    rule("rule_prestador_busca_por_tipo", "Prestador: busca por tipo de servico",
         "Aba Profissionais em /explorar e GET /api/prestadores/search?tipo=; so quem concluiu onboarding e esta ativo."),
    rule("rule_prestador_pedido_inicio_fim", "Pedido de servico: inicio e fim (duracao ou periodo)",
         "Pedido = Agendamento com prestador_id e inicio_em/fim_em. Duracao: fim = inicio + duracao, dentro da grade. Periodo (hospedagem): ate 30 dias, preco = diaria x dias."),
    rule("rule_prestador_sem_sobreposicao", "Pedido de servico: sem sobreposicao na agenda",
         "Pedidos pendente/confirmado/em andamento ocupam a agenda; sobreposicao retorna 409, checada de novo na transacao."),
    rule("rule_prestador_deslocamento_domicilio", "Prestador: deslocamento configuravel so em domicilio",
         "Decisao 28/11/2026: prestador configura deslocamento_min 0-240 (padrao 40) no perfil/endereco. So pedidos a domicilio reservam buffer antes/depois; entre pedidos usa o maior intervalo sem somar. Snapshot em agendamentos; alterar config nao muda pedidos antigos. Grade e de atendimento; deslocamento pode ficar fora dela, mas bloqueios e a outra agenda da pessoa respeitam o buffer."),
    rule("rule_prestador_aceite_obrigatorio", "Pedido de servico: aceite obrigatorio",
         "Nasce pendente; prestador aceita (confirmado) ou recusa (cancelado, motivo opcional); remarcacao pelo tutor volta para pendente."),
    rule("rule_prestador_codigo_apos_aceite", "Pedido de servico: codigo de inicio so apos aceite",
         "Tutor ve o codigo quando confirmado; prestador digita para iniciar (ate 5 tentativas) e depois conclui; tutor avalia o servico concluido."),
    rule("rule_prestador_bloqueio_conflito_409", "Bloqueio do prestador com pedido ativo e recusado (409)",
         "Diferente do vet, nao cancela pedidos: devolve 409 com a lista de conflitos para o prestador recusar ou remarcar antes."),
    rule("rule_prestador_limite_plano", "Prestador: plano free com limite mensal e upgrade Asaas",
         "Comeca no free (5 aceites/mes por perfil, no mes de Brasilia); pro pelo mesmo fluxo /api/assinaturas (referencia prestador:<id>); recusa/cancelamento devolve a cota; cancelar ou atrasar volta para free."),
    rule("rule_prestador_avisos_reaproveitados", "Pedido de servico: mesmos avisos com texto de servico",
         "In-app, e-mail, WhatsApp e Google Agenda reaproveitados via profissionalDe; textos sem Dr(a). nem consulta; WhatsApp depende do plano do prestador."),
]
nodes_ids = {n["id"] for n in new_nodes}
new_nodes += [n for n in prestador_nodes if n["id"] not in nodes_ids]
prestador_rules = [n["id"] for n in prestador_nodes]
new_edges += [edge("concept_regras_de_negocio", r) for r in prestador_rules]
new_edges += [edge("rule_prestador_conta_generica", r) for r in prestador_rules[1:]]
new_edges += [edge("rule_prestador_bloqueio_conflito_409", "rule_bloqueio_cancela_consultas", "references")]
new_edges += [edge("rule_prestador_avisos_reaproveitados", "rule_canais_por_usuario", "references")]
prestador_impl = {
    "src_server_services_prestadores": [
        "rule_prestador_conta_generica", "rule_prestador_um_tipo", "rule_prestador_busca_por_tipo",
        "rule_prestador_sem_dados_vet", "rule_prestador_deslocamento_domicilio",
    ],
    "src_server_services_pedidos_prestador": [
        "rule_prestador_pedido_inicio_fim", "rule_prestador_sem_sobreposicao", "rule_prestador_deslocamento_domicilio",
        "rule_prestador_aceite_obrigatorio", "rule_prestador_codigo_apos_aceite", "rule_prestador_bloqueio_conflito_409",
        "rule_prestador_limite_plano", "rule_prestador_avisos_reaproveitados", "rule_prestador_sem_dados_vet",
    ],
    "src_components_prestador_formsprestador": ["rule_prestador_deslocamento_domicilio"],
    "src_server_services_profissional": ["rule_prestador_avisos_reaproveitados"],
    "src_server_services_assinante": ["rule_prestador_limite_plano"],
    "src_server_services_asaas_webhook": ["rule_prestador_limite_plano"],
    "src_server_services_whatsapp_notificacoes": ["rule_prestador_avisos_reaproveitados"],
    "src_server_services_google_calendar": ["rule_prestador_avisos_reaproveitados"],
    "src_app_api_prestadores_search_route": ["rule_prestador_busca_por_tipo"],
    "src_app_api_prestadores_register_route": ["rule_prestador_conta_generica", "rule_prestador_um_tipo"],
    "src_app_api_prestadores_bloqueios_route": ["rule_prestador_bloqueio_conflito_409"],
    "src_app_api_agendamentos_id_cancelar_route": ["rule_prestador_limite_plano"],
    "src_app_api_agendamentos_id_reagendar_route": ["rule_prestador_aceite_obrigatorio"],
    "src_app_api_agendamentos_route": ["rule_prestador_codigo_apos_aceite"],
    "src_app_dashboard_prestador_page": ["rule_prestador_aceite_obrigatorio", "rule_prestador_codigo_apos_aceite"],
    "src_components_prestador_painelbloqueios": ["rule_prestador_bloqueio_conflito_409"],
    "src_components_prestador_pedidoservicoform": ["rule_prestador_pedido_inicio_fim"],
    "src_components_prestador_listaprofissionais": ["rule_prestador_busca_por_tipo"],
    "src_app_dashboard_tutor_appointmentitem": ["rule_prestador_codigo_apos_aceite"],
    "tests_server_prestadores_test": prestador_rules,
}
for code_id, rs in prestador_impl.items():
    impl[code_id] = impl.get(code_id, []) + [r for r in rs if r not in impl.get(code_id, [])]

encaminhamento_nodes = [
    rule("rule_encaminhamento_quem_envia", "Encaminhamento: so vet/clinica da consulta, apos inicio do atendimento",
         "POST /api/agendamentos/:id/encaminhamentos; mesma janela do registro clinico (podeAnotar); consulta cancelada nao encaminha; campo texto livre continua."),
    rule("rule_encaminhamento_destino", "Encaminhamento: destino clinica, veterinario ou prestador",
         "destino_tipo clinica/veterinario/prestador ativo; nao para si mesmo; motivo 3-2000; urgencia rotina/prioritario; duplicado enviado para o mesmo destino = 409."),
    rule("rule_encaminhamento_aceite_recusa", "Encaminhamento: destino aceita ou recusa (recusa com motivo)",
         "Nasce enviado; so o destino responde e uma vez; recusa exige motivo >= 3; painel Encaminhamentos recebidos em vet, clinica e prestador."),
    rule("rule_encaminhamento_prontuario", "Encaminhamento: destino ve o prontuario enquanto enviado/aceito",
         "assertAcessoProntuario libera o destino (inclusive prestador); aceitos aparecem no prontuario com origem, destino, motivo e consulta marcada."),
    rule("rule_encaminhamento_tutor_marca", "Encaminhamento: quem marca o horario e o tutor",
         "Decisao da dona do produto. Apos aceite, Agendar com X leva a tela normal do destino com ?encaminhamento=&pet=, pet preselecionado e agenda do tutor no dia; regras normais do destino."),
    rule("rule_encaminhamento_vinculo", "Encaminhamento: vinculo com a consulta marcada",
         "encaminhamento_id em POST /api/agendamentos e no pedido de prestador; so aceito, do proprio tutor, mesmo pet e destino, sem outra marcacao ativa (409); grava agendamento_destino_id."),
    rule("rule_encaminhamento_avisos", "Encaminhamento: avisos de novo, aceite e recusa",
         "Novo: destino e tutor (sino, e-mail). Aceite/recusa: tutor e origem (sino, e-mail) e tutor por WhatsApp pelo plano da consulta de origem; falha nunca bloqueia."),
]
nodes_ids = {n["id"] for n in new_nodes}
new_nodes += [n for n in encaminhamento_nodes if n["id"] not in nodes_ids]
encaminhamento_rules = [n["id"] for n in encaminhamento_nodes]
new_edges += [edge("concept_regras_de_negocio", r) for r in encaminhamento_rules]
new_edges += [edge("rule_encaminhamento_quem_envia", r) for r in encaminhamento_rules[1:]]
new_edges += [edge("rule_encaminhamento_prontuario", "rule_prontuario_acesso", "references")]
new_edges += [edge("rule_encaminhamento_avisos", "rule_canais_por_usuario", "references")]
encaminhamento_impl = {
    "src_server_services_encaminhamentos": encaminhamento_rules,
    "src_server_services_prontuario": ["rule_encaminhamento_prontuario"],
    "src_server_services_pedidos_prestador": ["rule_encaminhamento_vinculo"],
    "src_server_services_whatsapp_notificacoes": ["rule_encaminhamento_avisos"],
    "src_app_api_agendamentos_route": ["rule_encaminhamento_vinculo"],
    "src_app_api_agendamentos_id_encaminhamentos_route": ["rule_encaminhamento_quem_envia", "rule_encaminhamento_destino"],
    "src_app_api_encaminhamentos_id_aceitar_route": ["rule_encaminhamento_aceite_recusa"],
    "src_app_api_encaminhamentos_id_recusar_route": ["rule_encaminhamento_aceite_recusa"],
    "src_app_api_pets_id_prontuario_route": ["rule_encaminhamento_prontuario"],
    "src_components_encaminhamento_encaminharmodal": ["rule_encaminhamento_destino"],
    "src_components_encaminhamento_painelrecebidos": ["rule_encaminhamento_aceite_recusa"],
    "src_components_encaminhamento_encaminhamentostutor": ["rule_encaminhamento_tutor_marca"],
    "src_components_encaminhamento_minhaagendadodia": ["rule_encaminhamento_tutor_marca"],
    "src_components_encaminhamento_faixaencaminhamento": ["rule_encaminhamento_tutor_marca", "rule_encaminhamento_vinculo"],
    "src_components_prontuario_prontuariopet": ["rule_encaminhamento_prontuario"],
    "tests_server_encaminhamentos_test": encaminhamento_rules,
}
for code_id, rs in encaminhamento_impl.items():
    impl[code_id] = impl.get(code_id, []) + [r for r in rs if r not in impl.get(code_id, [])]

plano_saude_nodes = [
    rule("rule_plano_saude_mesma_lista", "Busca por plano de saude usa o catalogo do cadastro",
         "O filtro Plano de Saude em /explorar lista os nomes da tabela planos (GET /api/planos), os mesmos que vet e clinica marcam no onboarding e no perfil. Sem lista fixa a parte."),
    rule("rule_plano_saude_so_quem_aceita", "Busca por plano de saude so devolve quem aceita",
         "GET /api/veterinarios/search?plano= e GET /api/clinicas?plano= filtram veterinario_planos e clinica_planos pelo nome, sem diferenciar maiusculas."),
    rule("rule_plano_saude_sem_exemplo", "Busca sem resultado nao mostra profissional ficticio",
         "Se ninguem aceita o plano, /explorar fica vazio."),
    rule("rule_plano_saude_perfil", "Perfil e card da busca mostram so os planos ligados ao cadastro",
         "/veterinario/[id] e /clinicas/[id] exibem os planos ligados ao cadastro. Os cards de veterinario e de clinica em /explorar mostram os mesmos nomes de veterinario_planos e clinica_planos."),
]
nodes_ids = {n["id"] for n in new_nodes}
new_nodes += [n for n in plano_saude_nodes if n["id"] not in nodes_ids]
plano_saude_rules = [n["id"] for n in plano_saude_nodes]
new_edges += [edge("concept_regras_de_negocio", r) for r in plano_saude_rules]
new_edges += [edge("rule_plano_saude_mesma_lista", r) for r in plano_saude_rules[1:]]
impl.update({
    "src_components_home_searchbar_searchbar": ["rule_plano_saude_mesma_lista"],
    "src_app_api_planos_route": ["rule_plano_saude_mesma_lista"],
    "src_services_veterinarios_veterinarios": ["rule_plano_saude_mesma_lista", "rule_plano_saude_so_quem_aceita"],
    "src_app_api_veterinarios_search_route": ["rule_plano_saude_so_quem_aceita"],
    "src_server_services_veterinarios": ["rule_plano_saude_so_quem_aceita"],
    "src_app_api_clinicas_route": ["rule_plano_saude_so_quem_aceita"],
    "src_app_explorar_page": ["rule_plano_saude_sem_exemplo", "rule_plano_saude_so_quem_aceita", "rule_plano_saude_perfil"],
    "src_app_veterinario_id_page": ["rule_plano_saude_perfil"],
    "src_app_clinicas_id_page": ["rule_plano_saude_perfil"],
    "tests_server_busca_plano_saude_test": ["rule_plano_saude_so_quem_aceita"],
})

ordenacao_nodes = [
    rule("rule_explorar_ordenacao", "Explorar ordena a lista por nome ou nota",
         "O icone de filtro em /explorar ordena a aba atual (veterinarios, clinicas, profissionais) por nome ou nota, crescente ou decrescente. Parametros ordem e direcao na URL; sem eles a lista começa pela maior nota. Empate de nota desempata pelo nome; nota ausente vale zero. Nao dispara nova busca."),
]
new_nodes += [n for n in ordenacao_nodes if n["id"] not in {x["id"] for x in new_nodes}]
new_edges += [edge("concept_regras_de_negocio", "rule_explorar_ordenacao")]
impl.update({
    "src_lib_ordenacao": ["rule_explorar_ordenacao"],
    "src_components_home_searchbar_ordenacaolista": ["rule_explorar_ordenacao"],
    "src_app_explorar_page": impl.get("src_app_explorar_page", []) + ["rule_explorar_ordenacao"],
    "src_components_prestador_listaprofissionais": impl.get("src_components_prestador_listaprofissionais", []) + ["rule_explorar_ordenacao"],
})

assinatura_nodes = [
    rule("rule_assinatura_catalogo", "Assinatura: catalogo e precos por tipo de conta",
         "Vet na v1: free 5 agendamentos/mes e vet_pro R$ 59,90/mes ilimitado. vet_starter inativo para novas adesoes, acessos existentes preservados. Financeiro e retorno do Starter ficam para v2, sem precos/beneficios futuros definidos. Clinica: starter Pequena R$ 99,90 (5 vets), clinic Media R$ 149,90 (15), clinic_pro Grande R$ 219,90 (ilimitado). Prestador free/pro. Vet e prestador comecam em free (5/mes); clinica sem plano = none. Cada tipo so contrata os seus. Provedor unico Asaas; doc via MCP do Asaas (.cursor/mcp.json)."),
    rule("rule_assinatura_fatura_asaas", "Assinatura: fatura Asaas UNDEFINED, sempre mensal",
         "billingType UNDEFINED (usuario escolhe Pix, boleto ou cartao na fatura do Asaas), ciclo MONTHLY; plataforma nao coleta cartao."),
    rule("rule_assinatura_trial_unico", "Assinatura: 14 dias apenas para clinicas; individuais usam freemium",
         "Decisao confirmada em 27/10/2026: novas assinaturas individuais nao tem teste; so ativam apos pagamento. Clinicas mantem teste de 14 dias na primeira assinatura paga. Testes concedidos anteriormente sao preservados."),
    rule("rule_assinatura_promo_inauguracao", "Assinatura: promocao inauguração 3 meses grátis até 29/11/2026 23:59 BRT",
         "De 27/11/2026 00:00 a 29/11/2026 23:59 America/Sao_Paulo, a primeira assinatura paga (vet, clinica ou prestador) ganha 90 dias de teste: plano ativo na hora e 1a fatura no fim. Quem ja teve assinatura Asaas nao entra. Apos o prazo, volta ao padrao (clinica 14 dias; individual so apos pagamento)."),
    rule("rule_assinatura_plano_so_apos_pagamento", "Assinatura: plano so muda apos pagamento confirmado",
         "Fora do teste, contratar/trocar cria assinatura pending e devolve link da fatura; plano aplicado so em PAYMENT_CONFIRMED/PAYMENT_RECEIVED; ao ativar cancela as outras do mesmo dono; cancelada/expirada ignora pagamento."),
    rule("rule_assinatura_status", "Assinatura: status ativa/pendente/cancelada/inadimplente e cancelamento em confirmacao",
         "active=ativa, pending=pendente, past_due=inadimplente, canceled/expired=cancelada, cancel_pending=cancelamento_pendente. GET status devolve rotulo, teste, troca, fatura e flags de cancelamento; pedido de usuario preserva estado atual ate confirmar, mas flag explicita pendencia e oculta fatura."),
    rule("rule_assinatura_inadimplencia", "Assinatura: atraso, estorno ou chargeback tiram o plano",
         "PAYMENT_OVERDUE/REFUNDED/CHARGEBACK_REQUESTED/RECEIVED_IN_CASH_UNDONE marcam past_due e voltam ao plano padrao, salvo outra assinatura ativa; pagar reativa."),
    rule("rule_assinatura_cancelamento", "Assinatura: so confirmar cancelamento apos evidencia remota",
         "Pedido persistido antes do HTTP; deleted=true da assinatura correta ou webhook autenticado de encerramento permite canceled e rebaixamento sem periodo restante/estorno automatico. Falha, timeout, 404 ou resposta incompleta mantem pendencia e plano, salvo inadimplencia. DELETE 202 pendente, 200 confirmado; outra ativa preserva plano novo. None/gratis solicita mesmo fluxo."),
    rule("rule_assinatura_limite_vets_clinica", "Assinatura: limite de vets da clinica pelo plano",
         "Convite e aceite contam vinculos aceito+pendente; acima de maxVeterinarios (5/15/ilimitado) ou clinica sem plano pago = 403; vinculos existentes nao sao desfeitos."),
    rule("rule_assinatura_webhook_token", "Assinatura: webhook Asaas autenticado e idempotente",
         "asaas-access-token deve bater com ASAAS_WEBHOOK_TOKEN, obrigatorio com ASAAS_ENV=production; eventos repetidos ignorados por webhook_events.event_id."),
    rule("rule_busca_sem_filtro_creditos", "Busca de veterinarios sem filtro de creditos",
         "Removido v.creditos > 0 da busca; ordenacao por plano: vet_pro antes de vet_starter."),
    rule("rule_assinatura_cortesia_legado", "Assinatura: contas anteriores ao Asaas mantem o plano como cortesia",
         "Legados e cortesias autorizadas pelo dono mantem acesso pelo subscription_plan_code sem criar recorrencia. Se existe assinatura, encerrar no Asaas e confirmar antes de conceder cortesia; conservar historico local como canceled. Webhook repetido de assinatura encerrada nao pode revogar cortesia posterior. Novos individuais comecam em free (5/mes); clinicas em none."),
]
nodes_ids = {n["id"] for n in new_nodes}
new_nodes += [n for n in assinatura_nodes if n["id"] not in nodes_ids]
assinatura_rules = [n["id"] for n in assinatura_nodes]
new_edges += [edge("concept_regras_de_negocio", r) for r in assinatura_rules]
new_edges += [edge("rule_assinatura_plano_so_apos_pagamento", r) for r in assinatura_rules if r != "rule_assinatura_plano_so_apos_pagamento"]
new_edges += [edge("rule_prestador_limite_plano", "rule_assinatura_plano_so_apos_pagamento", "references")]
new_edges += [edge("rule_seed_planos_assinatura", "rule_assinatura_catalogo", "references")]
assinatura_impl = {
    "prisma_catalogo": ["rule_assinatura_catalogo", "rule_assinatura_trial_unico", "rule_assinatura_limite_vets_clinica"],
    "src_config_planos": ["rule_assinatura_catalogo"],
    "src_server_services_assinante": ["rule_assinatura_catalogo"],
    "src_server_services_asaas": ["rule_assinatura_fatura_asaas"],
    "src_server_services_assinatura_regras": [
        "rule_assinatura_trial_unico", "rule_assinatura_promo_inauguracao", "rule_assinatura_status",
        "rule_assinatura_limite_vets_clinica", "rule_assinatura_webhook_token", "rule_assinatura_catalogo",
    ],
    "src_server_services_assinaturas": [
        "rule_assinatura_catalogo", "rule_assinatura_fatura_asaas", "rule_assinatura_trial_unico",
        "rule_assinatura_promo_inauguracao", "rule_assinatura_plano_so_apos_pagamento", "rule_assinatura_cancelamento",
    ],
    "src_server_services_subscription": ["rule_assinatura_promo_inauguracao", "rule_assinatura_trial_unico"],
    "src_server_services_asaas_webhook": [
        "rule_assinatura_plano_so_apos_pagamento", "rule_assinatura_inadimplencia",
        "rule_assinatura_cancelamento", "rule_assinatura_webhook_token",
    ],
    "src_app_api_assinaturas_route": ["rule_assinatura_plano_so_apos_pagamento", "rule_assinatura_trial_unico"],
    "src_app_api_assinaturas_id_upgrade_route": ["rule_assinatura_plano_so_apos_pagamento", "rule_assinatura_cancelamento"],
    "src_app_api_assinaturas_id_route": ["rule_assinatura_cancelamento"],
    "src_app_api_assinaturas_status_route": ["rule_assinatura_status", "rule_assinatura_trial_unico", "rule_assinatura_promo_inauguracao"],
    "src_app_api_webhooks_asaas_route": ["rule_assinatura_webhook_token"],
    "src_server_services_clinica_equipe": ["rule_assinatura_limite_vets_clinica"],
    "src_server_services_vinculos": ["rule_assinatura_limite_vets_clinica"],
    "src_app_api_clinicas_professionals_route": ["rule_assinatura_limite_vets_clinica"],
    "src_server_services_veterinarios": ["rule_busca_sem_filtro_creditos", "rule_assinatura_catalogo", "rule_perfil_publico_sem_pii"],    "src_server_services_clinicas": ["rule_assinatura_catalogo"],
    "src_components_assinatura_alterarplano": ["rule_assinatura_fatura_asaas", "rule_assinatura_trial_unico"],
    "src_components_assinatura_statusassinaturaaviso": ["rule_assinatura_status", "rule_assinatura_inadimplencia"],
    "tests_server_assinaturas_test": ["rule_assinatura_plano_so_apos_pagamento", "rule_assinatura_trial_unico", "rule_assinatura_promo_inauguracao", "rule_assinatura_cancelamento"],
    "tests_server_assinatura_regras_test": ["rule_assinatura_status", "rule_assinatura_webhook_token", "rule_assinatura_limite_vets_clinica", "rule_assinatura_promo_inauguracao"],
    "tests_server_asaas_webhook_test": ["rule_assinatura_plano_so_apos_pagamento", "rule_assinatura_inadimplencia", "rule_assinatura_cancelamento"],
    "tests_server_assinatura_rotas_test": ["rule_assinatura_status", "rule_assinatura_webhook_token", "rule_assinatura_fatura_asaas"],
}
for code_id, rs in assinatura_impl.items():
    impl[code_id] = impl.get(code_id, []) + [r for r in rs if r not in impl.get(code_id, [])]

storage_nodes = [
    rule("rule_storage_bucket_publico", "Storage: fotos publicas no bucket lincepet-media (Supabase)",
         "Bucket publico, 5 MB, so image/webp, sem policies em storage.objects; so o backend escreve com SUPABASE_SERVICE_ROLE_KEY (nunca NEXT_PUBLIC). Documento privado nao vai para este bucket."),
    rule("rule_storage_caminho_por_dono", "Storage: caminho por dono, nunca do cliente",
         "pasta/{id do dono do banco ou sessao, UUID}/sub/{uuid}.webp; segmentos [a-z0-9-]; x-upsert false (nao sobrescreve); legado/ para fotos antigas."),
    rule("rule_storage_validacao_sharp", "Storage: imagem validada e normalizada no servidor",
         "Rotas checam 5 MB e extensao; sharp decodifica (jpeg/png/webp/gif, ignora MIME do navegador), rotaciona, limita 1600px, WebP q82 sem EXIF/GPS; invalido = 400."),
    rule("rule_storage_consistencia", "Storage: arquivo e banco consistentes",
         "confirmarUpload: falha ao gravar no banco apaga o objeto novo; sucesso apaga a foto anterior so se for do bucket, fora de legado/ e sem uso em outra coluna. Nunca apaga AWS/externa."),
    rule("rule_storage_migracao_aws", "Storage: migracao das fotos antigas da AWS",
         "Idempotente, copia para legado/ com hash conferido; UPDATE com guarda (id + URL antiga) so com confirmacao; nada apagado da AWS; sem migration Prisma para troca de URL."),
    rule("rule_storage_url_do_cliente", "Storage: URL de foto vinda do cliente so do nosso bucket",
         "foto_url do pet e fotoUrl do passo 4 da clinica passam por fotoDoCliente (chaveDoBucket): externa, outro projeto, AWS ou '..' = 400 sem gravar; vazio = sem foto. Foto nova so pelo upload."),
    rule("rule_perfil_publico_sem_pii", "Perfis publicos sem dado pessoal nem dado inventado",
         "Rotas publicas de clinica/vet nao devolvem e-mail, celular ou endereco do usuario (usuarioPublico: id, nome, sobrenome, profilePic). Busca de profissionais so para clinica (403 demais), com e-mail, sem celular. Campo vazio = Nao informado/Valor a combinar; preco na clinica = endereco do vet, senao precoConsulta."),
    rule("rule_db_rls_public", "Banco: tabelas de public com RLS e sem acesso anon",
         "API REST do Supabase fechada (RLS sem policies + REVOKE anon/authenticated + default privileges). Dados so pelo backend (Prisma como postgres). get_advisors apos DDL. Operacoes no Supabase via MCP conforme .cursor/rules/supabase-mcp.mdc."),
]
nodes_ids = {n["id"] for n in new_nodes}
new_nodes += [n for n in storage_nodes if n["id"] not in nodes_ids]
storage_rules = [n["id"] for n in storage_nodes]
new_edges += [edge("concept_regras_de_negocio", r) for r in storage_rules]
new_edges += [edge("rule_storage_bucket_publico", r) for r in storage_rules[1:]]
upload_rotas = [
    "src_app_api_veterinarios_route", "src_app_api_veterinarios_profile_photo_route",
    "src_app_api_veterinarios_locations_id_photo_route", "src_app_api_onboarding_photo_route",
    "src_app_api_onboarding_upload_generic_route", "src_app_api_clinicas_upload_photo_route",
    "src_app_api_clinicas_onboarding_step4_route", "src_app_api_pets_id_photo_route",
    "src_app_api_tutor_profile_photo_route", "src_app_api_prestadores_onboarding_passo3_route",
]
storage_impl = {
    "src_server_services_storage": storage_rules[:4],
    "tests_server_cobertura_storage_test": storage_rules[:4],
    "tests_server_upload_rotas_test": ["rule_storage_caminho_por_dono", "rule_storage_consistencia"],
    "src_server_db": ["rule_db_rls_public"],
    "src_app_api_pets_route": ["rule_storage_url_do_cliente"],
    "src_app_api_pets_id_route": ["rule_storage_url_do_cliente"],
    "src_app_api_clinicas_route": ["rule_perfil_publico_sem_pii"],
    "src_app_api_clinicas_id_route": ["rule_perfil_publico_sem_pii"],
    "src_app_api_clinicas_professionals_search_route": ["rule_perfil_publico_sem_pii"],
    "src_lib_clinica_perfil": ["rule_perfil_publico_sem_pii"],
    "src_app_clinicas_id_page": ["rule_perfil_publico_sem_pii"],
    "tests_server_clinicas_dados_publicos_test": ["rule_perfil_publico_sem_pii"],
    "tests_lib_clinica_perfil_test": ["rule_perfil_publico_sem_pii"],
    **{r: ["rule_storage_caminho_por_dono", "rule_storage_consistencia"] for r in upload_rotas},
}
for code_id, rs in storage_impl.items():
    impl[code_id] = impl.get(code_id, []) + [r for r in rs if r not in impl.get(code_id, [])]

seguranca_nodes = [
    rule("rule_seguranca_parser_sem_prototipo", "Parser de requisicao ignora __proto__/constructor/prototype",
         "ApiRequest (setDeep) descarta essas chaves na query e no formulario e so le campos proprios (Object.hasOwn); evita poluir Object.prototype do processo (auditoria 10/2026)."),
    rule("rule_seguranca_token_so_cookie_header", "Token de sessao so por cookie ou Authorization Bearer",
         "extractToken nao le token da query string nem do corpo (vazava em logs/historico e era gadget da poluicao de prototipo)."),
    rule("rule_seguranca_email_exato", "E-mail comparado sem maiusculas mas exato (sem curinga ILIKE)",
         "findUserByEmail/filtroEmail escapam % e _ e conferem o e-mail; login, esqueci a senha e login Google."),
    rule("rule_seguranca_google_email_verificado", "Login Google so com email_verified",
         "fetchGoogleUser recusa e-mail nao verificado: o login casa a conta pelo e-mail."),
    rule("rule_seguranca_calendar_sessao", "Google Agenda: callback exige a mesma sessao do state e redirect so para o app",
         "Usuario logado no navegador = userId do state, senao session_mismatch; redirect_to absoluto so com origem FRONTEND_BASE_URL/NEXT_PUBLIC_APP_URL."),
    rule("rule_seguranca_agendamento_clinica_vinculo", "Agendamento so vincula clinica com vinculo aceito",
         "POST /agendamentos: clinica_id sem veterinario_clinicas aceito = 400; endereco de clinica sem vinculo aceito nao da a consulta a clinica."),
    rule("rule_seguranca_endereco_campos_protegidos", "Perfil do vet nao muda dono, clinica, id nem foto do endereco",
         "PUT /veterinarios/profile ignora id, veterinario_id, clinica_id, foto_url e timestamps do endereco principal."),
    rule("rule_local_preferido_explicito", "Local preferido so se o veterinario marcar",
         "A busca mostra o nome do local embaixo do veterinario, e o agendamento poe estrela, apenas com is_primary marcado no perfil. O cadastro nao marca o primeiro endereco. Marcas antigas automaticas foram zeradas."),
    rule("rule_seguranca_vet_documentos_privados", "CPF/CNPJ do vet nunca em rota de terceiros",
         "veterinarioPublico remove cpf, cnpj, creditos e dados de plano em GET /clinicas/:id e na busca de profissionais."),
    rule("rule_seguranca_storage_apaga_so_do_dono", "Storage: so apaga foto anterior da pasta do mesmo dono",
         "confirmarUpload so remove chaves com prefixo pasta/donoId/ do upload novo; URL anterior vinda do cliente nao apaga foto alheia."),
    rule("rule_seguranca_gateway_sem_token_fecha", "Gateway WhatsApp sem GATEWAY_TOKEN recusa tudo",
         "authorized() retorna false quando o token nao esta configurado (antes ?token= vazio passava)."),
    rule("rule_seguranca_sessao_revogavel", "Sessao de 7 dias; redefinir senha derruba todas, logout so a atual",
         "JWT com jti e tv (users.token_version); reset de senha incrementa token_version; logout grava o jti em sessoes_revogadas ate expirar; tv diferente ou jti revogado = 401 Sessao encerrada."),
    rule("rule_seguranca_jwt_tipo_proprio", "JWT de sessao com typ JWT; state do Google Agenda com typ proprio",
         "verifyToken exige typ JWT; o state do Calendar (typ google-calendar-state) nao vale como sessao."),
    rule("rule_seguranca_limite_tentativas", "Limite de tentativas por IP em login, senha e cadastro",
         "Em memoria por instancia: login 10/15min, esqueci/redefinir senha 5/15min, cadastros 10/1h; acima disso 429."),
    rule("rule_seguranca_corpo_maximo", "Corpo da requisicao ate 6 MB antes de autenticar",
         "ApiRequest.from recusa com 413 pelo content-length ou contando os bytes lidos."),
    rule("rule_seguranca_cabecalhos", "Cabecalhos de seguranca em todas as rotas",
         "HSTS, X-Frame-Options DENY, frame-ancestors none, nosniff, Referrer-Policy, Permissions-Policy (so geolocation self), sem X-Powered-By."),
    rule("rule_seguranca_motivo_padrao_tutor", "Tutor cancela com motivo de lista fixa, nunca texto livre",
         "motivoDoTutor traduz o codigo; texto livre ou desconhecido vira 'Cancelado pelo tutor' (o motivo sai pelo WhatsApp oficial)."),
    rule("rule_seguranca_whatsapp_texto_seguro", "Mensagem de WhatsApp sem links digitados por usuarios",
         "textoSeguro remove links, quebras de linha e limita tamanho de nomes, pet, local, motivo e servico."),
    rule("rule_infra_health_check", "Health check publico para o UptimeRobot manter o Render acordado",
         "GET/HEAD /api/health: SELECT 1 com timeout de 3 s, 200 ok ou 503 erro, no-store, sem detalhes; ping a cada 5 min."),
    rule("rule_seguranca_parser_trim", "Texto recebido sem espacos nas bordas; vazio vira null; senha intacta",
         "ApiRequest.limpar: trim no corpo (JSON/form) com vazio -> null; query so trim; chaves com senha/password nao mudam."),
    rule("rule_seguranca_webhook_asaas_token", "Webhook Asaas exige token em producao, tempo constante",
         "webhookAutorizado: sem ASAAS_WEBHOOK_TOKEN so passa fora de producao; timingSafeEqual; 500 sem detalhes."),
    rule("rule_infra_ssl_supabase_ca", "Conexao com o Supabase sempre com SSL verificado pela CA do Supabase",
         "configDaConexao: host supabase usa ssl { ca: SUPABASE_CA, rejectUnauthorized: true } e ignora sslmode da URL; pool 5, timeout 5 s; nunca desligar a verificacao."),
]
nodes_ids = {n["id"] for n in new_nodes}
new_nodes += [n for n in seguranca_nodes if n["id"] not in nodes_ids]
seguranca_rules = [n["id"] for n in seguranca_nodes]
new_edges += [edge("concept_regras_de_negocio", r) for r in seguranca_rules]
new_edges += [edge("rule_seguranca_storage_apaga_so_do_dono", "rule_storage_consistencia", "references")]
new_edges += [edge("rule_seguranca_vet_documentos_privados", "rule_perfil_publico_sem_pii", "references")]
seguranca_impl = {
    "src_server_http": ["rule_seguranca_parser_sem_prototipo"],
    "tests_server_http_test": ["rule_seguranca_parser_sem_prototipo"],
    "src_server_auth_session": ["rule_seguranca_token_so_cookie_header"],
    "src_server_services_auth": ["rule_seguranca_email_exato"],
    "tests_server_cobertura_auth_test": ["rule_seguranca_email_exato"],
    "src_app_api_auth_google_callback_route": ["rule_seguranca_email_exato", "rule_seguranca_google_email_verificado"],
    "src_server_auth_google": ["rule_seguranca_google_email_verificado"],
    "src_app_api_google_calendar_callback_route": ["rule_seguranca_calendar_sessao"],
    "src_app_api_agendamentos_route": ["rule_seguranca_agendamento_clinica_vinculo"],
    "src_app_api_veterinarios_profile_route": ["rule_seguranca_endereco_campos_protegidos"],
    "src_server_services_veterinarios": ["rule_local_preferido_explicito"],
    "src_server_services_onboarding": ["rule_local_preferido_explicito"],
    "src_app_api_veterinarios_locations_id_route": ["rule_local_preferido_explicito"],
    "src_app_dashboard_veterinario_perfil_page": ["rule_local_preferido_explicito"],
    "src_server_services_clinicas": ["rule_seguranca_vet_documentos_privados"],
    "src_app_api_clinicas_id_route": ["rule_seguranca_vet_documentos_privados"],
    "src_app_api_clinicas_professionals_search_route": ["rule_seguranca_vet_documentos_privados"],
    "src_server_services_storage": ["rule_seguranca_storage_apaga_so_do_dono"],
    "tests_server_cobertura_storage_test": ["rule_seguranca_storage_apaga_so_do_dono"],
    "src_server_auth_jwt": ["rule_seguranca_sessao_revogavel", "rule_seguranca_jwt_tipo_proprio"],
    "src_app_api_auth_logout_route": ["rule_seguranca_sessao_revogavel"],
    "tests_server_sessao_test": ["rule_seguranca_sessao_revogavel", "rule_seguranca_jwt_tipo_proprio"],
    "src_server_services_google_calendar": ["rule_seguranca_jwt_tipo_proprio"],
    "src_server_rate_limit": ["rule_seguranca_limite_tentativas"],
    "tests_server_rate_limit_test": ["rule_seguranca_limite_tentativas"],
    "src_app_api_auth_login_route": ["rule_seguranca_limite_tentativas"],
    "src_app_api_auth_forgot_password_route": ["rule_seguranca_limite_tentativas"],
    "src_app_api_auth_reset_password_route": ["rule_seguranca_limite_tentativas"],
    "src_app_api_tutor_register_route": ["rule_seguranca_limite_tentativas"],
    "src_app_api_clinicas_register_route": ["rule_seguranca_limite_tentativas"],
    "src_app_api_veterinarios_route": ["rule_seguranca_limite_tentativas"],
    "src_app_api_prestadores_register_route": ["rule_seguranca_limite_tentativas"],
    "next_config": ["rule_seguranca_cabecalhos"],
    "src_lib_motivos_cancelamento": ["rule_seguranca_motivo_padrao_tutor"],
    "tests_lib_motivos_cancelamento_test": ["rule_seguranca_motivo_padrao_tutor"],
    "src_app_api_agendamentos_id_cancelar_route": ["rule_seguranca_motivo_padrao_tutor"],
    "src_hook_tutor_usecancelamentoconsulta": ["rule_seguranca_motivo_padrao_tutor"],
    "src_app_api_health_route": ["rule_infra_health_check"],
    "tests_server_health_test": ["rule_infra_health_check"],
    "src_app_dashboard_tutor_components_cancelamentomodal": ["rule_seguranca_motivo_padrao_tutor"],
    "src_server_services_pedidos_prestador": ["rule_seguranca_motivo_padrao_tutor"],
    "src_server_services_whatsapp_mensagens": ["rule_seguranca_whatsapp_texto_seguro"],
    "tests_server_cobertura_whatsapp_mensagens_test": ["rule_seguranca_whatsapp_texto_seguro"],
    "src_server_services_assinatura_regras": ["rule_seguranca_webhook_asaas_token"],
    "src_app_api_webhooks_asaas_route": ["rule_seguranca_webhook_asaas_token"],
    "tests_server_assinatura_regras_test": ["rule_seguranca_webhook_asaas_token"],
    "src_server_db_conexao": ["rule_infra_ssl_supabase_ca"],
    "src_server_db": ["rule_infra_ssl_supabase_ca"],
    "tests_server_db_conexao_test": ["rule_infra_ssl_supabase_ca"],
}
seguranca_impl["src_server_auth_session"] = ["rule_seguranca_token_so_cookie_header", "rule_seguranca_sessao_revogavel"]
seguranca_impl["src_server_services_auth"] = ["rule_seguranca_email_exato", "rule_seguranca_sessao_revogavel"]
seguranca_impl["src_server_http"] = ["rule_seguranca_parser_sem_prototipo", "rule_seguranca_corpo_maximo", "rule_seguranca_parser_trim"]
seguranca_impl["tests_server_http_test"] = ["rule_seguranca_parser_sem_prototipo", "rule_seguranca_corpo_maximo", "rule_seguranca_parser_trim"]
new_edges += [edge("rule_seguranca_motivo_padrao_tutor", "rule_seguranca_whatsapp_texto_seguro", "references")]
for code_id, rs in seguranca_impl.items():
    impl[code_id] = impl.get(code_id, []) + [r for r in rs if r not in impl.get(code_id, [])]

e2e_nodes = [
    rule("rule_e2e_so_banco_local", "e2e: so contra o banco local (127.0.0.1:5433)",
         "globalSetup aborta se DATABASE_URL nao for o Postgres local, roda o seed e cancela consultas futuras ativas de pets criados pelos testes. Nunca roda contra producao."),
    rule("rule_e2e_sem_envio_real", "e2e: sem e-mail nem WhatsApp de verdade",
         "Servidor do teste com MAIL_DRIVER=log, WHATSAPP_PROVIDER=log sem gateway e CRON_SECRET aleatorio. Sem e2e de WhatsApp: um envio real derrubou a sessao do numero central (23/10/2026); WhatsApp coberto so pelos unitarios."),
    rule("rule_e2e_pela_tela", "e2e: a acao testada e feita pela tela",
         "Agendar, cancelar, remarcar, bloquear, encaminhar, pedir servico e editar perfil sao feitos clicando (e2e/telas.ts); API so em passos 'invasao (fora da tela)'; banco so confere o resultado."),
]
new_nodes += [n for n in e2e_nodes if n["id"] not in {x["id"] for x in new_nodes}]
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in e2e_nodes]
new_edges += [edge("rule_e2e_sem_envio_real", "rule_whatsapp_provedor_agnostico", "references")]
impl.update({
    "e2e_global_setup": ["rule_e2e_so_banco_local"],
    "e2e_db": ["rule_e2e_so_banco_local"],
    "playwright_config": ["rule_e2e_sem_envio_real"],
    "e2e_telas": ["rule_e2e_pela_tela"],    "e2e_fixtures": ["rule_e2e_pela_tela"],
})

avisos_nodes = [
    rule("rule_avisos_navegador_espelha_sino", "Avisos: notificacao do navegador espelha o sino",
         "Todo aviso gravado pelo create() do sino tambem sai como Web Push em cada aparelho que o usuario ativou (link /dashboard/{tipo}). Todos os tipos de usuario, sem plano. Sem chaves VAPID fica desligado sem erro; falha no push nunca derruba o fluxo."),
    rule("rule_avisos_push_por_aparelho", "Avisos: push ativado por aparelho",
         "Interruptor 'Notificacoes no navegador (este aparelho)' no perfil (tutor, vet, prestador e clinica) e convite no menu do sino enquanto a permissao nao foi pedida. Inscricoes em push_inscricoes, uma por endpoint; 404/410 apaga. iPhone so com o site instalado na tela inicial."),
    rule("rule_avisos_sino_tutor_agendar_remarcar", "Avisos: tutor recebe no sino consulta agendada e remarcada",
         "Ao agendar, o tutor recebe 'Consulta agendada'; ao remarcar, 'Consulta remarcada' (alem do aviso ao vet). Cobre o que antes so ia por WhatsApp."),
    rule("rule_avisos_lembretes_tutor", "Avisos: lembretes de consulta so para o tutor (24h e 2h)",
         "Pelo cron dos lembretes, sem plano: 24h e 2h no sino e no navegador; por e-mail so o de 24h ('Sua consulta e amanha', respeita notificar_email). Envio unico por (consulta, evento, data+hora) em avisos_lembrete; remarcar libera novos."),
    rule("rule_avisos_whatsapp_fora_do_ar", "Avisos: WhatsApp fora do ar em producao",
         "Numero central banido (23/10/2026): producao roda sem WHATSAPP_PROVIDER (padrao log). Nenhum codigo de WhatsApp removido."),
]
new_nodes += [n for n in avisos_nodes if n["id"] not in {x["id"] for x in new_nodes}]
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in avisos_nodes]
new_edges += [edge("rule_avisos_navegador_espelha_sino", "rule_canais_por_usuario", "references")]
new_edges += [edge("rule_avisos_lembretes_tutor", "rule_whatsapp_lembretes_24h_2h", "references")]
new_edges += [edge("rule_avisos_whatsapp_fora_do_ar", "rule_whatsapp_provedor_agnostico", "references")]
avisos_impl = {
    "src_server_services_push": ["rule_avisos_navegador_espelha_sino", "rule_avisos_push_por_aparelho"],
    "src_server_services_in_app_notifications": ["rule_avisos_navegador_espelha_sino", "rule_avisos_sino_tutor_agendar_remarcar"],
    "src_app_api_push_inscricao_route": ["rule_avisos_push_por_aparelho"],
    "src_app_api_push_chave_publica_route": ["rule_avisos_navegador_espelha_sino"],
    "src_components_preferenciasnotificacao_notificacoesnavegador": ["rule_avisos_push_por_aparelho"],
    "src_services_notificacoes_navegador": ["rule_avisos_push_por_aparelho"],
    "src_components_notificationbell_notificationbell": ["rule_avisos_push_por_aparelho"],
    "src_app_manifest": ["rule_avisos_push_por_aparelho"],
    "src_app_api_agendamentos_route": ["rule_avisos_sino_tutor_agendar_remarcar"],
    "src_app_api_agendamentos_id_reagendar_route": ["rule_avisos_sino_tutor_agendar_remarcar"],
    "src_server_services_whatsapp_lembretes": ["rule_avisos_lembretes_tutor"],
    "src_server_emails_lembrete_consulta": ["rule_avisos_lembretes_tutor"],
    "src_server_services_whatsapp": ["rule_avisos_whatsapp_fora_do_ar"],
    "tests_server_cobertura_push_test": ["rule_avisos_navegador_espelha_sino", "rule_avisos_push_por_aparelho"],
    "tests_server_cobertura_lembretes_test": ["rule_avisos_lembretes_tutor"],
    "e2e_demandas_avisos_navegador_spec": ["rule_avisos_sino_tutor_agendar_remarcar", "rule_avisos_push_por_aparelho"],
}
for code_id, rs in avisos_impl.items():
    impl[code_id] = impl.get(code_id, []) + [r for r in rs if r not in impl.get(code_id, [])]

login_nodes = [
    rule("rule_login_volta_origem", "Login devolve a pagina de origem (so caminhos do site)",
         "Pagina protegida sem sessao manda para /login?next=<caminho atual> (urlDeLogin); apos entrar volta ao caminho com busca e ancora. destinoSeguro recusa //outro.site, URL absoluta, barra invertida e /login (vai para a home)."),
    rule("rule_emails_levam_consultas_tutor", "E-mails de consulta levam a /dashboard/tutor#consultas",
         "Confirmacao, remarcacao e lembrete apontam para as Proximas Consultas e o Historico no painel do tutor (URL_CONSULTAS_TUTOR); o painel rola ate a ancora depois de carregar."),
]
new_nodes += [n for n in login_nodes if n["id"] not in {x["id"] for x in new_nodes}]
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in login_nodes]
new_edges += [edge("rule_emails_levam_consultas_tutor", "rule_site_sem_link_quebrado", "references")]
new_edges += [edge("rule_emails_levam_consultas_tutor", "rule_login_volta_origem", "references")]
login_impl = {
    "src_lib_destino_login": ["rule_login_volta_origem"],
    "src_app_login_page": ["rule_login_volta_origem"],
    "tests_lib_destino_login_test": ["rule_login_volta_origem"],
    "e2e_fase1_login_spec": ["rule_login_volta_origem", "rule_emails_levam_consultas_tutor"],
    "src_lib_agenda_tutor": ["rule_emails_levam_consultas_tutor"],
    "src_app_dashboard_tutor_components_tutordashboard": ["rule_emails_levam_consultas_tutor"],
    "src_server_emails_appointment_confirmation": ["rule_emails_levam_consultas_tutor"],
    "src_server_emails_appointment_rescheduled": ["rule_emails_levam_consultas_tutor"],
    "src_server_emails_lembrete_consulta": ["rule_emails_levam_consultas_tutor"],
}
for code_id, rs in login_impl.items():
    impl[code_id] = impl.get(code_id, []) + [r for r in rs if r not in impl.get(code_id, [])]

exames_nodes = [
    rule("rule_admin_is_admin", "Admin da Lince = users.is_admin (promovido so por UPDATE confirmado)",
         "requireAdmin: sem login 401, nao admin 403. Menu Admin abre /admin/dashboard e so aparece para admin. Nao ha cadastro de admin pela tela."),
    rule("rule_admin_dashboard", "Painel admin mostra contagens em numeros e graficos",
         "Decisao do dono em 26/10/2026: /admin/dashboard e GET /api/admin/dashboard, com requireAdmin. Filas (CRMV com numero, RT pendente, CNPJ pendente), contas ativas por tipo, consultas e pedidos do mes civil de Brasilia, assinaturas active por codigo de plano. Os mesmos numeros aparecem em grafico de barras. Fila com pelo menos um item fica em destaque. O cartao de CRMV abre /admin/aprovacoes#crmv e o de responsavel tecnico abre /admin/aprovacoes#rt. Sem dados pessoais e sem faturamento. Uso de banco e Storage continua em /admin/uso."),
    rule("rule_admin_aprova_crmv_rt", "Admin aprova CRMV do vet e RT da clinica; reprovar exige motivo",
         "Status pendente/aprovado/reprovado. Vets ativos na migracao entraram aprovados. Vet novo ou troca de CRMV/RT volta a pendente. Decisao avisa no sino, navegador e e-mail."),
    rule("rule_admin_trava_nao_aprovado", "Vet nao aprovado fora da busca e sem agendamento; RT nao aprovado esconde exames",
         "POST /api/agendamentos com vet nao aprovado responde 400. Clinica com RT pendente/reprovado cadastra exames mas nao aparece ao publico."),
    rule("rule_exames_modulo_da_clinica", "Exames sao modulo da conta de clinica, so em plano pago com limite mensal",
         "starter 100, clinic 300, clinic_pro ilimitado (LIMITE_EXAMES_MES). Inadimplencia mantem exames marcados e bloqueia novos (403). Visivel so com modulo ligado, RT aprovado e plano."),
    rule("rule_exames_capacidade_409", "Horario de exame respeita funcionamento, bloqueios e capacidade simultanea; sem vaga 409",
         "Duracao = soma dos exames. Checagem refeita na transacao com pg_advisory_xact_lock."),
    rule("rule_exames_confirmado_pagamento_clinica", "Exame nasce confirmado, pagamento na clinica",
         "Total = soma dos exames ou preco do combo; itens copiam nome, preparo, preco e duracao em agendamento_exames. Encaminhamento opcional (aceito, mesmo pet, clinica destino)."),
    rule("rule_exames_combo_minimo", "Combo tem pelo menos 2 exames ativos da mesma clinica",
         "Desativar um exame tira o combo do ar. Exame com agendamento futuro so e desativado."),
    rule("rule_exames_laudo_pdf", "Laudo: PDF ate 10 MB, so depois de o exame estar realizado",
         "Bucket privado lincepet-laudos, sem policies, escrita so pelo backend. Reenviar substitui. Avisa tutor e vet/clinica de origem do encaminhamento."),
    rule("rule_exames_laudo_acesso_prontuario", "Laudo visivel a quem ve o prontuario do pet; outro usuario 403",
         "Download por URL assinada de 60 s. Driver local em disco so em dev/e2e, proibido em producao."),
    rule("rule_exames_avisos_lembretes", "Exame avisa tutor e clinica e entra na agenda Google do tutor; lembretes 24h/2h com preparo",
         "Agendado, remarcado e cancelado: sino, navegador e e-mail. Lembrete de exame so para o tutor."),
]
new_nodes += [n for n in exames_nodes if n["id"] not in {x["id"] for x in new_nodes}]
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in exames_nodes]
new_edges += [edge("rule_exames_avisos_lembretes", "rule_avisos_lembretes_tutor", "references")]
exames_impl = {
    "src_app_signup_page": ["rule_exames_modulo_da_clinica", "rule_prestador_conta_generica"],
    "src_app_signup_clinica_page": ["rule_exames_modulo_da_clinica"],
    "src_server_auth_session": ["rule_admin_is_admin"],
    "src_app_admin_dashboard_page": ["rule_admin_is_admin", "rule_admin_dashboard"],
    "src_app_api_admin_dashboard_route": ["rule_admin_dashboard"],
    "src_server_services_admin_dashboard": ["rule_admin_dashboard"],
    "src_components_admindashboard_paineldashboard": ["rule_admin_dashboard", "rule_visual_padrao_site"],
    "src_app_admin_aprovacoes_page": ["rule_admin_is_admin", "rule_admin_aprova_crmv_rt"],
    "src_server_services_aprovacoes": ["rule_admin_aprova_crmv_rt"],
    "src_server_services_aviso_usuario": ["rule_admin_aprova_crmv_rt"],
    "src_app_api_admin_aprovacoes_route": ["rule_admin_aprova_crmv_rt"],
    "src_server_services_onboarding": ["rule_admin_aprova_crmv_rt"],
    "src_server_services_veterinarios": ["rule_admin_trava_nao_aprovado"],
    "src_server_services_assinatura_regras": ["rule_exames_modulo_da_clinica"],
    "src_server_services_exames_regras": ["rule_exames_modulo_da_clinica", "rule_exames_combo_minimo", "rule_admin_trava_nao_aprovado"],
    "src_server_services_exames": ["rule_exames_capacidade_409", "rule_exames_confirmado_pagamento_clinica", "rule_exames_combo_minimo", "rule_exames_modulo_da_clinica"],
    "src_server_services_exames_avisos": ["rule_exames_avisos_lembretes"],
    "src_server_services_laudos": ["rule_exames_laudo_pdf", "rule_exames_laudo_acesso_prontuario"],
    "src_server_services_laudos_storage": ["rule_exames_laudo_pdf", "rule_exames_laudo_acesso_prontuario"],
    "src_components_exames_agendaexames": ["rule_exames_laudo_pdf"],
    "src_components_prontuario_prontuariopet": ["rule_exames_laudo_acesso_prontuario"],
    "tests_server_cobertura_exames_test": ["rule_exames_capacidade_409", "rule_exames_confirmado_pagamento_clinica"],
    "tests_server_cobertura_laudos_test": ["rule_exames_laudo_pdf", "rule_exames_laudo_acesso_prontuario"],
    "tests_server_cobertura_aprovacoes_test": ["rule_admin_aprova_crmv_rt"],
    "e2e_demandas_clinica_exames_spec": ["rule_admin_aprova_crmv_rt", "rule_exames_capacidade_409", "rule_exames_laudo_acesso_prontuario"],
}
for code_id, rs in exames_impl.items():
    impl[code_id] = impl.get(code_id, []) + [r for r in rs if r not in impl.get(code_id, [])]

entrega_nodes = [
    rule("rule_entrega_pr_para_main", "Entrega: abrir PR para main (sem merge automatico)",
         "Decisao do usuario em 03/11/2026: ao concluir trabalho autorizado, verificar, commitar na branch, push e abrir PR para main via gh/API; nao mergear nem push direto na main salvo pedido explicito. Revoga push direto na main de 23/10/2026. Sem force-push; relatar link do PR e testes; PR nao confirma deploy. Tambem em .cursor/rules/graphify.mdc."),
    rule("rule_entrega_commit_push_main", "Entrega: commit e push direto na main (revogada em 03/11/2026)",
         "Autorizacao de 23/10/2026 revogada em 03/11/2026. Substituida por rule_entrega_pr_para_main (abrir PR, sem merge automatico)."),
    rule("rule_deploy_status_github", "Deploy: status no GitHub depois dos testes",
         "Decisao do dono em 26/10/2026: push na main roda lint e testes e so entao dispara o Render. O resultado aparece nos checks e em Deployments production. Auto-Deploy do Render fica desligado. RENDER_API_KEY e RENDER_SERVICE_ID so nos secrets do GitHub."),
]
new_nodes += entrega_nodes
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in entrega_nodes]

asaas_config_nodes = [
    rule("rule_asaas_credencial_escape", "Asaas: normalizar escape inicial da chave sem expor segredo",
         "Remover aspas e espacos externos e barras de escape antes do $ inicial; preservar o restante da chave. Escape duplicado no .env local causava 401, confirmado no sandbox em 24/10/2026. Nunca gravar a chave completa em logs ou no repositorio."),
]
new_nodes += asaas_config_nodes
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in asaas_config_nodes]
for code_id in ["src_server_services_asaas", "tests_server_cobertura_asaas_test"]:
    impl[code_id] = impl.get(code_id, []) + ["rule_asaas_credencial_escape"]

asaas_findings = [
    rule("finding_asaas_cancelamento_divergente", "Asaas: defeito historico de cancelamento divergente corrigido no sandbox",
         "Diagnostico 24/10/2026: Asaas 401, site 200/canceled mas remoto ACTIVE. Correcao posterior com fila duravel, HTTP 202 pendente, worker e interface passou regressao real de 401, recuperacao, upgrade e seis crons concorrentes. Evidencias em docs/CORRECAO-CANCELAMENTO-ASAAS-2026-10-24.md. Validar deploy e configuracao definitiva antes de producao."),
    rule("finding_asaas_credencial_log_erro", "Asaas: vazamento historico de erro Axios corrigido com metadados controlados",
         "Injecao sandbox em 24/10/2026 mostrou access_token e chave deliberadamente invalida no log bruto. Sanitizacao posterior passou teste real HTTP 401 sem chave/headers no log. Nao compartilhar artefatos brutos antigos. Nao foi usada chave de producao."),
]
new_nodes += asaas_findings
new_edges += [edge("concept_regras_de_negocio", n["id"], "references") for n in asaas_findings]
new_edges += [edge("src_server_services_assinaturas", n["id"], "references") for n in asaas_findings]
new_edges += [edge("src_server_services_asaas_webhook", "finding_asaas_cancelamento_divergente", "references")]

cancelamento_nodes = [
    rule("concept_assinatura_banco_acesso_e_cobranca", "Assinatura: plano de acesso no banco nao comprova pagamento",
         "subscription_plan_code em veterinarios/clinicas/prestadores governa acesso; subscriptions registra recorrencia e trial_end. Active pode ser teste; cortesias legadas nao tem subscriptions. Veterinario pro legado corresponde ao nivel Starter; vet_pro/pro_plus ao superior. Prestador pro usa outra categoria. MCP prezaxlfnpzirpbaodns em 24/10/2026 confirmou esses estados e aplicou 20261024180000_asaas_cancelamentos com historicos Prisma/Supabase e RLS verificados, sem alterar planos. Evidencias em docs/PLANOS-E-MIGRACAO-SUPABASE-2026-10-24.md. Default legado pro foi corrigido para none em 24/10/2026 sem mudar contas existentes; plano de acesso nao comprova contratacao paga."),
    rule("rule_asaas_cancelamento_reconciliacao", "Asaas: fila duravel de cancelamento com lease e backoff",
         "asaas_cancelamentos registra pedido antes de HTTP; lease 2min, ate tres jobs por execucao, backoff 1min a 1h. GET antes de DELETE reconcilia resposta perdida. Transacoes curtas sem HTTP, lock por assinante; webhook e worker concluem atomicamente. Cron existente lembretes-whatsapp drena fila; cron/assinaturas dedicado aceita mesmo CRON_SECRET. Cron operacional obrigatorio; falhas persistentes exigem intervencao."),
    rule("rule_asaas_cancelamento_troca", "Asaas: trocar plano preserva obrigacao de cancelar recorrencia anterior",
         "Pagamento novo enfileira antigas como cancel_pending sem HTTP na transacao; acesso fica no novo plano. Recorrencia anterior so e considerada cancelada apos confirmacao remota e pode cobrar enquanto pendente. Contratar/trocar bloqueado 409 com fila pendente; pagamento tardio nao reativa assinatura em cancelamento, sem estorno automatico."),
    rule("rule_asaas_logs_seguros", "Asaas: logs com metadados controlados sem credencial ou dados pessoais",
         "Permitir somente codigo HTTP_nnn/TIMEOUT/ERRO_INTEGRACAO, status HTTP e id interno. Nunca erro Axios, corpo, headers, mensagem arbitraria, dados pessoais nem fragmentos de chave. Payload interno existente de webhook nao e impresso."),
    rule("rule_assinatura_interface_cancelar_retomar", "Assinatura: cancelar e retomar fatura na interface dos tres perfis",
         "Vet, clinica e prestador podem cancelar com confirmacao e reabrir a mesma fatura. Pendencia oculta fatura em encerramento, exibe aviso e consulta status a cada 10s; polling nao substitui cron. Nao anuncia cancelado antes da confirmacao remota."),
]
new_nodes += cancelamento_nodes
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in cancelamento_nodes]
cancelamento_impl = {
    "src_server_services_asaas_cancelamentos": ["rule_assinatura_cancelamento", "rule_asaas_cancelamento_reconciliacao", "rule_asaas_logs_seguros"],
    "src_server_services_assinaturas": ["rule_assinatura_cancelamento", "rule_asaas_cancelamento_troca", "rule_asaas_logs_seguros"],
    "src_server_services_asaas_webhook": ["rule_asaas_cancelamento_troca", "rule_assinatura_cancelamento"],
    "src_server_services_asaas": ["rule_asaas_logs_seguros"],
    "src_app_api_cron_assinaturas_route": ["rule_asaas_cancelamento_reconciliacao"],
    "src_app_api_cron_lembretes_whatsapp_route": ["rule_asaas_cancelamento_reconciliacao"],
    "src_components_assinatura_gerenciarassinatura": ["rule_assinatura_interface_cancelar_retomar"],
    "src_components_prestador_cardplano": ["rule_assinatura_interface_cancelar_retomar"],
    "src_components_assinatura_alterarplano": ["rule_assinatura_interface_cancelar_retomar"],
}
for code_id, rs in cancelamento_impl.items():
    impl[code_id] = list(dict.fromkeys(impl.get(code_id, []) + rs))

laboratorio_nodes = [
    rule("rule_veterinario_default_none_preserva_testes", "Veterinario: default none no banco sem rebaixar perfis existentes",
         "Novas insercoes de veterinarios sem plano explicito recebem none no PostgreSQL e Prisma, alinhado ao cadastro. Migracao 20261024200000_veterinario_plano_padrao_none altera somente DEFAULT, sem UPDATE. Aplicada via MCP prezaxlfnpzirpbaodns em 24/10/2026 com historicos Prisma/Supabase; perfil legado e de teste manual em producao conforme dono e teve plano preservado."),
    rule("rule_laboratorio_cadastro_sem_veterinarios", "Laboratorio: cadastro e exames sem veterinarios vinculados",
         "Laboratorio usa conta clinica e agenda exames sem criar nem vincular veterinarios. Cadastro inicia quantidade_vets em 0, nao em 1 ficticio; a contagem real e a dos vinculos. Exames continuam exigindo plano pago e RT aprovado, com veterinario_id nulo no agendamento. Dois tutores podem agendar exames avulsos do mesmo laboratorio respeitando capacidade por exame."),
    rule("rule_laboratorio_jornada_exames", "Centro de exames e laboratorio tem jornada de cadastro propria",
         "Perfil de atendimento escolhido no cadastro ou por contas antigas ao retomar ou editar. Centro seleciona areas diagnosticas, estrutura, horarios e convenios e conclui no painel de Exames. Catalogo de exames individuais fica no painel."),
    rule("rule_assinatura_clinica_sem_celular", "Clinica pode assinar sem celular no Asaas",
         "Telefone fixo e celular opcionais e separados. Asaas recebe phone para fixo e mobilePhone para celular. Avisos por e-mail dependem do canal habilitado. Assinatura com fixo e e-mail validada no sandbox."),
    rule("rule_laboratorio_link_preserva_encaminhamento", "Laboratorio: Agendar exame preserva encaminhamento e pet",
         "Do painel do tutor ao perfil da clinica e a /exames/:id, manter parametros encaminhamento e pet no link Agendar exame. Antes o segundo link descartava o contexto e perdia o vinculo. Sem encaminhamento, agendamento direto permanece. Backend valida aceite, tutor, pet e destino; parametros nao dao permissao. Regressao e2e confere agendamento_destino_id persistido e ausencia de veterinario vinculado."),
]
new_nodes += laboratorio_nodes
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in laboratorio_nodes]
new_edges += [edge("rule_veterinario_default_none_preserva_testes", "rule_assinatura_cortesia_legado", "references"), edge("rule_laboratorio_cadastro_sem_veterinarios", "rule_exames_modulo_da_clinica", "references")]
laboratorio_impl = {
    "src_server_services_veterinarios": ["rule_veterinario_default_none_preserva_testes"],
    "src_server_services_clinicas": ["rule_laboratorio_cadastro_sem_veterinarios", "rule_laboratorio_jornada_exames"],
    "src_app_signup_clinica_page": ["rule_laboratorio_jornada_exames", "rule_assinatura_clinica_sem_celular"],
    "src_app_onboarding_clinica_page": ["rule_laboratorio_jornada_exames"],
    "src_server_services_asaas": ["rule_assinatura_clinica_sem_celular"],
    "src_components_exames_secaoexamesclinica": ["rule_laboratorio_link_preserva_encaminhamento"],
    "src_app_clinicas_id_page": ["rule_laboratorio_link_preserva_encaminhamento"],
    "e2e_demandas_laboratorio_spec": [
        "rule_veterinario_default_none_preserva_testes",
        "rule_laboratorio_cadastro_sem_veterinarios",
        "rule_laboratorio_link_preserva_encaminhamento",
    ],
}
for code_id, rs in laboratorio_impl.items():
    impl[code_id] = list(dict.fromkeys(impl.get(code_id, []) + rs))

protecoes_nodes = [
    rule("rule_prestador_cota_aceite", "Prestador: cota consumida no aceite e liberada antes do inicio",
         "Dono decidiu em 24/10/2026: maximo 3 pendentes por tutor/prestador; pendente nao consome; aceite consome no mes de Brasilia; recusa/cancelamento anterior ao inicio libera sem reduzir outro mes. Remarcacao libera e exige novo aceite. Concorrencia serializada por prestador."),
    rule("rule_consulta_conclusao_exige_codigo", "Consulta: concluir exige inicio com codigo do tutor",
         "Dono exige inicio com codigo em todas as consultas agendadas; status em andamento e marcas de inicio/uso obrigatorios. Repeticao nao duplica efeitos."),
    rule("rule_cnpj_recuperacao_manual", "CNPJ: recuperacao exige administrador e comprovacao registrada",
         "Dono escolheu analise manual com prova de representacao e justificativa registrada; contato Asaas deve ser conferido/atualizado manualmente e confirmado antes da aprovacao. Recupera conta original preservando historico/plano, muda email, revoga sessoes/credenciais e exige reset inclusive antes de Google. Confirmar email nao prova representacao. Mascara nao muda identidade do CNPJ."),
    rule("rule_pet_arquivamento_preserva_historico", "Pet: arquivar preserva prontuario e permissoes",
         "Dono escolheu arquivamento, nunca cascade de historico pela interface. Arquivado nao recebe novos agendamentos; leitura historica preserva permissoes. Eliminacao definitiva por analise manual, sem presumir prazo juridico."),
    rule("rule_exames_cota_transacional", "Exames: limite mensal rechecado atomicamente na clinica",
         "Preserva 100/300/ilimitado por plano e mes da criacao em Brasilia. Sob a mesma trava da capacidade, reconsulta plano e uso antes de gravar. Duas reservas de tutores diferentes nao ultrapassam a ultima unidade; cancelamento libera a unidade daquele mes."),
]
new_nodes += protecoes_nodes
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in protecoes_nodes]
for code_id, rules in {
    "src_server_services_pedidos_prestador": ["rule_prestador_cota_aceite"],
    "src_server_services_cotas_prestador": ["rule_prestador_cota_aceite"],
    "src_server_services_pets": ["rule_pet_arquivamento_preserva_historico"],
    "src_app_api_pets_id_route": ["rule_pet_arquivamento_preserva_historico"],
    "src_server_services_exames": ["rule_exames_cota_transacional", "rule_pet_arquivamento_preserva_historico"],
    "src_server_services_recuperacao_cnpj": ["rule_cnpj_recuperacao_manual"],
    "src_app_api_veterinarios_agendamentos_id_concluir_route": ["rule_consulta_conclusao_exige_codigo"],
}.items():
    impl[code_id] = list(dict.fromkeys(impl.get(code_id, []) + rules))

especialidades_nodes = [
    rule("rule_especialidades_crud_admin", "Especialidades: CRUD restrito com inativacao e preservacao de vinculos",
         "Admin lista, cria, edita, inativa e reativa. Sem exclusao fisica. Inativas saem da selecao publica e nao recebem novos vinculos, mas vinculos historicos permanecem. Espacos normalizados e nomes sem duplicacao por caixa, inclusive inativos; trava transacional e revisao do estado completo impedem concorrencia e sobrescrita."),
    rule("rule_visual_padrao_site", "Visual: manter cores e padroes existentes do site",
         "Orientacao explicita do dono em 26/10/2026: sempre manter padrao do site, cores e componentes existentes. Usar tokens de marca e validar desktop/celular antes de subir."),
]
new_nodes += especialidades_nodes
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in especialidades_nodes]
for code_id, rs in {
    "src_server_services_admin_especialidades": ["rule_especialidades_crud_admin"],
    "src_server_services_especialidades": ["rule_especialidades_crud_admin"],
    "src_components_adminespecialidades_adminespecialidades": ["rule_especialidades_crud_admin", "rule_visual_padrao_site"],
}.items():
    impl[code_id] = list(dict.fromkeys(impl.get(code_id, []) + rs))

perfis_nodes = [
    rule("rule_perfis_individuais_mesmo_login", "Perfis: tutor, veterinario e prestador no mesmo login",
         "Decisao explicita do dono em 26/10/2026: troca explicita e propriedade verificada no servidor; clinica/laboratorio mantem login separado. Preservar IDs e dados; sem fusao automatica por email. Plano e aprovacao por perfil profissional; tutor gratuito."),
    rule("rule_domicilio_duracao_deslocamento", "Domicilio: duracao por modalidade e intervalo antes/depois",
         "Dono escolheu duracao configuravel por modalidade, domicilio inicial 60 min; deslocamento configuravel antes e depois, inicial 40 min. Entre consultas exigir maior intervalo sem somar. Manter grade cadastrada: fim 16h com 40 min oferece 17h na grade de meia hora. Toda a duracao precisa caber na grade; o tutor so ve inicios em que a consulta inteira cabe (ex.: 45 min some o ultimo bloco antes de intervalo ou fim do dia). Primeira consulta pode ser no inicio da grade com deslocamento anterior fora da grade, respeitando bloqueios e reservas. Snapshot preserva reservas existentes."),
    rule("rule_agenda_profissional_mesma_pessoa", "Agenda: impedir simultaneidade entre perfis da mesma pessoa",
         "Decisao do dono: reservas de veterinario e prestador do mesmo usuario nao se sobrepoem, inclusive pendentes e remarcacoes. Trava transacional comum por user_id. Disponibilidade falha fechada e nao revela paciente do outro perfil."),
    rule("rule_tutor_endereco_proprio", "Tutor: endereco residencial separado do profissional",
         "Endereco de tutor isolado do endereco profissional; consulta domiciliar preserva copia no agendamento. Proibir reserva e avaliacao do proprio perfil profissional."),
    rule("rule_domicilio_endereco_apos_aceite", "Domicilio: bairro no pedido e endereco completo apos o aceite",
         "Decisao do dono em 26/10/2026: profissional ve so o bairro enquanto a visita domiciliar esta pendente. Rua, numero e CEP aparecem depois do aceite. Tutor continua vendo o endereco completo. Remarcar esconde de novo ate novo aceite. Painel, avisos e Google Agenda do profissional seguem a mesma regra."),
    rule("rule_pedido_aceite_confirmacao_prestador", "Pedido: confirmacao do aceite tambem para o prestador",
         "Decisao do dono em 26/10/2026: ao aceitar, o prestador recebe 'Pedido confirmado' no sino e por e-mail (respeita notificar_email) como lembrete, com servico, pet, horario, endereco completo e valor. Codigo de inicio fica so com o tutor. Sem WhatsApp extra. Os e-mails de pedido e a confirmacao da consulta usam o mesmo layout do esqueci a senha, com cabecalho laranja."),
]
new_nodes += perfis_nodes
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in perfis_nodes]
for code_id, rs in {
    "src_server_services_perfis": ["rule_perfis_individuais_mesmo_login"],
    "src_server_auth_session": ["rule_perfis_individuais_mesmo_login", "rule_tutor_endereco_proprio"],
    "src_server_services_agenda_profissional": ["rule_domicilio_duracao_deslocamento", "rule_agenda_profissional_mesma_pessoa"],
    "src_server_services_agenda_lock": ["rule_agenda_profissional_mesma_pessoa"],
    "src_server_services_pedidos_prestador": ["rule_agenda_profissional_mesma_pessoa", "rule_tutor_endereco_proprio", "rule_domicilio_endereco_apos_aceite", "rule_pedido_aceite_confirmacao_prestador"],
    "src_app_api_agendamentos_route": ["rule_domicilio_duracao_deslocamento", "rule_tutor_endereco_proprio", "rule_domicilio_endereco_apos_aceite"],
    "src_server_services_veterinario_dashboard": ["rule_domicilio_endereco_apos_aceite"],
    "src_server_services_consulta_domicilio": ["rule_domicilio_endereco_apos_aceite"],
    "src_lib_endereco_domicilio": ["rule_domicilio_endereco_apos_aceite"],
    "src_server_services_google_calendar": ["rule_domicilio_endereco_apos_aceite"],
    "src_server_services_whatsapp_notificacoes": ["rule_domicilio_endereco_apos_aceite"],
    "src_app_api_veterinarios_agendamentos_id_aceitar_route": ["rule_domicilio_endereco_apos_aceite"],
    "src_app_dashboard_veterinario_components_aceitardomicilio": ["rule_domicilio_endereco_apos_aceite", "rule_visual_padrao_site"],
    "src_components_agendaconfig_agendaconfig": ["rule_domicilio_duracao_deslocamento", "rule_visual_padrao_site"],
    "src_lib_horarios": ["rule_domicilio_duracao_deslocamento"],
    "src_lib_agenda_tutor": ["rule_domicilio_duracao_deslocamento"],
    "src_app_veterinario_id_page": ["rule_domicilio_duracao_deslocamento"],
    "src_app_clinicas_id_page": ["rule_domicilio_duracao_deslocamento"],
    "src_app_perfis_page": ["rule_perfis_individuais_mesmo_login", "rule_visual_padrao_site"],
}.items():
    impl[code_id] = list(dict.fromkeys(impl.get(code_id, []) + rs))

freemium_nodes = [
    rule("rule_contato_oficial_email", "Contato: e-mail oficial confirmado pelo dono",
         "Decisao explicita de 27/10/2026: contato@lincepet.com.br e o e-mail de contato da LincePet. SITE.email alimenta o mailto da pagina /contato. Configurar o link nao cria a caixa, nao valida entrega e nao define responsavel pelo atendimento. WhatsApp de suporte continua sem numero confirmado."),
    rule("rule_whatsapp_fora_oferta_v1", "V1: WhatsApp automatico adiado; manual permanece",
         "Decisao do dono em 27/10/2026, esclarecida no mesmo dia: so a automacao pelo numero da Lince Pet fica fora da v1. Retirar promessa dos planos, home, ajuda e textos legais de envio automatico. Aviso manual Avisar tutor e preferencia/opt-out permanecem. Preservar historico/backend; producao segue em log. Automacao possivel na v2. Pendencias em docs/PENDENCIAS-V1-2026-10-27.md."),
    rule("rule_oferta_individual_v1_v2", "Oferta individual: Gratuito e Pro na v1; Starter e financeiro na v2",
         "Decisao explicita do dono em 27/10/2026: Starter fora da oferta inicial e de novas contratacoes via API. V1: free 5 agendamentos/mes e Pro ilimitado, veterinario R$59,90 e prestador R$59,00 mensais. Acessos, IDs, cortesias e assinaturas existentes preservados. Gestao financeira e retorno do Starter na v2; diferenciacao e precos futuros pendentes. Nao anunciar financeiro nem dashboard avancado agora. Clinicas/exames separados, inclusive codigo starter da Pequena e teste de 14 dias."),
    rule("rule_cadastro_comparacao_gratuito_pro", "Cadastro: comparar Gratuito e Pro antes da escolha, com identidade visual do site",
         "Decisao explicita do dono em 27/10/2026: cadastro vet e prestador exibe comparacao e preco do banco; Gratuito inicial. Selecionar Pro nao cobra. Conta criada antes do resumo e aceite mensal explicito; apenas confirmar chama assinatura e pagamento Asaas. Usuario pode seguir no Gratuito sem contratar. Falha de cobranca nao repete registro. Preservar estilo, fontes, cores e icones do site; verificar desktop e celular."),
    rule("rule_freemium_individual_cinco", "Freemium: 5 agendamentos mensais por perfil individual",
         "Decisao do dono em 27/10/2026: veterinarios e prestadores comecam em free (5/mes); clinicas e exames excluidos. Reserva vet consome ao criar; prestador no aceite. Mes calendario de Brasilia do evento, nao da consulta. Cota compartilhada entre locais/servicos, separada por perfil; nao limita nem rebaixa cortesias e planos pagos."),
    rule("rule_freemium_transacao_cancelamento", "Freemium: trava da cota e devolucao ao mes original",
         "Sexto consumo recusado dentro da transacao sob trava por assinante. Cancelar antes de iniciar libera uma unica vez no mes original; nunca credita outro mes. Virada mensal sem reset destrutivo ou escrita em GET. Agenda/historico permanecem acessiveis mesmo sem cota."),
    rule("rule_admin_profissoes", "Admin: profissões editaveis com inativacao e preservacao do historico",
         "Somente admin cria/edita nome, descricao e ordem, ativa/inativa logicamente. Revisao impede sobrescrita concorrente, nomes/slug duplicados recusados. Slug imutavel; modalidade nao muda com prestadores vinculados. Inativas saem das novas adesoes; perfis e pedidos existentes preservados. Seed nao sobrescreve admin."),
    rule("rule_admin_planos_saude", "Admin: catalogo de planos de saude pet separado da assinatura",
         "Decisao do dono em 27/10/2026: criar/editar nome e descricao, ativar/inativar logicamente convenios pet. Somente admin, revisao contra edicao concorrente e nomes duplicados recusados. Inativo sai de novas selecoes; vinculos/historico de vets e clinicas preservados e visiveis na edicao. Backend verifica novas associacoes sob trava de leitura. Catalogo nao comprova cobertura nem credenciamento."),
    rule("rule_assinatura_preco_confirmado", "Contratacao: preco mensal e primeira fatura antes de confirmar",
         "Mostrar nome, preco do catalogo, recorrencia, primeira fatura e condicoes antes de iniciar assinatura. Aceite explicito do valor; backend recusa preco desatualizado antes do Asaas; selecionar nao cria cobranca. V1 oferece Gratuito e Pro; Starter e gestao financeira ficam para v2. Cadastro compara planos e preco antes da escolha; Pro exige confirmacao separada apos criar conta, sem cobrar ao selecionar."),
]
freemium_nodes += [
    rule("rule_whatsapp_manual_v1", "V1: aviso manual pelo WhatsApp do profissional",
         "Decisao do dono em 27/10/2026, confirmada no mesmo dia: consultas vet/clinica, pedidos do prestador e exames oferecem Avisar tutor pelo WhatsApp sem exigir Pro. Destino e o telefone do tutor; respeita opt-out e telefone oculto. Abre wa.me com texto operacional para envio humano; nao envia sozinho nem comprova entrega. Sem telefone valido explica indisponibilidade. Complementa e-mail e sino; automacao continua adiada. Decisao posterior: consultas veterinarias nao ganham nova etapa de aceite/recusa manual. Omitir a linha de situacao para pendente/aguardando, sem prometer confirmacao nem alterar status persistidos. Preservar cancelamento/realizacao, regras de pedidos do prestador e aceite especifico de domicilio."),
]
freemium_nodes += [rule("rule_pagamento_navegacao", "Pagamento: nova aba, retorno automatico e estado confirmado no backend",
    "Decisao do dono em 27/10/2026: manter LincePet aberta e abrir pagamento por clique direto em nova aba, via /pagamento/abrir. POST autenticado seleciona fatura do titular e configura somente callback, sem criar cobranca ou alterar valor/status. Aceitar apenas HTTPS do dominio Asaas. Novas assinaturas tambem levam autoRedirect=true para /pagamento/retorno, origem NEXT_PUBLIC_APP_URL ou lincepet.com.br correspondente ao cadastro Asaas. Retorno consulta banco; URL de sucesso nao comprova pagamento. Plano ativo segue automaticamente para painel/onboarding; boleto aguarda compensacao. Aba original atualiza ao foco; leitura serial por ate 2 minutos, retomavel, com opcao manual. Polling usa incluir_fatura=0 e nao chama Asaas. Webhook permanece responsavel pela ativacao. Falha permite retomar a mesma fatura.")]
new_nodes += freemium_nodes
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in freemium_nodes]
new_edges += [edge("rule_whatsapp_manual_v1", "rule_whatsapp_fora_oferta_v1", "references")]
for code_id, rs in {
    "src_server_services_assinaturas_checkout": ["rule_pagamento_navegacao"],
    "src_server_services_asaas": ["rule_pagamento_navegacao"],
    "src_app_pagamento_abrir_page": ["rule_pagamento_navegacao"],
    "src_app_pagamento_retorno_page": ["rule_pagamento_navegacao"],
    "src_components_assinatura_linkpagamento": ["rule_pagamento_navegacao"],
    "src_components_tutorcontact_whatsappmanual": ["rule_whatsapp_manual_v1"],
    "src_lib_whatsapp_manual": ["rule_whatsapp_manual_v1"],
    "src_components_tutorcontact_tutorcontact": ["rule_whatsapp_manual_v1"],
    "src_components_prestador_painelpedidos": ["rule_whatsapp_manual_v1"],
    "src_components_exames_agendaexames": ["rule_whatsapp_manual_v1"],
    "src_components_preferenciasnotificacao_preferenciasnotificacao": ["rule_whatsapp_manual_v1", "rule_whatsapp_fora_oferta_v1"],
    "src_app_termos_de_uso_page": ["rule_whatsapp_fora_oferta_v1"],
    "src_app_politica_de_privacidade_page": ["rule_whatsapp_fora_oferta_v1"],
    "src_config_planos": ["rule_oferta_individual_v1_v2", "rule_whatsapp_fora_oferta_v1"],
    "src_config_site": ["rule_contato_oficial_email"],
    "src_app_contato_page": ["rule_contato_oficial_email", "rule_whatsapp_fora_oferta_v1"],
    "src_components_home_platformfeatures_platformfeatures": ["rule_whatsapp_fora_oferta_v1"],
    "src_app_ajuda_page": ["rule_whatsapp_fora_oferta_v1"],
    "src_server_services_assinatura_regras": ["rule_oferta_individual_v1_v2"],
    "src_components_assinatura_planocadastro": ["rule_cadastro_comparacao_gratuito_pro", "rule_assinatura_preco_confirmado", "rule_visual_padrao_site"],
    "src_app_signup_veterinario_components_veterinariosignup": ["rule_cadastro_comparacao_gratuito_pro"],
    "src_app_signup_prestador_page": ["rule_cadastro_comparacao_gratuito_pro"],
    "src_server_services_cotas_veterinario": ["rule_freemium_individual_cinco", "rule_freemium_transacao_cancelamento"],
    "src_server_services_cotas_prestador": ["rule_freemium_individual_cinco", "rule_freemium_transacao_cancelamento"],
    "src_server_services_subscription": ["rule_freemium_individual_cinco"],
    "src_server_services_admin_profissoes": ["rule_admin_profissoes"],
    "src_server_services_admin_planos_saude": ["rule_admin_planos_saude"],
    "src_server_services_planos_saude": ["rule_admin_planos_saude"],
    "src_components_adminplanossaude_adminplanossaude": ["rule_admin_planos_saude"],
    "src_components_adminprofissoes_adminprofissoes": ["rule_admin_profissoes"],
    "src_components_assinatura_resumocontratacao": ["rule_assinatura_preco_confirmado"],
}.items():
    impl[code_id] = list(dict.fromkeys(impl.get(code_id, []) + rs))

grade_ux_nodes = [
    rule("rule_grade_edicao_intervalo_24h", "Grade: marcar bloco a bloco, intervalo Das/Ate ou aberto 24h",
         "Decisao do dono: editar a grade semanal (perfil e onboarding de vet/clinica/domicilio) sem clicar em cada bloco de 30 min. Opcoes: clique unitario, intervalo Das/Ate com fim exclusivo (igual ao bloqueio) e Aberto 24h; atalho Todos os dias 24h na grade semanal. Persistencia continua sendo lista de HH:mm por dia."),
]
new_nodes += grade_ux_nodes
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in grade_ux_nodes]
for code_id, rs in {
    "src_lib_grade_horarios": ["rule_grade_edicao_intervalo_24h"],
    "src_components_gradehorarios_gradediaeditor": ["rule_grade_edicao_intervalo_24h", "rule_visual_padrao_site"],
    "src_components_gradehorarios_gradesemanaleditor": ["rule_grade_edicao_intervalo_24h", "rule_visual_padrao_site"],
    "src_components_agendaconfig_agendaconfig": ["rule_grade_edicao_intervalo_24h"],
    "src_app_dashboard_veterinario_perfil_page": ["rule_grade_edicao_intervalo_24h"],
    "src_app_dashboard_clinica_perfil_page": ["rule_grade_edicao_intervalo_24h"],
    "src_app_onboarding_page": ["rule_grade_edicao_intervalo_24h"],
    "src_app_onboarding_clinica_page": ["rule_grade_edicao_intervalo_24h"],
}.items():
    impl[code_id] = list(dict.fromkeys(impl.get(code_id, []) + rs))

planos_cat_nodes = [
    rule("rule_clinica_plano_categorias_aceitas", "Clinica: categorias aceitas por plano de saude",
         "Decisao do dono: cada clinica aceita faixas/categorias diferentes do mesmo plano (ex. Pet Top Diamante/Premium/Gold; EuPet Premium/Super/Safety). No onboarding/perfil, ao marcar o plano preenche clinica_planos.categorias_aceitas (texto livre). Tutor ve Plano — categorias no perfil e no card; filtro de explorar continua so pela marca. Escopo clinica; vet individual fora deste escopo."),
]
new_nodes += planos_cat_nodes
new_edges += [edge("concept_regras_de_negocio", n["id"]) for n in planos_cat_nodes]
for code_id, rs in {
    "src_lib_planos_saude": ["rule_clinica_plano_categorias_aceitas"],
    "src_server_services_clinicas": ["rule_clinica_plano_categorias_aceitas"],
    "src_app_api_clinicas_onboarding_step5_route": ["rule_clinica_plano_categorias_aceitas"],
    "src_app_onboarding_clinica_page": ["rule_clinica_plano_categorias_aceitas"],
    "src_app_dashboard_clinica_perfil_page": ["rule_clinica_plano_categorias_aceitas"],
    "src_app_clinicas_id_page": ["rule_clinica_plano_categorias_aceitas"],
    "src_app_explorar_page": ["rule_clinica_plano_categorias_aceitas"],
}.items():
    impl[code_id] = list(dict.fromkeys(impl.get(code_id, []) + rs))

for code_id, rs in impl.items():
    new_edges += [edge(code_id, r, "implements") for r in rs]

new_ids = {n["id"] for n in new_nodes}
nodes = [n for n in doc_nodes if n["id"] not in new_ids] + new_nodes
edge_keys = {(e["source"], e["target"], e["relation"]) for e in doc_edges}
edges = doc_edges + [e for e in new_edges if (e["source"], e["target"], e["relation"]) not in edge_keys]
hyperedges = [h for h in g.get("hyperedges", []) if h.get("source_file") == DOC]

saved = save_semantic_cache(nodes, edges, hyperedges, root=Path("."), allowed_source_files=[DOC])
print("cached files:", saved)

G = build_merge([{"nodes": nodes, "edges": edges, "hyperedges": hyperedges}], graph_path=graph_path, root=".")
G.graph["hyperedges"] = hyperedges
# O merge recalcula/reordena comunidades. Esta extração só altera regras de negócio;
# preserve a análise de código e a ordem anteriores para evitar ruído no diff.
regras = {n["id"]: n for n in nodes}
ids_anteriores = {n["id"] for n in g["nodes"]}
g["nodes"] = [
    {**n, **{k: v for k, v in regras[n["id"]].items() if k not in ("community", "community_name")}}
    if n["id"] in regras else n for n in g["nodes"]
]
g["nodes"] += [{"id": id_, **attrs} for id_, attrs in G.nodes(data=True) if id_ not in ids_anteriores]
def chave(e):
    return tuple(sorted((str(e["source"]), str(e["target"])))) + (e.get("relation"),)
chaves = {chave(e) for e in g["links"]}
for e in edges:
    if chave(e) not in chaves:
        g["links"].append(e)
        chaves.add(chave(e))
graph_path.write_text(json.dumps(g, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("nodes:", G.number_of_nodes(), "edges:", G.number_of_edges())
