# Esboço — Padronização dos slides do Status Report

**Reunião:** coordenação  
**Objetivo:** definir um **padrão mínimo** de slides (o que é essencial x opcional), para o gerador automático e para o trabalho semanal não virar exceção por coordenadora/cliente.

---

## 1. Por que isso importa

Hoje cada Status Report parece seguir um conjunto diferente de slides.  
Sem padrão:

- fica difícil automatizar;
- cada coordenadora mantém um “modelo mental” próprio;
- qualidade e comparação entre clientes caem;
- o time de tech não sabe o que é obrigatório vs. caso isolado.

**Pergunta-chave para a coordenação:**  
> Quais slides são realmente essenciais em **todo** Status Report?

---

## 2. Inventário de slides (o que já vimos + novos)

### Já conhecidos / tratados no gerador (ou em discussão)

| Slide | Situação atual | Observação |
|---|---|---|
| Capa / identificação do cliente | Em uso | Dados básicos do relatório |
| Controle de Horas | **No gerador** | Previsto x realizado por função/mês |
| Cronograma (resumido) | **No gerador** | Hierarquia de etapas EL |
| Projeto Funcional (concluídos / andamento / pendentes) | **No gerador** | Link cadastrado na aba Cadastros (Postgres) + planilha PF |
| Auditoria Técnica – Registros | **Caso isolado** | Só 116 HSVP (ver doc auxiliar) |

### Encontrados novos (Status Report da Jordana)

| Slide | Onde apareceu | Situação |
|---|---|---|
| Gestão de riscos | Jordana | Novo — não está no gerador |
| Assuntos gerais | Jordana | Novo — não está no gerador |
| Equipes e papéis | Jordana | Novo — não está no gerador |
| Alvos | Jordana | Novo — não está no gerador |

> Espaço para incluir outros slides que forem aparecendo nas aberturas:

| Slide | Coordenadora / cliente | Essencial? (a preencher) |
|---|---|---|
| | | |
| | | |
| | | |

---

## 3. Classificação pedida à coordenação

Para **cada** slide da lista, marcar:

| Código | Significado |
|---|---|
| **E** | Essencial — deve existir em todo Status Report |
| **C** | Condicional — só em alguns clientes/projetos (definir regra) |
| **O** | Opcional — coordenadora decide |
| **N** | Não usar / descontinuar |

### Matriz (preencher na reunião)

| Slide | E / C / O / N | Regra (se C) | Fonte dos dados |
|---|---|---|---|
| Capa | | | |
| Controle de Horas | | | |
| Cronograma | | | |
| Projeto Funcional | | | |
| Auditoria Técnica | | Só HSVP? | |
| Gestão de riscos | | | |
| Assuntos gerais | | | |
| Equipes e papéis | | | |
| Alvos | | | |
| _(outros)_ | | | |

---

## 4. Dúvidas para alinhar

### 4.1 Padronização dos dados
- Encontramos slides com **apresentação de dados diferente** (layout, colunas, granularidade).
- **Como fica o padrão dos dados?** Existe um modelo “oficial” da GHR?
- Se cada coordenadora monta do seu jeito, o que prevalece: o modelo da pasta, o do cliente ou um template único?

### 4.2 Como padronizar na prática
Proposta de discussão:

1. **Um template mestre** com slides essenciais fixos.  
2. Slides condicionais só entram se houver marcador/regra (ex.: Auditoria Técnica → HSVP).  
3. Textos livres (Assuntos gerais, Alvos, etc.) — se forem essenciais, definir **estrutura mínima** (título + 3–5 bullets / tabela padrão).  
4. Tudo que for “print solto” precisa de **fonte** (ERP, planilha, texto manual).

### 4.3 Quem realmente precisa de Status Report?
- Não foi possível identificar slides de Status Report em **outros projetos/coordenadoras** com a mesma clareza.
- **Quais coordenadoras precisam gerar Status Report?**
- Existe lista oficial (aba Coord + calendário) completa e atualizada?
- Clientes sem evento “Status Report” no calendário entram ou não?

---

## 5. Proposta de padrão mínimo (rascunho para validar)

Sugestão inicial para debate (não é decisão):

**Núcleo essencial (todo relatório)**
1. Capa  
2. Controle de Horas  
3. Cronograma resumido  
4. Projeto Funcional (quando houver planilha)

**Condicional / sob demanda**
- Auditoria Técnica → somente clientes autorizados (hoje: HSVP)

**A classificar com a coordenação (Jordana e demais)**
- Gestão de riscos  
- Assuntos gerais  
- Equipes e papéis  
- Alvos  

Se esses 4 forem essenciais, entram no template mestre; se forem estilo da Jordana, ficam como **opcional** ou **modelo da coordenadora**.

---

## 6. Decisões esperadas ao fim da reunião

- [ ] Lista oficial de slides **essenciais**
- [ ] Lista de slides **condicionais** + regra por cliente
- [ ] Lista de slides que **não** serão automatizados (permanecem manuais ou saem)
- [ ] Lista de coordenadoras que usam Status Report
- [ ] Um template mestre único vs. variações por coordenadora

---

## 7. Anotações da reunião

| Ponto | Resposta |
|---|---|
| Template mestre único? | |
| Coordenadoras oficiais | |
| Gestão de riscos = E/C/O/N | |
| Assuntos gerais = E/C/O/N | |
| Equipes e papéis = E/C/O/N | |
| Alvos = E/C/O/N | |
| Próximo passo / dono | |

---

*Documento auxiliar para levantamento. Ir preenchendo conforme novos Status Reports forem abertos.*
