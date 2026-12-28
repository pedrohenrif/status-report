-- Cadastro de planilhas de Acoes Semanais (link por codigo de projeto).

CREATE TABLE IF NOT EXISTS sr_cadastro_acoes_semanais (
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

CREATE INDEX IF NOT EXISTS idx_sr_cadastro_acoes_codigo
    ON sr_cadastro_acoes_semanais (codigo_projeto);
CREATE INDEX IF NOT EXISTS idx_sr_cadastro_acoes_coord
    ON sr_cadastro_acoes_semanais (coordenadora);

INSERT INTO sr_cadastro_acoes_semanais (
    codigo_projeto, id_projeto, link_planilha, coordenadora, ativo, atualizado_por
) VALUES (
    '0020-26',
    'ID:0020-26 Fundação Copel - Supcon Renovação 2026',
    'https://docs.google.com/spreadsheets/d/1nqOhHrvbeBdmZtBiKnd-HVq_j2AouSqv/edit',
    '',
    TRUE,
    'seed'
)
ON CONFLICT (codigo_projeto) DO NOTHING;

INSERT INTO sr_cadastro_mapeamento_painel
    (painel, campo_interno, rotulo, cabecalhos, extrair, ordem)
VALUES
    ('acoes_semanais', 'descricao', 'Descrição', 'descricao|acao|descrição', TRUE, 10),
    ('acoes_semanais', 'responsavel', 'Responsável', 'responsavel|responsável', TRUE, 20),
    ('acoes_semanais', 'status', 'Status', 'status', TRUE, 30),
    ('acoes_semanais', 'desfecho', 'Desfecho', 'desfecho', TRUE, 40)
ON CONFLICT (painel, campo_interno) DO NOTHING;
