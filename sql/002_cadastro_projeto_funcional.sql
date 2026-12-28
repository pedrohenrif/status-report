-- Cadastro de fontes do Projeto Funcional (substitui a aba Projetos_Funcionais do Sheets)

CREATE TABLE IF NOT EXISTS sr_cadastro_projeto_funcional (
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

CREATE INDEX IF NOT EXISTS idx_sr_cadastro_pf_codigo
    ON sr_cadastro_projeto_funcional (codigo_projeto);

CREATE INDEX IF NOT EXISTS idx_sr_cadastro_pf_coord
    ON sr_cadastro_projeto_funcional (coordenadora);

-- Todas as usuarias passam a ter acesso de admin (aba Cadastros + gestao).
UPDATE sr_usuarios
SET papel = 'admin',
    atualizado_em = NOW()
WHERE papel IS DISTINCT FROM 'admin';
