"""Modelos de dominio do Status Report.

Estes modelos sao independentes de Google APIs ou de qualquer detalhe de
infraestrutura. Eles trafegam entre as camadas de aplicacao e renderizacao.
"""
from __future__ import annotations

import re

from dataclasses import dataclass, field
from datetime import date, datetime


def _sanitizar_nome_arquivo(texto: str) -> str:
    """Remove caracteres invalidos em nomes de arquivo no Windows/Drive."""
    return re.sub(r'[\\/:*?"<>|]+', "-", texto).strip()


@dataclass(frozen=True)
class OpcoesSlides:
    """Quais slides a coordenadora quer gerar para o cliente."""

    indice: bool = True
    controle_horas: bool = True
    cronograma: bool = True
    projeto_funcional: bool = True
    assuntos_gerais: bool = True
    alvos: bool = True
    gestao_riscos: bool = True
    acoes_semanais: bool = True
    equipes_papeis: bool = True


@dataclass(frozen=True)
class ClienteFila:
    """Linha da Fila_StatusReport que indica um cliente a ser processado."""

    nome_curto: str
    cliente_id_completo: str
    coordenadora: str
    spreadsheet_origem_id: str
    nome_pdf_customizado: str = ""
    email_coordenadora: str = ""
    codigo_cliente: str = ""
    nr_seq_cliente: str = ""
    nr_seq_proj: str = ""
    nome_projeto: str = ""
    opcoes_slides: OpcoesSlides = field(default_factory=OpcoesSlides)
    assuntos_gerais: str = ""

    def nome_arquivo_pdf(self, data_referencia: date) -> str:
        if self.nome_pdf_customizado:
            return self.nome_pdf_customizado
        data_iso = data_referencia.isoformat()
        projeto = (self.nome_projeto or self.cliente_id_completo).strip()
        projeto = _sanitizar_nome_arquivo(projeto)
        cliente = _sanitizar_nome_arquivo(self.nome_curto.strip())
        return f"Status Report - {cliente} - {projeto} - {data_iso}"


@dataclass(frozen=True)
class DadosRelatorio:
    """Conjunto de dados que alimentam todos os renderizadores de slides."""

    cliente: ClienteFila
    data_referencia: date
    dados_extras: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class ResultadoExecucao:
    """Resultado de processamento de um cliente no pipeline diario."""

    cliente: str
    sucesso: bool
    url_pdf: str
    mensagem: str
    caminhos_locais: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ItemProjetoFuncional:
    """Uma linha da planilha 'Projeto Funcional' de um cliente.

    Apenas os campos usados nos slides sao mantidos; colunas extras da
    planilha de origem (Nivel, Data Entrega, Avaliacao, etc.) sao ignoradas.
    """

    numero: str
    data_registro: str
    modulo: str
    funcao: str
    analista: str
    descricao: str
    prioridade: str
    status: str


@dataclass(frozen=True)
class ProjetoOracle:
    """Projeto ativo de um cliente vindo do ERP (Oracle proj_projeto)."""

    nr_seq_proj: int
    titulo: str

    def rotulo(self) -> str:
        return f"{self.titulo} (#{self.nr_seq_proj})"


@dataclass(frozen=True)
class LinhaHorasPlanejado:
    """Uma linha 'planejada' do Controle de Horas (nivel cronograma).

    Cada `proj_cronograma` traz o total de horas previstas/realizadas e a
    distribuicao mensal uniforme (previsto / n. de meses da vigencia).
    """

    nome_cliente: str
    nr_seq_proj: int
    nome_projeto: str
    seq_crono: int
    objetivo_cronograma: str
    dt_inicio: datetime | None
    dt_fim: datetime | None
    horas_previstas_total: float
    horas_realizado_total: float
    qt_meses: int
    horas_previstas_mes: float


@dataclass(frozen=True)
class LinhaHorasRealizado:
    """Uma linha 'realizada' do Controle de Horas por analista/funcao/mes."""

    nr_seq_proj: int
    seq_crono: int
    mes: str
    cd_executor: int
    analista: str
    funcao: str
    horas_trabalhadas: float


@dataclass(frozen=True)
class LinhaHorasPrevistoEtapa:
    """Previsto de uma etapa do cronograma (Consulta C), com funcao inferida."""

    nr_seq_proj: int
    seq_crono: int
    objetivo_cronograma: str
    crono_inicio: datetime | None
    crono_fim: datetime | None
    seq_etapa: int
    ds_atividade: str
    horas_previstas: float
    dt_inicio_prev: datetime | None
    dt_fim_prev: datetime | None
    funcao: str


@dataclass(frozen=True)
class LinhaMensalHoras:
    """Previsto x Executado de um mes (MM/YYYY)."""

    mes: str
    previsto: float
    executado: float

    @property
    def saldo(self) -> float:
        return round(self.previsto - self.executado, 2)


