# Esboço — Auditoria Técnica (caso isolado)

**Reunião:** coordenação · Status Report  
**Cliente em questão:** 116 HSVP  
**Objetivo deste doc:** alinhar se vamos desenvolver o slide de Auditoria Técnica no gerador automático.

---

## 1. Situação

| Item | Situação atual |
|---|---|
| Slide no modelo | Existe: **Auditoria Técnica – Registros** |
| Quem usa | Aparentemente **somente 116 HSVP** |
| No gerador automático | **Não desenvolvido** |
| Demais clientes | Não utilizam / não pediram |

Conclusão preliminar: é um **caso isolado**. Antes de desenvolver, precisamos da confirmação da coordenação.

---

## 2. O que o slide mostra hoje (manual)

- Título: **Auditoria Técnica – Registros**
- Bloco principal: tabela/print de **contagem de registros** por área/módulo (Almoxarifado, Compras, Contabilidade, Contas a Pagar/Receber, Estoque, etc.)
- Coluna técnica com objetos/entidades (ex.: `NOTA_FISCAL`, `CONTRATO`, `TITULO_PAGAR`, `PESSOA_FISICA`…)
- Bloco lateral: **Planos de Ação** (hoje pouco preenchido / texto genérico “auditoria.”)

Fonte aparente dos números: levantamento/consulta no ERP (Tasy) — **a confirmar origem oficial e frequência de atualização**.

---

## 3. Decisão pedida à coordenação

**Desenvolver a automação deste slide?**

| Opção | Quando faz sentido |
|---|---|
| **A) Não desenvolver agora** | Continua só no HSVP, preenchimento manual ou exclusão do slide para os demais |
| **B) Desenvolver só para HSVP** | Se for recorrente semanal e valer o esforço (regra por cliente no gerador) |
| **C) Desenvolver genérico** | Só se outros clientes também forem usar a mesma estrutura |

**Pergunta direta:** além do 116 HSVP, algum outro cliente precisa deste slide nos próximos 3–6 meses?

---

## 4. Se formos desenvolver — o que ainda falta levantar

- [ ] Confirmar se é **exclusivo do HSVP**
- [ ] Qual a **fonte dos dados** (relatório Tasy, planilha, print manual?)
- [ ] Existe **SQL / consulta oficial** já usada pela equipe?
- [ ] A tabela muda toda semana ou é relativamente estável?
- [ ] O bloco **Planos de Ação** é editado à mão pela coordenadora?
- [ ] O slide deve aparecer **só para HSVP** ou sumir nos outros clientes?

---

## 5. Impacto no Status Report automático

Hoje o gerador cobre, entre outros:

- Controle de Horas  
- Cronograma resumido  
- Projeto Funcional  
- Login / auditoria de acesso  

**Auditoria Técnica** ficaria como item **opcional / sob demanda**, fora do fluxo padrão — para não complicar o uso das demais coordenadoras.

---

## 6. Recomendação técnica (rascunho)

Enquanto não houver confirmação de outros clientes:

1. **Não priorizar** desenvolvimento no sprint atual.  
2. Manter o slide no modelo do HSVP como está (manual).  
3. No gerador, para os demais clientes: **remover / não renderizar** esse slide (quando o tema for tratado).  
4. Reavaliar só se a coordenação confirmar recorrência + fonte de dados clara.

---

## 7. Espaço para anotações da reunião

| Ponto | Resposta / dono |
|---|---|
| Outros clientes além do HSVP? | |
| Fonte oficial dos registros | |
| Decisão (A / B / C) | |
| Prazo desejado (se B ou C) | |
| Responsável por validar SQL/dados | |

---

*Documento auxiliar — esboço para alinhamento. Atualizar conforme surgirem as informações.*
