"""Acesso ao PostgreSQL GHR (controle de usuarios e auditoria).

A conexao exige VPN da GHR. Falhas de rede/timeout sao mapeadas para
``PostgresVpnIndisponivel`` para a UI orientar a coordenadora.
"""
from __future__ import annotations

import socket
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterator

import psycopg
from psycopg.rows import dict_row

from status_report.configuracao import Configuracoes


class PostgresNaoConfigurado(Exception):
    """Faltam variaveis POSTGRES_* no .env."""


class PostgresVpnIndisponivel(Exception):
    """Nao foi possivel conectar — tipicamente VPN desligada ou host inacessivel."""


class UsuarioNaoEncontrado(Exception):
    """Nome de usuario nao cadastrado."""


class UsuarioInativo(Exception):
    """Usuario existe mas esta desativado."""


@dataclass(frozen=True)
class Usuario:
    id: int
    nome_usuario: str
    nome_exibicao: str
    papel: str
    ativo: bool


@dataclass(frozen=True)
class LogAcesso:
    id: int
    usuario_id: int | None
    nome_usuario: str
    acao: str
    detalhe: str | None
    ip_local: str | None
    hostname: str | None
    sucesso: bool
    criado_em: datetime


def _pasta_sql() -> Path:
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        for candidato in (base / "sql", Path(sys.executable).parent / "sql"):
            if candidato.is_dir():
                return candidato
    return Path(__file__).resolve().parents[3] / "sql"


def _scripts_sql() -> list[Path]:
    pasta = _pasta_sql()
    if not pasta.is_dir():
        return []
    return sorted(pasta.glob("*.sql"))


def obter_ip_local() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return ""


def obter_hostname() -> str:
    try:
        return socket.gethostname()
    except OSError:
        return ""


@contextmanager
def conexao(config: Configuracoes, *, timeout: float | None = None) -> Iterator[psycopg.Connection]:
    if not config.postgres_configurado():
        raise PostgresNaoConfigurado(
            "PostgreSQL nao configurado (verifique POSTGRES_* no .env)."
        )
    t = timeout if timeout is not None else config.postgres_connect_timeout
    try:
        with psycopg.connect(
            host=config.postgres_host,
            port=config.postgres_porta,
            dbname=config.postgres_db,
            user=config.postgres_usuario,
            password=config.postgres_senha,
            connect_timeout=max(1, int(t)),
            row_factory=dict_row,
        ) as conn:
            yield conn
    except PostgresNaoConfigurado:
        raise
    except Exception as e:
        msg = str(e).lower()
        if any(
            trecho in msg
            for trecho in (
                "timeout",
                "timed out",
                "could not connect",
                "connection refused",
                "network is unreachable",
                "no route to host",
                "name or service not known",
                "failed to resolve",
                "server closed the connection",
                "connection reset",
            )
        ):
            raise PostgresVpnIndisponivel(
                "Nao foi possivel conectar ao PostgreSQL. "
                "Verifique se a VPN da GHR esta conectada e tente novamente."
            ) from e
        raise


def _statements_ddl(ddl: str) -> list[str]:
    """Separa o script SQL em statements (psycopg executa um por vez)."""
    partes: list[str] = []
    for bloco in ddl.split(";"):
        linhas = []
        for linha in bloco.splitlines():
            s = linha.strip()
            if not s or s.startswith("--"):
                continue
            linhas.append(linha)
        stmt = "\n".join(linhas).strip()
        if stmt:
            partes.append(stmt)
    return partes


def garantir_schema(config: Configuracoes) -> None:
    """Cria tabelas se nao existirem e garante admins bootstrap do .env."""
    scripts = _scripts_sql()
    ddls = (
        [p.read_text(encoding="utf-8") for p in scripts]
        if scripts
        else [_DDL_EMBUTIDO]
    )
    with conexao(config) as conn:
        with conn.cursor() as cur:
            for ddl in ddls:
                for stmt in _statements_ddl(ddl):
                    cur.execute(stmt)
            # Garante papel admin para todo mundo (aba Cadastros liberada).
            cur.execute(
                """
                UPDATE sr_usuarios
                SET papel = 'admin', atualizado_em = NOW()
                WHERE papel IS DISTINCT FROM 'admin'
                """
            )
            for nome in config.postgres_admin_users:
                cur.execute(
                    """
                    INSERT INTO sr_usuarios (nome_usuario, nome_exibicao, papel, ativo)
                    VALUES (%s, %s, 'admin', TRUE)
                    ON CONFLICT (nome_usuario) DO UPDATE
                    SET papel = 'admin',
                        ativo = TRUE,
                        atualizado_em = NOW()
                    """,
                    (nome, nome),
                )
        conn.commit()


