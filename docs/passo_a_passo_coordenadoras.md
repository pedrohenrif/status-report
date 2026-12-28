# Como gerar o Status Report — Guia da Coordenadora

Este guia explica, na ordem correta, o que você precisa preparar e como usar o aplicativo.

---

## Visão geral

1. Conectar VPN e fazer login no app  
2. Confirmar cadastro na planilha de coordenadoras  
3. Cadastrar o cliente  
4. Cadastrar os links do projeto na aba Cadastros  
5. Criar o evento no Google Calendar  
6. Buscar clientes, selecionar projeto e slides  
7. Gerar o Status Report  

---

## Passo 1 — Acesso e VPN

- Conecte a **VPN da GHR** (Postgres + Oracle).  
- Seu usuário precisa existir na aba **Admin** do aplicativo.  
- Faça login com o **nome de usuário** (sem senha).

---

## Passo 2 — Cadastre-se na planilha de coordenadoras

Aba **`Coord_Status_Report`** da planilha principal:

| Coluna | O que colocar | Exemplo |
|--------|---------------|---------|
| Coordenadora | Seu nome (como digita no app) | `Tamyres` |
| Ativo | `TRUE` | `TRUE` |
| E-mail | E-mail corporativo GHR | `tamyresantunes@ghr.com.br` |

O nome no app precisa bater com essa aba. O e-mail é o Calendar usado na busca.

---

## Passo 3 — Cadastre o cliente

Aba **`Clientes`**:

| Coluna | O que colocar | Exemplo |
|--------|---------------|---------|
| Código do cliente | Número do evento | `101` |
| Nome curto | Nome na lista/arquivo | `101-Copel` |
| ID completo | Texto de apoio | `101-Copel` |
| Ativo | `TRUE` | `TRUE` |

O **código** cruza o evento do Calendar com o cadastro.

---

## Passo 4 — Cadastre as fontes no app (aba Cadastros)

Para cada projeto (`XXXX-YY`, ex.: `0020-26`), cadastre os links:

| Aba Cadastros | O que cadastrar |
|---------------|-----------------|
| Projeto Funcional | Link da planilha PF |
| Alvos | Link da planilha de Alvos |
| Gestão de riscos | Link da planilha de riscos |
| Ações semanais | Link da planilha de ações |
| Equipes e papéis | Link da planilha de equipes |
| Pastas dos clientes | Pasta Drive do cliente (opcional) |

O app casa pelo **código do projeto**, não pelo código do cliente.  
Compartilhe as planilhas com o usuário Google delegado (leitura).

---

## Passo 5 — Crie o evento no Google Calendar

No **seu** Calendar, no dia do Status Report, crie um evento cujo título comece com `Status Report` e contenha o **código do cliente**.

Exemplos aceitos:

```text
Status Report - 101 - Copel - SupCon
Status report-131-ID: 0078-25-HONORP SUPCON
```

Checklist:

- [ ] Começa com `Status Report` / `Status report`
- [ ] Tem o código do cliente
- [ ] Está no dia correto
- [ ] Está no calendário do e-mail cadastrado em `Coord_Status_Report`

---

## Passo 6 — Abra o app e busque os clientes

1. Aba **Gerar**  
2. Confira o nome da coordenadora  
3. Informe a data (`DD/MM/AAAA` ou **Hoje**)  
4. Clique em **Buscar clientes**

---

## Passo 7 — Selecione o projeto e os slides

Para cada cliente:

1. Escolha o **projeto** no seletor (ERP)  
2. Marque/desmarque os slides: Controle de Horas, Cronograma, PF, Alvos, Riscos, Ações, Equipes, Assuntos gerais  

Sem projeto selecionado → **sem Controle de Horas / Cronograma**.  
Se marcar **Assuntos gerais**, o app pede o texto na hora de gerar (em branco = omite o slide).

---

## Passo 8 — Gere o Status Report

1. Clique em **Gerar Status Reports**  
2. Acompanhe o painel **Acompanhamento**  
3. O arquivo fica em:

```text
Pasta de saída/
└── <Coordenadora>/
    └── AAAA-MM-DD/
        └── Status Report - <cliente> - <projeto> - <AAAA-MM-DD>
```

Se a pasta do cliente estiver cadastrada, também há cópia lá.  
Com download local ativo, PDF/PPTX saem em Downloads.

---

## Checklist rápido

| # | Item |
|---|------|
| 1 | VPN conectada |
| 2 | Usuário no Admin + login ok |
| 3 | Nome/e-mail ativos em `Coord_Status_Report` |
| 4 | Cliente ativo com código correto |
| 5 | Links em Cadastros (PF / Alvos / Riscos / Ações / Equipes) |
| 6 | Planilhas compartilhadas com o usuário delegado |
| 7 | Evento no Calendar no dia certo |
| 8 | Projeto ERP selecionado |
| 9 | Slides marcados (+ texto de Assuntos, se usar) |

---

## Problemas comuns

| Situação | O que verificar |
|----------|-----------------|
| Banco indisponível | VPN |
| Coordenadora não encontrada | `Coord_Status_Report` + Ativo = TRUE |
| Nenhum cliente na busca | Evento, título `Status Report`, código na aba Clientes |
| Seletor de projeto vazio | Código do cliente / projetos ativos no ERP |
| Sem CH / Cronograma | Projeto selecionado no combo |
| Sem PF / Alvos / Riscos / Ações / Equipes | Cadastros + compartilhamento da planilha |
| Assuntos gerais vazio | Texto no popup (ou deixe em branco para omitir) |

---

## O que o relatório pode gerar

- Capa e Índice  
- Controle de Horas e Cronograma (com projeto ERP)  
- Projeto Funcional (Concluídos / Pendentes / Em andamento)  
- Alvos, Gestão de riscos, Ações semanais, Equipes e papéis  
- Assuntos gerais  
- Review e Obrigada  

---

*Documento para uso das coordenadoras GHR. Em caso de dúvida, fale com o time de tecnologia.*
