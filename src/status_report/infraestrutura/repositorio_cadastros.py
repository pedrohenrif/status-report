"""Cadastros de fontes de dados no Postgres (substitui indices no Sheets/Excel)."""
from __future__ import annotations

import re
from dataclasses import dataclass

from status_report.configuracao import Configuracoes
from status_report.infraestrutura.repositorio_postgres import conexao

_RE_CODIGO_PROJETO = re.compile(r"\d{3,5}\s*-\s*\d{2}")


class ProjetoNaoEncontradoNoCadastro(Exception):
    """Codigo de projeto sem link cadastrado na base."""

    def __init__(self, codigo: str, projetos_disponiveis: list[str]):
        self.codigo = codigo
        self.projetos_disponiveis = projetos_disponiveis
        super().__init__(
            f"Projeto com codigo '{codigo}' nao encontrado no cadastro de "
            "Projeto Funcional (aba Cadastros do app)."
        )


@dataclass(frozen=True)
class CadastroProjetoFuncional:
    id: int
    codigo_projeto: str
    id_projeto: str
    link_planilha: str
    coordenadora: str
    ativo: bool


def extrair_codigo_projeto(texto: str) -> str | None:
    correspondencia = _RE_CODIGO_PROJETO.search(texto or "")
    if not correspondencia:
        return None
    return re.sub(r"\s*", "", correspondencia.group(0))


def listar_projetos_funcionais(
    config: Configuracoes, *, apenas_ativos: bool = False
) -> list[CadastroProjetoFuncional]:
    sql = """
        SELECT id, codigo_projeto, id_projeto, link_planilha, coordenadora, ativo
        FROM sr_cadastro_projeto_funcional
    """
    if apenas_ativos:
        sql += " WHERE ativo = TRUE"
    sql += " ORDER BY lower(coordenadora), codigo_projeto"
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
    return [_row_pf(r) for r in rows]


def buscar_link_projeto_funcional(config: Configuracoes, codigo_projeto: str) -> str:
    codigo = (codigo_projeto or "").strip()
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT link_planilha
                FROM sr_cadastro_projeto_funcional
                WHERE codigo_projeto = %s AND ativo = TRUE
                """,
                (codigo,),
            )
            row = cur.fetchone()
            if row is None:
                cur.execute(
                    """
                    SELECT codigo_projeto
                    FROM sr_cadastro_projeto_funcional
                    WHERE ativo = TRUE
                    ORDER BY codigo_projeto
                    """
                )
                disponiveis = [str(r["codigo_projeto"]) for r in cur.fetchall()]
                raise ProjetoNaoEncontradoNoCadastro(codigo, disponiveis)
    return str(row["link_planilha"]).strip()


def upsert_projeto_funcional(
    config: Configuracoes,
    *,
    codigo_projeto: str | None = None,
    id_projeto: str,
    link_planilha: str,
    coordenadora: str = "",
    atualizado_por: str = "",
    ativo: bool = True,
) -> CadastroProjetoFuncional:
    """Cria ou atualiza pelo codigo do projeto (extraido de id_projeto se preciso)."""
    id_txt = (id_projeto or "").strip()
    link = (link_planilha or "").strip()
    codigo = (codigo_projeto or "").strip() or (extrair_codigo_projeto(id_txt) or "")
    if not codigo:
        raise ValueError(
            "Informe o codigo do projeto (ex.: 0078-25) ou um ID que o contenha."
        )
    if not link:
        raise ValueError("Informe o link da planilha de Projeto Funcional.")
    if not id_txt:
        id_txt = f"ID: {codigo}"

    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO sr_cadastro_projeto_funcional (
                    codigo_projeto, id_projeto, link_planilha,
                    coordenadora, ativo, atualizado_por
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (codigo_projeto) DO UPDATE
                SET id_projeto = EXCLUDED.id_projeto,
                    link_planilha = EXCLUDED.link_planilha,
                    coordenadora = EXCLUDED.coordenadora,
                    ativo = EXCLUDED.ativo,
                    atualizado_por = EXCLUDED.atualizado_por,
                    atualizado_em = NOW()
                RETURNING id, codigo_projeto, id_projeto, link_planilha,
                          coordenadora, ativo
                """,
                (
                    codigo,
                    id_txt,
                    link,
                    (coordenadora or "").strip(),
                    ativo,
                    (atualizado_por or "").strip() or None,
                ),
            )
            row = cur.fetchone()
        conn.commit()
    assert row is not None
    return _row_pf(row)