def testar_conexao(config: Configuracoes) -> None:
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")


def buscar_usuario_por_nome(config: Configuracoes, nome: str) -> Usuario:
    chave = (nome or "").strip()
    if not chave:
        raise UsuarioNaoEncontrado("Informe o nome de usuario.")
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, nome_usuario, nome_exibicao, papel, ativo
                FROM sr_usuarios
                WHERE lower(nome_usuario) = lower(%s)
                """,
                (chave,),
            )
            row = cur.fetchone()
    if row is None:
        raise UsuarioNaoEncontrado(
            f"Usuario '{chave}' nao cadastrado. Peça ao administrador para incluir seu nome."
        )
    if not row["ativo"]:
        raise UsuarioInativo(
            f"Usuario '{row['nome_usuario']}' esta inativo. Contate o administrador."
        )
    return Usuario(
        id=int(row["id"]),
        nome_usuario=str(row["nome_usuario"]),
        nome_exibicao=str(row["nome_exibicao"]),
        papel=str(row["papel"]),
        ativo=bool(row["ativo"]),
    )


def autenticar(config: Configuracoes, nome: str) -> Usuario:
    """Garante schema, valida usuario e registra login (sucesso)."""
    garantir_schema(config)
    usuario = buscar_usuario_por_nome(config, nome)
    registrar_log(
        config,
        nome_usuario=usuario.nome_usuario,
        acao="login",
        detalhe="Entrada na interface",
        usuario_id=usuario.id,
        sucesso=True,
    )
    return usuario


def listar_usuarios(config: Configuracoes) -> list[Usuario]:
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, nome_usuario, nome_exibicao, papel, ativo
                FROM sr_usuarios
                ORDER BY lower(nome_exibicao), lower(nome_usuario)
                """
            )
            rows = cur.fetchall()
    return [
        Usuario(
            id=int(r["id"]),
            nome_usuario=str(r["nome_usuario"]),
            nome_exibicao=str(r["nome_exibicao"]),
            papel=str(r["papel"]),
            ativo=bool(r["ativo"]),
        )
        for r in rows
    ]


def criar_usuario(
    config: Configuracoes,
    *,
    nome_usuario: str,
    nome_exibicao: str,
    papel: str = "admin",
) -> Usuario:
    nome = (nome_usuario or "").strip()
    exibicao = (nome_exibicao or "").strip() or nome
    papel_norm = (papel or "admin").strip().lower()
    if papel_norm not in {"coordenadora", "admin"}:
        raise ValueError("Papel deve ser 'coordenadora' ou 'admin'.")
    if not nome:
        raise ValueError("Nome de usuario e obrigatorio.")
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO sr_usuarios (nome_usuario, nome_exibicao, papel, ativo)
                VALUES (%s, %s, %s, TRUE)
                RETURNING id, nome_usuario, nome_exibicao, papel, ativo
                """,
                (nome, exibicao, papel_norm),
            )
            row = cur.fetchone()
        conn.commit()
    assert row is not None
    return Usuario(
        id=int(row["id"]),
        nome_usuario=str(row["nome_usuario"]),
        nome_exibicao=str(row["nome_exibicao"]),
        papel=str(row["papel"]),
        ativo=bool(row["ativo"]),
    )


def definir_ativo_usuario(config: Configuracoes, usuario_id: int, ativo: bool) -> None:
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE sr_usuarios
                SET ativo = %s, atualizado_em = NOW()
                WHERE id = %s
                """,
                (ativo, usuario_id),
            )
        conn.commit()


