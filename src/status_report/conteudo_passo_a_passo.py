"""Conteudo do passo a passo exibido na GUI."""

from __future__ import annotations

PASSOS: list[dict[str, object]] = [
    {
        "titulo": "1. Acesso e VPN",
        "corpo": (
            "Antes de abrir o app:\n"
            "• Conecte a VPN da GHR (precisa de Postgres e Oracle)\n"
            "• Confirme que seu usuário existe na aba Admin do aplicativo\n"
            "• Faça login com o nome de usuário cadastrado (sem senha)"
        ),
    },
    {
        "titulo": "2. Cadastre-se na planilha de coordenadoras",
        "corpo": (
            "Na planilha principal, aba Coord_Status_Report, confirme sua linha:\n"
            "• Coordenadora — o mesmo nome que você digita no app\n"
            "• Ativo — TRUE\n"
            "• E-mail — seu e-mail corporativo GHR (o Calendar usado na busca)\n\n"
            "Sem essa linha ativa, o app não encontra sua agenda."
        ),
    },
    {
        "titulo": "3. Cadastre o cliente",
        "corpo": (
            "Na planilha principal, aba Clientes:\n"
            "• Código do cliente — o mesmo número do evento (ex.: 101)\n"
            "• Nome curto — aparece na lista e no arquivo\n"
            "• ID completo — texto de apoio\n"
            "• Ativo — TRUE\n\n"
            "O código é o que cruza o evento do Calendar com o cadastro."
        ),
    },
    {
        "titulo": "4. Cadastre as fontes no app (aba Cadastros)",
        "corpo": (
            "Para cada projeto (código XXXX-YY, ex.: 0020-26), cadastre os links "
            "na aba Cadastros do aplicativo:\n\n"
            "• Projeto Funcional — planilha PF\n"
            "• Alvos — planilha semanal de Alvos\n"
            "• Gestão de riscos — planilha de riscos\n"
            "• Ações semanais — planilha de ações\n"
            "• Equipes e papéis — planilha de equipes\n"
            "• Pastas dos clientes — pasta Drive do cliente (opcional, backup)\n\n"
            "O app casa pelo código do projeto (XXXX-YY), não pelo código do cliente.\n"
            "Compartilhe as planilhas com o usuário Google delegado (leitura)."
        ),
    },
    {
        "titulo": "5. Crie o evento no Google Calendar",
        "corpo": (
            "No seu Calendar, no dia do Status Report, crie um evento cujo título "
            "comece com Status Report e contenha o código do cliente.\n\n"
            "Formatos aceitos (exemplos):\n"
            "• Status Report - 101 - Copel - SupCon\n"
            "• Status report-131-ID: 0078-25-HONORP SUPCON\n\n"
            "Checklist:\n"
            "• Começa com “Status Report” / “Status report”\n"
            "• Tem o código do cliente (ex.: 101)\n"
            "• Está no dia correto e no calendário do seu e-mail cadastrado"
        ),
    },
    {
        "titulo": "6. Abra o app e informe nome + data",
        "corpo": (
            "Na aba Gerar:\n"
            "• Confira o nome da coordenadora (igual à planilha)\n"
            "• Informe a data DD/MM/AAAA (ou clique em Hoje)\n"
            "• Clique em Buscar clientes"
        ),
    },
    {
        "titulo": "7. Selecione o projeto e os slides",
        "corpo": (
            "Para cada cliente listado:\n"
            "• Escolha o projeto no seletor (vem do ERP)\n"
            "• Marque/desmarque os slides desejados "
            "(Índice, Controle de Horas, Cronograma, PF, Alvos, Riscos, "
            "Ações, Equipes, Assuntos gerais)\n\n"
            "Sem projeto selecionado, Controle de Horas e Cronograma não são gerados.\n"
            "Se marcar Assuntos gerais, o app pede o texto na hora de gerar "
            "(deixe em branco para omitir o slide)."
        ),
    },
    {
        "titulo": "8. Gere o Status Report",
        "corpo": (
            "Clique em Gerar Status Reports e acompanhe o painel Acompanhamento.\n\n"
            "O arquivo fica na pasta de saída do Drive:\n"
            "Coordenadora / AAAA-MM-DD / Status Report - <cliente> - <projeto> - <data>\n\n"
            "Se a pasta do cliente estiver cadastrada, também é feita uma cópia lá.\n"
            "Se o download local estiver ativo, PDF e PPTX saem em Downloads."
        ),
    },
]

CHECKLIST: list[str] = [
    "VPN GHR conectada",
    "Usuário cadastrado no app (aba Admin) e login ok",
    "Nome e e-mail ativos na aba Coord_Status_Report",
    "Cliente ativo com código correto na aba Clientes",
    "Links do projeto cadastrados em Cadastros (PF / Alvos / Riscos / Ações / Equipes)",
    "Planilhas compartilhadas com o usuário Google delegado",
    "Evento Status Report no Calendar no dia certo (com o código do cliente)",
    "Nome + data corretos no app → Buscar clientes",
    "Projeto ERP selecionado para cada cliente",
    "Slides desejados marcados (e texto de Assuntos gerais, se for usar)",
]

PROBLEMAS: list[tuple[str, str]] = [
    (
        "Não conecta / banco indisponível",
        "Conecte a VPN da GHR e tente de novo.",
    ),
    (
        "Coordenadora não encontrada",
        "Confira o nome na aba Coord_Status_Report e se Ativo = TRUE.",
    ),
    (
        "Nenhum cliente na busca",
        "Confira o evento no Calendar no dia informado, se o título começa com "
        "Status Report e se o código do cliente está no título e na aba Clientes.",
    ),
    (
        "Seletor de projeto vazio",
        "O app não achou o cliente no ERP. Confira o código do cliente e se "
        "há projetos ativos no Oracle para esse cliente.",
    ),
    (
        "Sem Controle de Horas / Cronograma",
        "Selecione o projeto no combo antes de gerar e confira se ele está ativo no ERP.",
    ),
    (
        "Sem tabelas de PF / Alvos / Riscos / Ações / Equipes",
        "Cadastre o código XXXX-YY + link na aba Cadastros correspondente "
        "e confira se a planilha está acessível ao usuário Google delegado.",
    ),
    (
        "Assuntos gerais vazio ou omitido",
        "Marque o slide, cole o texto no popup ao gerar, ou deixe em branco "
        "para omitir de propósito.",
    ),
    (
        "Capa com texto estranho",
        "A capa usa o projeto selecionado (ou o cadastro). Confira a seleção do projeto.",
    ),
]

O_QUE_GERA: list[str] = [
    "Capa (sempre) e Índice (opcional)",
    "Controle de Horas e Cronograma (com projeto ERP selecionado)",
    "Projeto Funcional — Concluídos, Pendentes e Em andamento",
    "Alvos, Gestão de riscos, Ações semanais, Equipes e papéis",
    "Assuntos gerais (texto colado na geração)",
    "Review e Obrigada (e-mail da coordenadora)",
]