def definir_ativo_projeto_funcional(
    config: Configuracoes, cadastro_id: int, ativo: bool
) -> None:
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE sr_cadastro_projeto_funcional
                SET ativo = %s, atualizado_em = NOW()
                WHERE id = %s
                """,
                (ativo, cadastro_id),
            )
        conn.commit()


def excluir_projeto_funcional(config: Configuracoes, cadastro_id: int) -> None:
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM sr_cadastro_projeto_funcional WHERE id = %s",
                (cadastro_id,),
            )
        conn.commit()


def _row_pf(r: dict) -> CadastroProjetoFuncional:
    return CadastroProjetoFuncional(
        id=int(r["id"]),
        codigo_projeto=str(r["codigo_projeto"]),
        id_projeto=str(r["id_projeto"] or ""),
        link_planilha=str(r["link_planilha"] or ""),
        coordenadora=str(r["coordenadora"] or ""),
        ativo=bool(r["ativo"]),
    )


# ---------------------------------------------------------------------------
# Alvos (planilha semanal por projeto)
# ---------------------------------------------------------------------------


class AlvosNaoEncontradoNoCadastro(Exception):
    """Codigo de projeto sem planilha de Alvos cadastrada."""

    def __init__(self, codigo: str, projetos_disponiveis: list[str]):
        self.codigo = codigo
        self.projetos_disponiveis = projetos_disponiveis
        super().__init__(
            f"Projeto com codigo '{codigo}' nao encontrado no cadastro de "
            "Alvos (aba Cadastros do app)."
        )


@dataclass(frozen=True)
class CadastroAlvos:
    id: int
    codigo_projeto: str
    id_projeto: str
    link_planilha: str
    coordenadora: str
    ativo: bool


def listar_alvos(
    config: Configuracoes, *, apenas_ativos: bool = False
) -> list[CadastroAlvos]:
    sql = """
        SELECT id, codigo_projeto, id_projeto, link_planilha, coordenadora, ativo
        FROM sr_cadastro_alvos
    """
    if apenas_ativos:
        sql += " WHERE ativo = TRUE"
    sql += " ORDER BY lower(coordenadora), codigo_projeto"
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
    return [_row_alvos(r) for r in rows]


def buscar_link_alvos(config: Configuracoes, codigo_projeto: str) -> str:
    codigo = (codigo_projeto or "").strip()
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT link_planilha
                FROM sr_cadastro_alvos
                WHERE codigo_projeto = %s AND ativo = TRUE
                """,
                (codigo,),
            )
            row = cur.fetchone()
            if row is None:
                cur.execute(
                    """
                    SELECT codigo_projeto
                    FROM sr_cadastro_alvos
                    WHERE ativo = TRUE
                    ORDER BY codigo_projeto
                    """
                )
                disponiveis = [str(r["codigo_projeto"]) for r in cur.fetchall()]
                raise AlvosNaoEncontradoNoCadastro(codigo, disponiveis)
    return str(row["link_planilha"]).strip()


def upsert_alvos(
    config: Configuracoes,
    *,
    codigo_projeto: str | None = None,
    id_projeto: str,
    link_planilha: str,
    coordenadora: str = "",
    atualizado_por: str = "",
    ativo: bool = True,
) -> CadastroAlvos:
    id_txt = (id_projeto or "").strip()
    link = (link_planilha or "").strip()
    codigo = (codigo_projeto or "").strip() or (extrair_codigo_projeto(id_txt) or "")
    if not codigo:
        raise ValueError(
            "Informe o codigo do projeto (ex.: 0020-26) ou um ID que o contenha."
        )
    if not link:
        raise ValueError("Informe o link da planilha de Alvos.")
    if not id_txt:
        id_txt = f"ID: {codigo}"

    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO sr_cadastro_alvos (
                    codigo_projeto, id_projeto, link_planilha,
                    coordenadora, ativo, atualizado_por
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (codigo_projeto) DO UPDATE
                SET id_projeto = EXCLUDED.id_projeto,
                    link_planilha = EXCLUDED.link_planilha,
                    coordenadora = EXCLUDED.coordenadora,
                    ativo = EXCLUDED.ativo,
                    atualizado_por = EXCLUDED.atualizado_por,
                    atualizado_em = NOW()
                RETURNING id, codigo_projeto, id_projeto, link_planilha,
                          coordenadora, ativo
                """,
                (
                    codigo,
                    id_txt,
                    link,
                    (coordenadora or "").strip(),
                    ativo,
                    (atualizado_por or "").strip() or None,
                ),
            )
            row = cur.fetchone()
        conn.commit()
    assert row is not None
    return _row_alvos(row)


def definir_ativo_alvos(config: Configuracoes, cadastro_id: int, ativo: bool) -> None:
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE sr_cadastro_alvos
                SET ativo = %s, atualizado_em = NOW()
                WHERE id = %s
                """,
                (ativo, cadastro_id),
            )
        conn.commit()


