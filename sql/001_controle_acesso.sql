-- Controle de acesso e auditoria do Status Report (PostgreSQL GHR)

CREATE TABLE IF NOT EXISTS sr_usuarios (
    id              SERIAL PRIMARY KEY,
    nome_usuario    VARCHAR(120) NOT NULL UNIQUE,
    nome_exibicao   VARCHAR(200) NOT NULL,
    papel           VARCHAR(20)  NOT NULL DEFAULT 'admin'
                    CHECK (papel IN ('coordenadora', 'admin')),
    ativo           BOOLEAN      NOT NULL DEFAULT TRUE,
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    atualizado_em   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sr_acesso_logs (
    id              BIGSERIAL PRIMARY KEY,
    usuario_id      INTEGER REFERENCES sr_usuarios(id) ON DELETE SET NULL,
    nome_usuario    VARCHAR(120) NOT NULL,
    acao            VARCHAR(80)  NOT NULL,
    detalhe         TEXT,
    ip_local        VARCHAR(64),
    hostname        VARCHAR(200),
    sucesso         BOOLEAN      NOT NULL DEFAULT TRUE,
    criado_em       TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_sr_acesso_logs_criado
    ON sr_acesso_logs (criado_em DESC);

CREATE INDEX IF NOT EXISTS idx_sr_acesso_logs_usuario
    ON sr_acesso_logs (nome_usuario);

CREATE INDEX IF NOT EXISTS idx_sr_acesso_logs_acao
    ON sr_acesso_logs (acao);

CREATE INDEX IF NOT EXISTS idx_sr_acesso_logs_ip
    ON sr_acesso_logs (ip_local);
