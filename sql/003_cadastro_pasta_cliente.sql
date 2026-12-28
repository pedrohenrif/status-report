-- Pastas Drive dos clientes (upload do Status Report na pasta do cliente)

CREATE TABLE IF NOT EXISTS sr_cadastro_pasta_cliente (
    id              SERIAL PRIMARY KEY,
    codigo_cliente  VARCHAR(40)  NOT NULL DEFAULT '',
    nome_cliente    VARCHAR(200) NOT NULL,
    link_pasta      TEXT         NOT NULL,
    id_pasta_drive  VARCHAR(128) NOT NULL DEFAULT '',
    coordenadora    VARCHAR(120) NOT NULL DEFAULT '',
    ativo           BOOLEAN      NOT NULL DEFAULT TRUE,
    atualizado_por  VARCHAR(120),
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    atualizado_em   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_sr_cadastro_pasta_codigo
    ON sr_cadastro_pasta_cliente (codigo_cliente)
    WHERE codigo_cliente <> '';

CREATE INDEX IF NOT EXISTS idx_sr_cadastro_pasta_nome
    ON sr_cadastro_pasta_cliente (lower(nome_cliente));

CREATE INDEX IF NOT EXISTS idx_sr_cadastro_pasta_coord
    ON sr_cadastro_pasta_cliente (coordenadora);