def _row_alvos(r: dict) -> CadastroAlvos:
    return CadastroAlvos(
        id=int(r["id"]),
        codigo_projeto=str(r["codigo_projeto"]),
        id_projeto=str(r["id_projeto"] or ""),
        link_planilha=str(r["link_planilha"] or ""),
        coordenadora=str(r["coordenadora"] or ""),
        ativo=bool(r["ativo"]),
    )


# ---------------------------------------------------------------------------
# Gestao de Riscos (planilha por projeto)
# ---------------------------------------------------------------------------


class GestaoRiscosNaoEncontradaNoCadastro(Exception):
    def __init__(self, codigo: str, projetos_disponiveis: list[str]):
        self.codigo = codigo
        self.projetos_disponiveis = projetos_disponiveis
        super().__init__(
            f"Projeto com codigo '{codigo}' nao encontrado no cadastro de "
            "Gestao de Riscos (aba Cadastros do app)."
        )


@dataclass(frozen=True)
class CadastroGestaoRiscos:
    id: int
    codigo_projeto: str
    id_projeto: str
    link_planilha: str
    coordenadora: str
    ativo: bool


def listar_gestao_riscos(
    config: Configuracoes, *, apenas_ativos: bool = False
) -> list[CadastroGestaoRiscos]:
    sql = """
        SELECT id, codigo_projeto, id_projeto, link_planilha, coordenadora, ativo
        FROM sr_cadastro_gestao_riscos
    """
    if apenas_ativos:
        sql += " WHERE ativo = TRUE"
    sql += " ORDER BY lower(coordenadora), codigo_projeto"
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
    return [_row_riscos(r) for r in rows]


def buscar_link_gestao_riscos(config: Configuracoes, codigo_projeto: str) -> str:
    codigo = (codigo_projeto or "").strip()
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT link_planilha
                FROM sr_cadastro_gestao_riscos
                WHERE codigo_projeto = %s AND ativo = TRUE
                """,
                (codigo,),
            )
            row = cur.fetchone()
            if row is None:
                cur.execute(
                    """
                    SELECT codigo_projeto
                    FROM sr_cadastro_gestao_riscos
                    WHERE ativo = TRUE
                    ORDER BY codigo_projeto
                    """
                )
                disponiveis = [str(r["codigo_projeto"]) for r in cur.fetchall()]
                raise GestaoRiscosNaoEncontradaNoCadastro(codigo, disponiveis)
    return str(row["link_planilha"]).strip()


def upsert_gestao_riscos(
    config: Configuracoes,
    *,
    codigo_projeto: str | None = None,
    id_projeto: str,
    link_planilha: str,
    coordenadora: str = "",
    atualizado_por: str = "",
    ativo: bool = True,
) -> CadastroGestaoRiscos:
    id_txt = (id_projeto or "").strip()
    link = (link_planilha or "").strip()
    codigo = (codigo_projeto or "").strip() or (extrair_codigo_projeto(id_txt) or "")
    if not codigo:
        raise ValueError(
            "Informe o codigo do projeto (ex.: 0020-26) ou um ID que o contenha."
        )
    if not link:
        raise ValueError("Informe o link da planilha de Gestao de Riscos.")
    if not id_txt:
        id_txt = f"ID: {codigo}"

    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO sr_cadastro_gestao_riscos (
                    codigo_projeto, id_projeto, link_planilha,
                    coordenadora, ativo, atualizado_por
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (codigo_projeto) DO UPDATE
                SET id_projeto = EXCLUDED.id_projeto,
                    link_planilha = EXCLUDED.link_planilha,
                    coordenadora = EXCLUDED.coordenadora,
                    ativo = EXCLUDED.ativo,
                    atualizado_por = EXCLUDED.atualizado_por,
                    atualizado_em = NOW()
                RETURNING id, codigo_projeto, id_projeto, link_planilha,
                          coordenadora, ativo
                """,
                (
                    codigo,
                    id_txt,
                    link,
                    (coordenadora or "").strip(),
                    ativo,
                    (atualizado_por or "").strip() or None,
                ),
            )
            row = cur.fetchone()
        conn.commit()
    assert row is not None
    return _row_riscos(row)


