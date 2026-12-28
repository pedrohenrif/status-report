"""Carregamento e validacao das configuracoes do projeto.

Centraliza tudo que vem do `.env` em um unico objeto imutavel `Configuracoes`,
para que o restante do projeto consuma apenas tipos do dominio.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Configuracoes:
    arquivo_service_account: str
    email_service_account: str
    usuario_delegado: str
    id_planilha_principal: str
    id_apresentacao_modelo: str
    id_pasta_saida: str
    intervalo_coordenadoras: str
    intervalo_cadastro_clientes: str
    fuso_horario: str
    rodar_apenas_dias_uteis: bool
    modo_simulacao: bool
    salvar_download_local: bool
    pasta_download_local: str
    oracle_usuario: str
    oracle_senha: str
    oracle_host: str
    oracle_porta: int
    oracle_service_name: str
    oracle_client_lib_dir: str
    oracle_schema: str
    postgres_host: str
    postgres_porta: int
    postgres_db: str
    postgres_usuario: str
    postgres_senha: str
    postgres_connect_timeout: int
    postgres_admin_users: tuple[str, ...]

    def pasta_download_local_resolvida(self) -> Path:
        if self.pasta_download_local:
            return Path(self.pasta_download_local).expanduser()
        return Path.home() / "Downloads" / "Status Report GHR"

    def oracle_configurado(self) -> bool:
        return bool(
            self.oracle_host
            and self.oracle_service_name
            and self.oracle_usuario
            and self.oracle_senha
        )

    def oracle_dsn(self) -> str:
        return f"{self.oracle_host}:{self.oracle_porta}/{self.oracle_service_name}"

    def postgres_configurado(self) -> bool:
        return bool(
            self.postgres_host
            and self.postgres_db
            and self.postgres_usuario
            and self.postgres_senha
        )

    def validar(self) -> None:
        caminho = Path(self.arquivo_service_account)
        if not caminho.exists():
            raise FileNotFoundError(
                f"Arquivo da service account nao encontrado: {caminho}"
            )


def carregar_configuracoes() -> Configuracoes:
    pasta_base, env_carregado = _carregar_dotenv()
    try:
        arquivo_sa = _obrigatoria("GOOGLE_SERVICE_ACCOUNT_FILE")
    except ValueError:
        if not env_carregado:
            raise ValueError(
                "Arquivo .env nao encontrado ao lado do executavel.\n"
                f"Pasta esperada: {pasta_base}\n"
                "A pasta GeradorStatusReport precisa conter .env e credentials\\ "
                "(envie/extraia a pasta inteira, nao so o .exe)."
            ) from None
        raise ValueError(
            "Variavel obrigatoria ausente no .env: GOOGLE_SERVICE_ACCOUNT_FILE\n"
            f"Arquivo lido: {pasta_base / '.env'}"
        ) from None

    return Configuracoes(
        arquivo_service_account=_resolver_caminho(arquivo_sa, pasta_base),
        email_service_account=os.getenv("GOOGLE_SERVICE_ACCOUNT_EMAIL", "").strip(),
        usuario_delegado=os.getenv("GOOGLE_DELEGATED_USER", "").strip(),
        id_planilha_principal=_obrigatoria("GOOGLE_SPREADSHEET_ID"),
        id_apresentacao_modelo=_obrigatoria("GOOGLE_TEMPLATE_PRESENTATION_ID"),
        id_pasta_saida=_obrigatoria("GOOGLE_OUTPUT_FOLDER_ID"),
        intervalo_coordenadoras=os.getenv(
            "GOOGLE_COORD_RANGE",
            os.getenv("GOOGLE_CLIENT_QUEUE_RANGE", "Coord_Status_Report!A2:C"),
        ),
        intervalo_cadastro_clientes=os.getenv(
            "GOOGLE_CLIENTS_RANGE", "Clientes!A2:G"
        ),
        fuso_horario=os.getenv("TIMEZONE", "America/Sao_Paulo"),
        rodar_apenas_dias_uteis=_para_bool(os.getenv("RUN_ONLY_WEEKDAYS", "true")),
        modo_simulacao=_para_bool(os.getenv("DRY_RUN", "false")),
        salvar_download_local=_para_bool(os.getenv("SAVE_LOCAL_DOWNLOAD", "true")),
        pasta_download_local=os.getenv("LOCAL_DOWNLOAD_FOLDER", "").strip(),
        oracle_usuario=os.getenv("ORACLE_USER", "").strip(),
        oracle_senha=os.getenv("ORACLE_PASSWORD", ""),
        oracle_host=os.getenv("ORACLE_HOST", "").strip(),
        oracle_porta=_para_int(os.getenv("ORACLE_PORT", "1521"), 1521),
        oracle_service_name=os.getenv("ORACLE_SERVICE_NAME", "").strip(),
        oracle_client_lib_dir=os.getenv("ORACLE_CLIENT_LIB_DIR", "").strip(),
        oracle_schema=os.getenv("ORACLE_SCHEMA", "").strip(),
        postgres_host=os.getenv("POSTGRES_HOST", "").strip(),
        postgres_porta=_para_int(os.getenv("POSTGRES_PORT", "5432"), 5432),
        postgres_db=os.getenv("POSTGRES_DB", "").strip(),
        postgres_usuario=os.getenv("POSTGRES_USER", "").strip(),
        postgres_senha=os.getenv("POSTGRES_PASSWORD", ""),
        postgres_connect_timeout=_para_int(
            os.getenv("POSTGRES_CONNECT_TIMEOUT", "3"), 3
        ),
        postgres_admin_users=_lista_csv(os.getenv("POSTGRES_ADMIN_USERS", "")),
    )


def _pasta_base_app() -> Path:
    """Pasta onde devem ficar .env e credentials/ (ao lado do .exe ou raiz do projeto)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    # src/status_report/configuracao.py -> raiz do repositorio
    return Path(__file__).resolve().parents[2]


def _carregar_dotenv() -> tuple[Path, bool]:
    """Carrega o .env da pasta do app. Retorna (pasta_base, encontrou_arquivo)."""
    pasta = _pasta_base_app()
    candidatos = [
        pasta / ".env",
        pasta / "env",  # fallback se o zip/explorer esconder arquivos com ponto
        Path.cwd() / ".env",
    ]
    for caminho in candidatos:
        if caminho.is_file():
            load_dotenv(caminho, override=True)
            return pasta, True
    # Ultimo recurso: procura .env no cwd padrao do dotenv (sem falhar).
    load_dotenv(override=False)
    return pasta, (pasta / ".env").is_file() or (Path.cwd() / ".env").is_file()


def _resolver_caminho(caminho: str, pasta_base: Path) -> str:
    """Resolve caminhos relativos do .env em relacao a pasta do app (nao ao cwd)."""
    path = Path(caminho).expanduser()
    if not path.is_absolute():
        path = (pasta_base / path).resolve()
    return str(path)


def _obrigatoria(chave: str) -> str:
    valor = os.getenv(chave, "").strip()
    if not valor:
        raise ValueError(f"Variavel obrigatoria ausente: {chave}")
    return valor


def _para_bool(bruto: str) -> bool:
    return bruto.strip().lower() in {"1", "true", "yes", "y", "sim"}


def _para_int(bruto: str, padrao: int) -> int:
    try:
        return int(str(bruto).strip())
    except (TypeError, ValueError):
        return padrao


def _lista_csv(bruto: str) -> tuple[str, ...]:
    itens = []
    for parte in (bruto or "").split(","):
        nome = parte.strip()
        if nome:
            itens.append(nome)
    return tuple(itens)
