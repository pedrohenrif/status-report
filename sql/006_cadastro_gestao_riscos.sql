-- Cadastro de planilhas de Gestao de Riscos (link por codigo de projeto).

CREATE TABLE IF NOT EXISTS sr_cadastro_gestao_riscos (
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

CREATE INDEX IF NOT EXISTS idx_sr_cadastro_riscos_codigo
    ON sr_cadastro_gestao_riscos (codigo_projeto);
CREATE INDEX IF NOT EXISTS idx_sr_cadastro_riscos_coord
    ON sr_cadastro_gestao_riscos (coordenadora);

-- Seed Copel
INSERT INTO sr_cadastro_gestao_riscos (
    codigo_projeto, id_projeto, link_planilha, coordenadora, ativo, atualizado_por
) VALUES (
    '0020-26',
    'ID:0020-26 Fundação Copel - Supcon Renovação 2026',
    'https://docs.google.com/spreadsheets/d/1IoV0z5abq_PxGj0S_HxvKMGeMCbETdqJ/edit',
    '',
    TRUE,
    'seed'
)
ON CONFLICT (codigo_projeto) DO NOTHING;

INSERT INTO sr_cadastro_mapeamento_painel
    (painel, campo_interno, rotulo, cabecalhos, extrair, ordem)
VALUES
    ('gestao_riscos', 'data', 'Data', 'data', TRUE, 10),
    ('gestao_riscos', 'risco', 'Risco identificado', 'risco identificado|risco', TRUE, 20),
    ('gestao_riscos', 'consequencia', 'Consequência/Prejuízo', 'consequencia|prejuizo|consequência', TRUE, 30),
    ('gestao_riscos', 'criticidade', 'Grau de Criticidade', 'grau de criticidade|criticidade', TRUE, 40),
    ('gestao_riscos', 'medida', 'Medida Preventiva', 'medida preventiva|medida', TRUE, 50),
    ('gestao_riscos', 'responsavel', 'Responsável', 'responsavel|responsável', TRUE, 60),
    ('gestao_riscos', 'evidencia', 'Evidência', 'evidencia|evidência', TRUE, 70)
ON CONFLICT (painel, campo_interno) DO NOTHING;