def definir_ativo_gestao_riscos(
    config: Configuracoes, cadastro_id: int, ativo: bool
) -> None:
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE sr_cadastro_gestao_riscos
                SET ativo = %s, atualizado_em = NOW()
                WHERE id = %s
                """,
                (ativo, cadastro_id),
            )
        conn.commit()


def _row_riscos(r: dict) -> CadastroGestaoRiscos:
    return CadastroGestaoRiscos(
        id=int(r["id"]),
        codigo_projeto=str(r["codigo_projeto"]),
        id_projeto=str(r["id_projeto"] or ""),
        link_planilha=str(r["link_planilha"] or ""),
        coordenadora=str(r["coordenadora"] or ""),
        ativo=bool(r["ativo"]),
    )


# ---------------------------------------------------------------------------
# Acoes Semanais (planilha semanal por projeto)
# ---------------------------------------------------------------------------


class AcoesSemanaisNaoEncontradasNoCadastro(Exception):
    def __init__(self, codigo: str, projetos_disponiveis: list[str]):
        self.codigo = codigo
        self.projetos_disponiveis = projetos_disponiveis
        super().__init__(
            f"Projeto com codigo '{codigo}' nao encontrado no cadastro de "
            "Acoes Semanais (aba Cadastros do app)."
        )


@dataclass(frozen=True)
class CadastroAcoesSemanais:
    id: int
    codigo_projeto: str
    id_projeto: str
    link_planilha: str
    coordenadora: str
    ativo: bool


def listar_acoes_semanais(
    config: Configuracoes, *, apenas_ativos: bool = False
) -> list[CadastroAcoesSemanais]:
    sql = """
        SELECT id, codigo_projeto, id_projeto, link_planilha, coordenadora, ativo
        FROM sr_cadastro_acoes_semanais
    """
    if apenas_ativos:
        sql += " WHERE ativo = TRUE"
    sql += " ORDER BY lower(coordenadora), codigo_projeto"
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
    return [_row_acoes(r) for r in rows]


def buscar_link_acoes_semanais(config: Configuracoes, codigo_projeto: str) -> str:
    codigo = (codigo_projeto or "").strip()
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT link_planilha
                FROM sr_cadastro_acoes_semanais
                WHERE codigo_projeto = %s AND ativo = TRUE
                """,
                (codigo,),
            )
            row = cur.fetchone()
            if row is None:
                cur.execute(
                    """
                    SELECT codigo_projeto
                    FROM sr_cadastro_acoes_semanais
                    WHERE ativo = TRUE
                    ORDER BY codigo_projeto
                    """
                )
                disponiveis = [str(r["codigo_projeto"]) for r in cur.fetchall()]
                raise AcoesSemanaisNaoEncontradasNoCadastro(codigo, disponiveis)
    return str(row["link_planilha"]).strip()


def upsert_acoes_semanais(
    config: Configuracoes,
    *,
    codigo_projeto: str | None = None,
    id_projeto: str,
    link_planilha: str,
    coordenadora: str = "",
    atualizado_por: str = "",
    ativo: bool = True,
) -> CadastroAcoesSemanais:
    id_txt = (id_projeto or "").strip()
    link = (link_planilha or "").strip()
    codigo = (codigo_projeto or "").strip() or (extrair_codigo_projeto(id_txt) or "")
    if not codigo:
        raise ValueError(
            "Informe o codigo do projeto (ex.: 0020-26) ou um ID que o contenha."
        )
    if not link:
        raise ValueError("Informe o link da planilha de Acoes Semanais.")
    if not id_txt:
        id_txt = f"ID: {codigo}"

    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO sr_cadastro_acoes_semanais (
                    codigo_projeto, id_projeto, link_planilha,
                    coordenadora, ativo, atualizado_por
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (codigo_projeto) DO UPDATE
                SET id_projeto = EXCLUDED.id_projeto,
                    link_planilha = EXCLUDED.link_planilha,
                    coordenadora = EXCLUDED.coordenadora,
                    ativo = EXCLUDED.ativo,
                    atualizado_por = EXCLUDED.atualizado_por,
                    atualizado_em = NOW()
                RETURNING id, codigo_projeto, id_projeto, link_planilha,
                          coordenadora, ativo
                """,
                (
                    codigo,
                    id_txt,
                    link,
                    (coordenadora or "").strip(),
                    ativo,
                    (atualizado_por or "").strip() or None,
                ),
            )
            row = cur.fetchone()
        conn.commit()
    assert row is not None
    return _row_acoes(row)


def definir_ativo_acoes_semanais(
    config: Configuracoes, cadastro_id: int, ativo: bool
) -> None:
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE sr_cadastro_acoes_semanais
                SET ativo = %s, atualizado_em = NOW()
                WHERE id = %s
                """,
                (ativo, cadastro_id),
            )
        conn.commit()