def registrar_log(
    config: Configuracoes,
    *,
    nome_usuario: str,
    acao: str,
    detalhe: str | None = None,
    usuario_id: int | None = None,
    sucesso: bool = True,
    ip_local: str | None = None,
    hostname: str | None = None,
) -> None:
    """Registra auditoria. Falhas silenciosas nao interrompem o fluxo principal."""
    if not config.postgres_configurado():
        return
    try:
        with conexao(config) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO sr_acesso_logs (
                        usuario_id, nome_usuario, acao, detalhe,
                        ip_local, hostname, sucesso
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        usuario_id,
                        (nome_usuario or "").strip() or "desconhecido",
                        (acao or "").strip() or "acao",
                        detalhe,
                        ip_local if ip_local is not None else obter_ip_local(),
                        hostname if hostname is not None else obter_hostname(),
                        sucesso,
                    ),
                )
            conn.commit()
    except Exception:
        return


def listar_logs(
    config: Configuracoes,
    *,
    nome_usuario: str | None = None,
    acao: str | None = None,
    ip_local: str | None = None,
    data_inicio: date | None = None,
    data_fim: date | None = None,
    limite: int = 500,
) -> list[LogAcesso]:
    clausulas: list[str] = []
    params: list[object] = []
    if nome_usuario and nome_usuario.strip():
        clausulas.append("lower(nome_usuario) LIKE lower(%s)")
        params.append(f"%{nome_usuario.strip()}%")
    if acao and acao.strip():
        clausulas.append("lower(acao) LIKE lower(%s)")
        params.append(f"%{acao.strip()}%")
    if ip_local and ip_local.strip():
        clausulas.append("ip_local LIKE %s")
        params.append(f"%{ip_local.strip()}%")
    if data_inicio is not None:
        clausulas.append("criado_em >= %s")
        params.append(datetime.combine(data_inicio, datetime.min.time()))
    if data_fim is not None:
        clausulas.append("criado_em < %s")
        # inclusivo ate o fim do dia
        from datetime import timedelta

        params.append(datetime.combine(data_fim + timedelta(days=1), datetime.min.time()))
    where = ("WHERE " + " AND ".join(clausulas)) if clausulas else ""
    params.append(max(1, min(int(limite), 5000)))
    sql = f"""
        SELECT id, usuario_id, nome_usuario, acao, detalhe,
               ip_local, hostname, sucesso, criado_em
        FROM sr_acesso_logs
        {where}
        ORDER BY criado_em DESC
        LIMIT %s
    """
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
    return [
        LogAcesso(
            id=int(r["id"]),
            usuario_id=int(r["usuario_id"]) if r["usuario_id"] is not None else None,
            nome_usuario=str(r["nome_usuario"]),
            acao=str(r["acao"]),
            detalhe=str(r["detalhe"]) if r["detalhe"] is not None else None,
            ip_local=str(r["ip_local"]) if r["ip_local"] is not None else None,
            hostname=str(r["hostname"]) if r["hostname"] is not None else None,
            sucesso=bool(r["sucesso"]),
            criado_em=r["criado_em"],
        )
        for r in rows
    ]


_DDL_EMBUTIDO = """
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

CREATE INDEX IF NOT EXISTS idx_sr_cadastro_pasta_nome
    ON sr_cadastro_pasta_cliente (lower(nome_cliente));
CREATE INDEX IF NOT EXISTS idx_sr_cadastro_pasta_coord
    ON sr_cadastro_pasta_cliente (coordenadora);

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

INSERT INTO sr_cadastro_mapeamento_painel
    (painel, campo_interno, rotulo, cabecalhos, extrair, ordem)
VALUES
    ('alvos', 'origem', 'Origem', 'origem', TRUE, 10),
    ('alvos', 'dono', 'Dono do Processo', 'dono do processo|dono|responsavel', TRUE, 20),
    ('alvos', 'descricao', 'Descrição/Ação', 'descricao/acao|descricao|acao|descrição/ação', TRUE, 30),
    ('alvos', 'desfecho', 'Desfecho', 'desfecho|status|situacao', TRUE, 40)
ON CONFLICT (painel, campo_interno) DO NOTHING;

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
"""
