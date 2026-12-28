-- Cadastro de planilhas de Alvos (link por codigo de projeto).

CREATE TABLE IF NOT EXISTS sr_cadastro_alvos (
    id              SERIAL PRIMARY KEY,
    codigo_projeto  VARCHAR(20)  NOT NULL UNIQUE,
    id_projeto      TEXT         NOT NULL DEFAULT '',
    link_planilha   TEXT         NOT NULL,
    coordenadora    VARCHAR(120) NOT NULL DEFAULT '',
    ativo           BOOLEAN      NOT NULL DEFAULT TRUE,
    atualizado_por  VARCHAR(120),
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    atualizado_em   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_sr_cadastro_alvos_codigo
    ON sr_cadastro_alvos (codigo_projeto);
CREATE INDEX IF NOT EXISTS idx_sr_cadastro_alvos_coord
    ON sr_cadastro_alvos (coordenadora);

-- Seed Copel (exemplo da coordenacao)
INSERT INTO sr_cadastro_alvos (
    codigo_projeto, id_projeto, link_planilha, coordenadora, ativo, atualizado_por
) VALUES (
    '0020-26',
    'ID:0020-26 Fundação Copel - Supcon Renovação 2026',
    'https://docs.google.com/spreadsheets/d/1Skg2DoltaACCRD9ezS1j1oYTF9KYWbUK/edit',
    '',
    TRUE,
    'seed'
)
ON CONFLICT (codigo_projeto) DO NOTHING;

-- Mapeamento padrao das colunas do painel Alvos
INSERT INTO sr_cadastro_mapeamento_painel
    (painel, campo_interno, rotulo, cabecalhos, extrair, ordem)
VALUES
    ('alvos', 'origem', 'Origem', 'origem', TRUE, 10),
    ('alvos', 'dono', 'Dono do Processo', 'dono do processo|dono|responsavel', TRUE, 20),
    ('alvos', 'descricao', 'Descrição/Ação', 'descricao/acao|descricao|acao|descrição/ação', TRUE, 30),
    ('alvos', 'desfecho', 'Desfecho', 'desfecho|status|situacao', TRUE, 40)
ON CONFLICT (painel, campo_interno) DO NOTHING;