def _row_acoes(r: dict) -> CadastroAcoesSemanais:
    return CadastroAcoesSemanais(
        id=int(r["id"]),
        codigo_projeto=str(r["codigo_projeto"]),
        id_projeto=str(r["id_projeto"] or ""),
        link_planilha=str(r["link_planilha"] or ""),
        coordenadora=str(r["coordenadora"] or ""),
        ativo=bool(r["ativo"]),
    )


# ---------------------------------------------------------------------------
# Equipes e Papeis
# ---------------------------------------------------------------------------


class EquipesPapeisNaoEncontradasNoCadastro(Exception):
    """Codigo de projeto sem link de Equipes e Papeis cadastrado."""

    def __init__(self, codigo: str, projetos_disponiveis: list[str]):
        self.codigo = codigo
        self.projetos_disponiveis = projetos_disponiveis
        super().__init__(
            f"Projeto com codigo '{codigo}' nao encontrado no cadastro de "
            "Equipes e Papeis (aba Cadastros do app)."
        )


@dataclass(frozen=True)
class CadastroEquipesPapeis:
    id: int
    codigo_projeto: str
    id_projeto: str
    link_planilha: str
    coordenadora: str
    ativo: bool


def listar_equipes_papeis(
    config: Configuracoes, *, apenas_ativos: bool = False
) -> list[CadastroEquipesPapeis]:
    sql = """
        SELECT id, codigo_projeto, id_projeto, link_planilha, coordenadora, ativo
        FROM sr_cadastro_equipes_papeis
    """
    if apenas_ativos:
        sql += " WHERE ativo = TRUE"
    sql += " ORDER BY lower(coordenadora), codigo_projeto"
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
    return [_row_equipes(r) for r in rows]


def buscar_link_equipes_papeis(config: Configuracoes, codigo_projeto: str) -> str:
    codigo = (codigo_projeto or "").strip()
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT link_planilha
                FROM sr_cadastro_equipes_papeis
                WHERE codigo_projeto = %s AND ativo = TRUE
                """,
                (codigo,),
            )
            row = cur.fetchone()
            if row is None:
                cur.execute(
                    """
                    SELECT codigo_projeto
                    FROM sr_cadastro_equipes_papeis
                    WHERE ativo = TRUE
                    ORDER BY codigo_projeto
                    """
                )
                disponiveis = [str(r["codigo_projeto"]) for r in cur.fetchall()]
                raise EquipesPapeisNaoEncontradasNoCadastro(codigo, disponiveis)
    return str(row["link_planilha"]).strip()


def upsert_equipes_papeis(
    config: Configuracoes,
    *,
    codigo_projeto: str | None = None,
    id_projeto: str,
    link_planilha: str,
    coordenadora: str = "",
    atualizado_por: str = "",
    ativo: bool = True,
) -> CadastroEquipesPapeis:
    id_txt = (id_projeto or "").strip()
    link = (link_planilha or "").strip()
    codigo = (codigo_projeto or "").strip() or (extrair_codigo_projeto(id_txt) or "")
    if not codigo:
        raise ValueError(
            "Informe o codigo do projeto (ex.: 0020-26) ou um ID que o contenha."
        )
    if not link:
        raise ValueError("Informe o link da planilha de Equipes e Papeis.")
    if not id_txt:
        id_txt = f"ID: {codigo}"

    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO sr_cadastro_equipes_papeis (
                    codigo_projeto, id_projeto, link_planilha,
                    coordenadora, ativo, atualizado_por
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (codigo_projeto) DO UPDATE
                SET id_projeto = EXCLUDED.id_projeto,
                    link_planilha = EXCLUDED.link_planilha,
                    coordenadora = EXCLUDED.coordenadora,
                    ativo = EXCLUDED.ativo,
                    atualizado_por = EXCLUDED.atualizado_por,
                    atualizado_em = NOW()
                RETURNING id, codigo_projeto, id_projeto, link_planilha,
                          coordenadora, ativo
                """,
                (
                    codigo,
                    id_txt,
                    link,
                    (coordenadora or "").strip(),
                    ativo,
                    (atualizado_por or "").strip() or None,
                ),
            )
            row = cur.fetchone()
        conn.commit()
    assert row is not None
    return _row_equipes(row)


