-- Mapeamento de colunas dos paineis (Excel/Sheets) usados nos slides.
-- Permite a coordenacao ajustar cabecalhos sem alterar o codigo.

CREATE TABLE IF NOT EXISTS sr_cadastro_mapeamento_painel (
    id              SERIAL PRIMARY KEY,
    painel          VARCHAR(80)  NOT NULL,
    campo_interno   VARCHAR(80)  NOT NULL,
    rotulo          VARCHAR(120) NOT NULL DEFAULT '',
    cabecalhos      TEXT         NOT NULL DEFAULT '',
    extrair         BOOLEAN      NOT NULL DEFAULT TRUE,
    ordem           INTEGER      NOT NULL DEFAULT 0,
    ativo           BOOLEAN      NOT NULL DEFAULT TRUE,
    atualizado_por  VARCHAR(120),
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    atualizado_em   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    UNIQUE (painel, campo_interno)
);

CREATE INDEX IF NOT EXISTS idx_sr_map_painel
    ON sr_cadastro_mapeamento_painel (painel, ordem);

-- Seeds padrao do Projeto Funcional (nao sobrescreve edicoes manuais)
INSERT INTO sr_cadastro_mapeamento_painel
    (painel, campo_interno, rotulo, cabecalhos, extrair, ordem)
VALUES
    ('projeto_funcional', 'numero', 'Número / #', '#|n|no|nº|item|id', TRUE, 10),
    ('projeto_funcional', 'data_registro', 'Data registro', 'data registro|registro|data', TRUE, 20),
    ('projeto_funcional', 'modulo', 'Módulo', 'modulo', TRUE, 30),
    ('projeto_funcional', 'funcao', 'Função / Processo', 'funcao|processo', TRUE, 40),
    ('projeto_funcional', 'analista', 'Analista', 'analista', TRUE, 50),
    ('projeto_funcional', 'descricao', 'Descrição', 'descricao', TRUE, 60),
    ('projeto_funcional', 'prioridade', 'Prioridade', 'prioridade', TRUE, 70),
    ('projeto_funcional', 'status', 'Status', 'status', TRUE, 80)
ON CONFLICT (painel, campo_interno) DO NOTHING;
