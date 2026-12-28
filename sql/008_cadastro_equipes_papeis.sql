-- Cadastro de planilhas de Equipes e Papeis (link por codigo de projeto).

CREATE TABLE IF NOT EXISTS sr_cadastro_equipes_papeis (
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

CREATE INDEX IF NOT EXISTS idx_sr_cadastro_equipes_codigo
    ON sr_cadastro_equipes_papeis (codigo_projeto);
CREATE INDEX IF NOT EXISTS idx_sr_cadastro_equipes_coord
    ON sr_cadastro_equipes_papeis (coordenadora);

INSERT INTO sr_cadastro_equipes_papeis (
    codigo_projeto, id_projeto, link_planilha, coordenadora, ativo, atualizado_por
) VALUES (
    '0020-26',
    'ID:0020-26 Fundação Copel - Supcon Renovação 2026',
    'https://docs.google.com/spreadsheets/d/1nPI2dJkxcC_5yUaUoDIdDJEF0qx6c3GX/edit',
    '',
    TRUE,
    'seed'
)
ON CONFLICT (codigo_projeto) DO NOTHING;

INSERT INTO sr_cadastro_mapeamento_painel
    (painel, campo_interno, rotulo, cabecalhos, extrair, ordem)
VALUES
    ('equipes_papeis', 'papel', 'Papel / Processo', 'papel|processo|equipe|funcao', TRUE, 10),
    ('equipes_papeis', 'dono', 'Dono do Processo', 'dono do processo|dono|responsavel', TRUE, 20),
    ('equipes_papeis', 'key_user', 'Key User', 'key user|keyuser|usuario chave', TRUE, 30)
ON CONFLICT (painel, campo_interno) DO NOTHING;