def definir_ativo_equipes_papeis(
    config: Configuracoes, cadastro_id: int, ativo: bool
) -> None:
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE sr_cadastro_equipes_papeis
                SET ativo = %s, atualizado_em = NOW()
                WHERE id = %s
                """,
                (ativo, cadastro_id),
            )
        conn.commit()


def _row_equipes(r: dict) -> CadastroEquipesPapeis:
    return CadastroEquipesPapeis(
        id=int(r["id"]),
        codigo_projeto=str(r["codigo_projeto"]),
        id_projeto=str(r["id_projeto"] or ""),
        link_planilha=str(r["link_planilha"] or ""),
        coordenadora=str(r["coordenadora"] or ""),
        ativo=bool(r["ativo"]),
    )


# ---------------------------------------------------------------------------
# Pasta Drive do cliente (upload do Status Report)
# ---------------------------------------------------------------------------

_RE_PASTA_DRIVE = re.compile(
    r"/folders/([a-zA-Z0-9_-]+)|[?&]id=([a-zA-Z0-9_-]{20,})"
)
_RE_ID_PASTA_SOLTO = re.compile(r"^[a-zA-Z0-9_-]{20,}$")


@dataclass(frozen=True)
class CadastroPastaCliente:
    id: int
    codigo_cliente: str
    nome_cliente: str
    link_pasta: str
    id_pasta_drive: str
    coordenadora: str
    ativo: bool


def extrair_id_pasta_drive(link_ou_id: str) -> str:
    """Extrai o ID de uma pasta do Google Drive a partir do link ou ID puro."""
    valor = (link_ou_id or "").strip()
    if not valor:
        raise ValueError("Informe o link da pasta do Drive.")
    m = _RE_PASTA_DRIVE.search(valor)
    if m:
        return m.group(1) or m.group(2)
    if _RE_ID_PASTA_SOLTO.match(valor):
        return valor
    raise ValueError(
        f"Nao consegui extrair o ID da pasta a partir de: {valor!r}. "
        "Cole o link da pasta no Drive (ex.: https://drive.google.com/drive/folders/...)."
    )


def listar_pastas_cliente(
    config: Configuracoes, *, apenas_ativos: bool = False
) -> list[CadastroPastaCliente]:
    sql = """
        SELECT id, codigo_cliente, nome_cliente, link_pasta, id_pasta_drive,
               coordenadora, ativo
        FROM sr_cadastro_pasta_cliente
    """
    if apenas_ativos:
        sql += " WHERE ativo = TRUE"
    sql += " ORDER BY lower(coordenadora), lower(nome_cliente), codigo_cliente"
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
    return [_row_pasta(r) for r in rows]


def buscar_pasta_cliente(
    config: Configuracoes,
    *,
    codigo_cliente: str = "",
    nome_cliente: str = "",
) -> CadastroPastaCliente | None:
    """Busca pasta ativa por codigo do cliente; fallback pelo nome curto."""
    codigo = (codigo_cliente or "").strip()
    nome = (nome_cliente or "").strip()
    with conexao(config) as conn:
        with conn.cursor() as cur:
            if codigo:
                cur.execute(
                    """
                    SELECT id, codigo_cliente, nome_cliente, link_pasta,
                           id_pasta_drive, coordenadora, ativo
                    FROM sr_cadastro_pasta_cliente
                    WHERE ativo = TRUE AND codigo_cliente = %s
                    LIMIT 1
                    """,
                    (codigo,),
                )
                row = cur.fetchone()
                if row:
                    return _row_pasta(row)
            if nome:
                cur.execute(
                    """
                    SELECT id, codigo_cliente, nome_cliente, link_pasta,
                           id_pasta_drive, coordenadora, ativo
                    FROM sr_cadastro_pasta_cliente
                    WHERE ativo = TRUE AND lower(nome_cliente) = lower(%s)
                    LIMIT 1
                    """,
                    (nome,),
                )
                row = cur.fetchone()
                if row:
                    return _row_pasta(row)
    return None


def upsert_pasta_cliente(
    config: Configuracoes,
    *,
    codigo_cliente: str = "",
    nome_cliente: str,
    link_pasta: str,
    coordenadora: str = "",
    atualizado_por: str = "",
    ativo: bool = True,
) -> CadastroPastaCliente:
    nome = (nome_cliente or "").strip()
    link = (link_pasta or "").strip()
    codigo = (codigo_cliente or "").strip()
    if not nome:
        raise ValueError("Informe o nome do cliente.")
    if not link:
        raise ValueError("Informe o link da pasta no Drive.")
    id_pasta = extrair_id_pasta_drive(link)

    with conexao(config) as conn:
        with conn.cursor() as cur:
            if codigo:
                cur.execute(
                    """
                    SELECT id FROM sr_cadastro_pasta_cliente
                    WHERE codigo_cliente = %s
                    LIMIT 1
                    """,
                    (codigo,),
                )
            else:
                cur.execute(
                    """
                    SELECT id FROM sr_cadastro_pasta_cliente
                    WHERE lower(nome_cliente) = lower(%s)
                      AND (codigo_cliente = '' OR codigo_cliente IS NULL)
                    LIMIT 1
                    """,
                    (nome,),
                )
            existente = cur.fetchone()
            if existente:
                cur.execute(
                    """
                    UPDATE sr_cadastro_pasta_cliente
                    SET nome_cliente = %s,
                        link_pasta = %s,
                        id_pasta_drive = %s,
                        coordenadora = %s,
                        ativo = %s,
                        atualizado_por = %s,
                        atualizado_em = NOW(),
                        codigo_cliente = CASE
                            WHEN %s <> '' THEN %s ELSE codigo_cliente
                        END
                    WHERE id = %s
                    RETURNING id, codigo_cliente, nome_cliente, link_pasta,
                              id_pasta_drive, coordenadora, ativo
                    """,
                    (
                        nome,
                        link,
                        id_pasta,
                        (coordenadora or "").strip(),
                        ativo,
                        (atualizado_por or "").strip() or None,
                        codigo,
                        codigo,
                        int(existente["id"]),
                    ),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO sr_cadastro_pasta_cliente (
                        codigo_cliente, nome_cliente, link_pasta, id_pasta_drive,
                        coordenadora, ativo, atualizado_por
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING id, codigo_cliente, nome_cliente, link_pasta,
                              id_pasta_drive, coordenadora, ativo
                    """,
                    (
                        codigo,
                        nome,
                        link,
                        id_pasta,
                        (coordenadora or "").strip(),
                        ativo,
                        (atualizado_por or "").strip() or None,
                    ),
                )
            row = cur.fetchone()
        conn.commit()
    assert row is not None
    return _row_pasta(row)