@dataclass(frozen=True)
class BlocoAnalistaHoras:
    """Horas de um analista (executado por mes) para o slide de analistas."""

    analista: str
    funcao: str
    cd_executor: int
    meses: list[LinhaMensalHoras]
    total_executado: float


@dataclass(frozen=True)
class ControleHoras:
    """Dados agregados do Controle de Horas de um projeto (prontos p/ slide)."""

    nome_cliente: str
    nr_seq_proj: int
    nome_projeto: str
    coordenador: str
    vigencia_inicio: datetime | None
    vigencia_fim: datetime | None
    previsto_total: float
    realizado_total: float
    realizado_por_funcao: dict[str, float]
    previsto_por_funcao: dict[str, float]
    meses: list[LinhaMensalHoras]
    meses_vigencia: list[str]
    mensal_por_funcao: dict[str, list[LinhaMensalHoras]]
    analistas: list[BlocoAnalistaHoras]

    @property
    def saldo_total(self) -> float:
        return round(self.previsto_total - self.realizado_total, 2)


@dataclass(frozen=True)
class LinhaCronogramaCabecalho:
    """Cabecalho do cronograma EL (proj_cronograma)."""

    nr_sequencia: int
    ds_objetivo: str
    qt_horas_prevista: float
    qt_horas_realizado: float
    qt_saldo: float
    dt_inicio: datetime | None
    dt_fim_real: datetime | None
    dt_fim_previsto: datetime | None


@dataclass(frozen=True)
class LinhaCronogramaEtapa:
    """Etapa bruta do cronograma (proj_cron_etapa), com hierarquia."""

    nr_sequencia: int
    ds_atividade: str
    nr_seq_superior: int | None
    dt_inicio: datetime | None
    dt_fim: datetime | None
    dt_inicio_prev: datetime | None
    dt_fim_prev: datetime | None
    qt_hora_prev: float
    qt_hora_real: float
    qt_saldo: float
    ds_risco: str
    nr_seq_apres: int


@dataclass(frozen=True)
class LinhaCronogramaResumo:
    """Linha ja achatada para o slide (com nivel e indentacao)."""

    nr_sequencia: int
    nome: str
    nivel: int
    tem_filhos: bool
    qt_hora_prev: float
    dt_inicio: datetime | None
    dt_fim: datetime | None
    ds_risco: str


@dataclass(frozen=True)
class CronogramaResumido:
    """Cronograma EL + etapas hierarquicas prontas para o slide."""

    cabecalho: LinhaCronogramaCabecalho
    linhas: list[LinhaCronogramaResumo]


@dataclass(frozen=True)
class ProjetoFuncionalAgrupado:
    """Itens do Projeto Funcional separados por status.

    As listas ja vem truncadas ao limite de exibicao do slide, enquanto os
    campos `total_*` guardam a contagem real (usada no titulo dinamico).
    """

    concluidos: list[ItemProjetoFuncional]
    em_andamento: list[ItemProjetoFuncional]
    pendentes: list[ItemProjetoFuncional]
    total_concluidos: int
    total_em_andamento: int
    total_pendentes: int


@dataclass(frozen=True)
class ItemAlvo:
    """Uma linha da planilha semanal de Alvos."""

    origem: str
    dono: str
    descricao: str
    desfecho: str
    eh_grupo: bool = False


@dataclass(frozen=True)
class AlvosSemana:
    """Conteudo da aba semanal mais recente de Alvos."""

    nome_aba: str
    data_aba: date | None
    dt_inicio: str
    dt_final: str
    cliente: str
    itens: list[ItemAlvo]
    total_itens: int


@dataclass(frozen=True)
class ItemRisco:
    """Uma linha da planilha de Gestao de Riscos."""

    data: str
    risco: str
    consequencia: str
    criticidade: str
    medida: str
    responsavel: str
    evidencia: str
    eh_grupo: bool = False


@dataclass(frozen=True)
class GestaoRiscos:
    """Conteudo da aba de Gestao de Riscos (ou aba datada futura)."""

    nome_aba: str
    data_aba: date | None
    itens: list[ItemRisco]
    total_itens: int


@dataclass(frozen=True)
class ItemAcaoSemanal:
    """Uma linha da planilha semanal de Acoes."""

    descricao: str
    responsavel: str
    status: str
    desfecho: str


@dataclass(frozen=True)
class AcoesSemanais:
    """Conteudo da aba semanal mais recente de Acoes."""

    nome_aba: str
    data_aba: date | None
    cliente_projeto: str
    itens: list[ItemAcaoSemanal]
    total_itens: int


@dataclass(frozen=True)
class ItemEquipePapel:
    """Uma linha do snapshot de Equipes e Papeis."""

    papel: str
    dono: str
    key_user: str
    eh_lideranca: bool = False


@dataclass(frozen=True)
class EquipesPapeis:
    """Snapshot da coluna de data mais recente (com dados) de Equipes e Papeis."""

    nome_aba: str
    data_referencia: date | None
    itens: list[ItemEquipePapel]
    total_itens: int