def definir_ativo_pasta_cliente(
    config: Configuracoes, cadastro_id: int, ativo: bool
) -> None:
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE sr_cadastro_pasta_cliente
                SET ativo = %s, atualizado_em = NOW()
                WHERE id = %s
                """,
                (ativo, cadastro_id),
            )
        conn.commit()


def _row_pasta(r: dict) -> CadastroPastaCliente:
    return CadastroPastaCliente(
        id=int(r["id"]),
        codigo_cliente=str(r["codigo_cliente"] or ""),
        nome_cliente=str(r["nome_cliente"] or ""),
        link_pasta=str(r["link_pasta"] or ""),
        id_pasta_drive=str(r["id_pasta_drive"] or ""),
        coordenadora=str(r["coordenadora"] or ""),
        ativo=bool(r["ativo"]),
    )


# ---------------------------------------------------------------------------
# Mapeamento de colunas dos paineis (Excel/Sheets)
# ---------------------------------------------------------------------------

PAINEL_PROJETO_FUNCIONAL = "projeto_funcional"
PAINEL_ALVOS = "alvos"
PAINEL_GESTAO_RISCOS = "gestao_riscos"
PAINEL_ACOES_SEMANAIS = "acoes_semanais"
PAINEL_EQUIPES_PAPEIS = "equipes_papeis"

PAINEIS_DISPONIVEIS = (
    (PAINEL_PROJETO_FUNCIONAL, "Projeto Funcional"),
    (PAINEL_ALVOS, "Alvos"),
    (PAINEL_GESTAO_RISCOS, "Gestão de riscos"),
    (PAINEL_ACOES_SEMANAIS, "Ações semanais"),
    (PAINEL_EQUIPES_PAPEIS, "Equipes e papéis"),
)


@dataclass(frozen=True)
class MapeamentoColunaPainel:
    id: int
    painel: str
    campo_interno: str
    rotulo: str
    cabecalhos: str
    extrair: bool
    ordem: int
    ativo: bool

    def aliases(self) -> list[str]:
        partes = re.split(r"[|,\n;]+", self.cabecalhos or "")
        return [p.strip() for p in partes if p.strip()]


def listar_mapeamentos_painel(
    config: Configuracoes,
    painel: str,
    *,
    apenas_ativos: bool = False,
) -> list[MapeamentoColunaPainel]:
    sql = """
        SELECT id, painel, campo_interno, rotulo, cabecalhos,
               extrair, ordem, ativo
        FROM sr_cadastro_mapeamento_painel
        WHERE painel = %s
    """
    if apenas_ativos:
        sql += " AND ativo = TRUE"
    sql += " ORDER BY ordem, id"
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, ((painel or "").strip(),))
            rows = cur.fetchall()
    return [_row_mapa(r) for r in rows]


def upsert_mapeamento_painel(
    config: Configuracoes,
    *,
    painel: str,
    campo_interno: str,
    rotulo: str = "",
    cabecalhos: str = "",
    extrair: bool = True,
    ordem: int = 0,
    atualizado_por: str = "",
    ativo: bool = True,
) -> MapeamentoColunaPainel:
    painel_n = (painel or "").strip()
    campo = (campo_interno or "").strip().lower().replace(" ", "_")
    if not painel_n:
        raise ValueError("Informe o painel.")
    if not campo:
        raise ValueError("Informe o campo interno (ex.: descricao, status).")
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO sr_cadastro_mapeamento_painel (
                    painel, campo_interno, rotulo, cabecalhos,
                    extrair, ordem, ativo, atualizado_por
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (painel, campo_interno) DO UPDATE SET
                    rotulo = EXCLUDED.rotulo,
                    cabecalhos = EXCLUDED.cabecalhos,
                    extrair = EXCLUDED.extrair,
                    ordem = EXCLUDED.ordem,
                    ativo = EXCLUDED.ativo,
                    atualizado_por = EXCLUDED.atualizado_por,
                    atualizado_em = NOW()
                RETURNING id, painel, campo_interno, rotulo, cabecalhos,
                          extrair, ordem, ativo
                """,
                (
                    painel_n,
                    campo,
                    (rotulo or "").strip() or campo,
                    (cabecalhos or "").strip(),
                    extrair,
                    int(ordem or 0),
                    ativo,
                    (atualizado_por or "").strip() or None,
                ),
            )
            row = cur.fetchone()
        conn.commit()
    assert row is not None
    return _row_mapa(row)


def definir_extrair_mapeamento(
    config: Configuracoes, mapeamento_id: int, extrair: bool
) -> None:
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE sr_cadastro_mapeamento_painel
                SET extrair = %s, atualizado_em = NOW()
                WHERE id = %s
                """,
                (extrair, mapeamento_id),
            )
        conn.commit()


def definir_ativo_mapeamento(
    config: Configuracoes, mapeamento_id: int, ativo: bool
) -> None:
    with conexao(config) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE sr_cadastro_mapeamento_painel
                SET ativo = %s, atualizado_em = NOW()
                WHERE id = %s
                """,
                (ativo, mapeamento_id),
            )
        conn.commit()


def _row_mapa(r: dict) -> MapeamentoColunaPainel:
    return MapeamentoColunaPainel(
        id=int(r["id"]),
        painel=str(r["painel"] or ""),
        campo_interno=str(r["campo_interno"] or ""),
        rotulo=str(r["rotulo"] or ""),
        cabecalhos=str(r["cabecalhos"] or ""),
        extrair=bool(r["extrair"]),
        ordem=int(r["ordem"] or 0),
        ativo=bool(r["ativo"]),
    )
