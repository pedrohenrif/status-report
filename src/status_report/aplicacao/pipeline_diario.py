"""Pipeline diario do Status Report.

Responsabilidades:

1. Validar dia util (segunda a sexta) salvo execucao forcada.
2. Buscar fila de clientes do dia.
3. Para cada cliente:
   - copiar template no Drive,
   - aplicar substituicoes de todos os renderizadores ativos,
   - publicar copia no Drive e salvar .pptx localmente (opcional),
   - opcionalmente remover a copia temporaria do Slides.
"""
from __future__ import annotations

import ssl
import time
from datetime import date, datetime
from typing import Callable
from zoneinfo import ZoneInfo

from status_report.aplicacao.agregacao_controle_horas import montar_controle_horas
from status_report.aplicacao.agregacao_cronograma import (
    escolher_cabecalho_cronograma,
    montar_cronograma_resumido,
)
from status_report.aplicacao.fila_clientes import buscar_clientes_do_dia
from status_report.aplicacao.projeto_funcional import agrupar_por_status
from status_report.aplicacao.render_acoes_semanais import (
    renderizar_tabela_acoes_semanais,
    substituicoes_acoes_semanais,
)
from status_report.aplicacao.render_alvos import (
    renderizar_tabela_alvos,
    substituicoes_alvos,
)
from status_report.aplicacao.render_equipes_papeis import (
    renderizar_tabelas_equipes_papeis,
    substituicoes_equipes_papeis,
)
from status_report.aplicacao.render_gestao_riscos import (
    renderizar_tabela_gestao_riscos,
    substituicoes_gestao_riscos,
)
from status_report.aplicacao.render_controle_horas import renderizar_controle_horas
from status_report.aplicacao.render_cronograma import renderizar_cronograma
from status_report.aplicacao.render_projeto_funcional import (
    renderizar_tabelas_projeto_funcional,
    substituicoes_quantidade_projeto_funcional,
)
from status_report.aplicacao.renderizacao_relatorio import (
    coletar_substituicoes_de_todos,
)
from status_report.configuracao import Configuracoes
from status_report.dominio.modelos import (
    AcoesSemanais,
    AlvosSemana,
    ClienteFila,
    DadosRelatorio,
    EquipesPapeis,
    GestaoRiscos,
    ProjetoFuncionalAgrupado,
    ResultadoExecucao,
)
from status_report.infraestrutura.autenticacao_google import (
    ServicosGoogle,
    construir_servicos_google,
)
from status_report.infraestrutura.repositorio_apresentacao import (
    aplicar_substituicoes,
)
from status_report.infraestrutura.repositorio_drive import (
    baixar_apresentacoes_locais,
    copiar_apresentacao,
    copiar_arquivo_para_pasta,
    criar_ou_obter_pasta_cliente_mes_dia,
    criar_ou_obter_pasta_coordenadora_data,
    obter_link_arquivo,
    remover_arquivo,
    verificar_acesso_pasta,
)
from status_report.infraestrutura.repositorio_cadastros import (
    AcoesSemanaisNaoEncontradasNoCadastro,
    AlvosNaoEncontradoNoCadastro,
    EquipesPapeisNaoEncontradasNoCadastro,
    GestaoRiscosNaoEncontradaNoCadastro,
    ProjetoNaoEncontradoNoCadastro,
    buscar_link_acoes_semanais,
    buscar_link_alvos,
    buscar_link_equipes_papeis,
    buscar_link_gestao_riscos,
    buscar_link_projeto_funcional,
    extrair_codigo_projeto,
)
from status_report.infraestrutura.repositorio_oracle import (
    consultar_cronograma_cabecalho,
    consultar_cronograma_etapas,
    consultar_horas_planejado,
    consultar_horas_previsto_etapas,
    consultar_horas_realizado,
)
from status_report.infraestrutura.repositorio_acoes_semanais import (
    extrair_id_planilha as extrair_id_planilha_acoes,
    ler_acoes_semanais,
)
from status_report.infraestrutura.repositorio_equipes_papeis import (
    extrair_id_planilha as extrair_id_planilha_equipes,
    ler_equipes_papeis,
)
from status_report.infraestrutura.repositorio_alvos import (
    extrair_id_planilha as extrair_id_planilha_alvos,
    ler_alvos_semana,
)
from status_report.infraestrutura.repositorio_gestao_riscos import (
    extrair_id_planilha as extrair_id_planilha_riscos,
    ler_gestao_riscos,
)
from status_report.infraestrutura.repositorio_projeto_funcional import (
    extrair_id_planilha,
    ler_itens_projeto_funcional,
)
from status_report.infraestrutura.repositorio_slides_modelo import (
    duplicar_slide,
    indice_do_slide,
    mapear_slides_modelo,
    mover_slides,
    remover_slides,
)
from status_report.renderizadores.registro import RENDERIZADORES_ATIVOS

LogFn = Callable[[str, str], None]

_MARCADORES_MODELO = (
    "MODELO_INDICE",
    "MODELO_CONTROLE_HORAS",
    "MODELO_CONTROLE_HORAS_ANALISTAS",
    "MODELO_CRONOGRAMA",
    "MODELO_PF_CONCLUIDOS",
    "MODELO_PF_PENDENTES",
    "MODELO_PF_EM_ANDAMENTO",
    "MODELO_ASSUNTOS_GERAIS",
    "MODELO_ALVOS",
    "MODELO_GESTAO_RISCOS",
    "MODELO_ACOES_SEMANAIS",
    "MODELO_EQUIPES_PAPEIS",
)

_MARCADORES_PF = (
    "MODELO_PF_CONCLUIDOS",
    "MODELO_PF_PENDENTES",
    "MODELO_PF_EM_ANDAMENTO",
)


def _sem_log(mensagem: str, tag: str = "info") -> None:
    return None


def _eh_erro_rede_transiente(erro: BaseException) -> bool:
    texto = str(erro).lower()
    if isinstance(erro, (TimeoutError, ConnectionError, ssl.SSLError)):
        return True
    return any(
        trecho in texto
        for trecho in (
            "eof occurred in violation of protocol",
            "ssl",
            "connection reset",
            "timed out",
            "temporarily unavailable",
            "503",
            "502",
            "429",
        )
    )


def _processar_cliente_com_retry(
    configuracoes: Configuracoes,
    servicos: ServicosGoogle,
    cliente: ClienteFila,
    data_referencia: date,
    log_fn: LogFn = _sem_log,
    tentativas: int = 3,
) -> ResultadoExecucao:
    """Chama ``_processar_cliente`` com novas tentativas em falha SSL/rede."""
    ultimo: BaseException | None = None
    for tentativa in range(1, tentativas + 1):
        try:
            return _processar_cliente(
                configuracoes=configuracoes,
                servicos=servicos,
                cliente=cliente,
                data_referencia=data_referencia,
                log_fn=log_fn,
            )
        except Exception as erro:
            ultimo = erro
            if tentativa >= tentativas or not _eh_erro_rede_transiente(erro):
                raise
            log_fn(
                f"Falha de rede/SSL em {cliente.nome_curto} "
                f"(tentativa {tentativa}/{tentativas}). Tentando de novo...",
                "aviso",
            )
            time.sleep(1.5 * tentativa)
    assert ultimo is not None
    raise ultimo


def executar_pipeline_diario(
    configuracoes: Configuracoes,
    data_referencia: date,
    forcar_execucao: bool = False,
) -> list[ResultadoExecucao]:
    if (
        configuracoes.rodar_apenas_dias_uteis
        and not forcar_execucao
        and data_referencia.weekday() >= 5
    ):
        return [
            ResultadoExecucao(
                cliente="-",
                sucesso=True,
                url_pdf="",
                mensagem="Execucao ignorada: fim de semana.",
            )
        ]

    servicos = construir_servicos_google(configuracoes)
    clientes = buscar_clientes_do_dia(
        sheets=servicos.sheets,
        configuracoes=configuracoes,
        data_referencia=data_referencia,
    )
    if not clientes:
        return [
            ResultadoExecucao(
                cliente="-",
                sucesso=True,
                url_pdf="",
                mensagem="Nenhum cliente na fila para hoje.",
            )
        ]

    resultados: list[ResultadoExecucao] = []
    for cliente in clientes:
        try:
            resultado = _processar_cliente_com_retry(
                configuracoes=configuracoes,
                servicos=servicos,
                cliente=cliente,
                data_referencia=data_referencia,
            )
        except Exception as erro:
            resultado = ResultadoExecucao(
                cliente=cliente.nome_curto,
                sucesso=False,
                url_pdf="",
                mensagem=f"Erro no processamento: {erro}",
            )
        resultados.append(resultado)
    return resultados


def construir_data_referencia(fuso_horario: str) -> date:
    fuso = ZoneInfo(fuso_horario)
    return datetime.now(tz=fuso).date()


def _processar_cliente(
    configuracoes: Configuracoes,
    servicos: ServicosGoogle,
    cliente: ClienteFila,
    data_referencia: date,
    log_fn: LogFn = _sem_log,
) -> ResultadoExecucao:
    if configuracoes.modo_simulacao:
        return ResultadoExecucao(
            cliente=cliente.nome_curto,
            sucesso=True,
            url_pdf="",
            mensagem="MODO_SIMULACAO: cliente identificado e pronto para processamento.",
        )

    dados = DadosRelatorio(cliente=cliente, data_referencia=data_referencia)
    substituicoes = coletar_substituicoes_de_todos(
        renderizadores=RENDERIZADORES_ATIVOS,
        dados=dados,
    )

    id_subpasta = criar_ou_obter_pasta_coordenadora_data(
        drive=servicos.drive,
        id_pasta_saida=configuracoes.id_pasta_saida,
        nome_coordenadora=cliente.coordenadora,
        data_referencia=data_referencia,
    )
    nome_arquivo = cliente.nome_arquivo_pdf(data_referencia)
    id_copia = copiar_apresentacao(
        drive=servicos.drive,
        id_modelo=configuracoes.id_apresentacao_modelo,
        nome_da_copia=nome_arquivo,
        id_pasta_destino=id_subpasta,
    )
    try:
        modelos = mapear_slides_modelo(servicos.slides, id_copia)
        opcoes = cliente.opcoes_slides
        slides_para_remover: list[str] = []

        id_indice = modelos.get("MODELO_INDICE")
        if not opcoes.indice:
            log_fn("Índice desmarcado — slide omitido.", "info")
            if id_indice:
                slides_para_remover.append(id_indice)

        grupos = None
        if opcoes.projeto_funcional:
            grupos = _carregar_grupos_projeto_funcional(
                configuracoes=configuracoes,
                servicos=servicos,
                cliente=cliente,
                log_fn=log_fn,
            )
        else:
            log_fn("Projeto Funcional desmarcado — slide omitido.", "info")
            slides_para_remover.extend(
                modelos[m] for m in _MARCADORES_PF if m in modelos
            )

        if grupos is not None:
            substituicoes.update(substituicoes_quantidade_projeto_funcional(grupos))
        else:
            substituicoes.update(
                {
                    "{{QTD_CONCLUIDOS}}": "0",
                    "{{QTD_PENDENTES}}": "0",
                    "{{QTD_EM_ANDAMENTO}}": "0",
                }
            )
            if opcoes.projeto_funcional:
                slides_para_remover.extend(
                    modelos[m] for m in _MARCADORES_PF if m in modelos
                )

        # Assuntos gerais: texto colado na GUI; sem texto ou desmarcado -> remove.
        id_assuntos = modelos.get("MODELO_ASSUNTOS_GERAIS")
        texto_assuntos = (cliente.assuntos_gerais or "").strip()
        if not opcoes.assuntos_gerais:
            log_fn("Assuntos gerais desmarcado — slide omitido.", "info")
            if id_assuntos:
                slides_para_remover.append(id_assuntos)
            substituicoes["{{ASSUNTOS_GERAIS}}"] = ""
        elif not texto_assuntos:
            log_fn(
                "Assuntos gerais sem texto — slide omitido (cole no popup ao gerar).",
                "aviso",
            )
            if id_assuntos:
                slides_para_remover.append(id_assuntos)
            substituicoes["{{ASSUNTOS_GERAIS}}"] = ""

        alvos = None
        id_alvos = modelos.get("MODELO_ALVOS")
        if opcoes.alvos:
            alvos = _carregar_alvos(
                configuracoes=configuracoes,
                servicos=servicos,
                cliente=cliente,
                log_fn=log_fn,
            )
            if alvos is not None:
                substituicoes.update(substituicoes_alvos(alvos))
            else:
                substituicoes.update(
                    {
                        "{{QTD_ALVOS}}": "0",
                        "{{ALVOS_ABA}}": "",
                        "{{ALVOS_DT_INICIO}}": "",
                        "{{ALVOS_DT_FINAL}}": "",
                        "{{ALVOS_CLIENTE}}": "",
                    }
                )
                if id_alvos:
                    slides_para_remover.append(id_alvos)
        else:
            log_fn("Alvos desmarcado — slide omitido.", "info")
            if id_alvos:
                slides_para_remover.append(id_alvos)
            substituicoes.update(
                {
                    "{{QTD_ALVOS}}": "0",
                    "{{ALVOS_ABA}}": "",
                    "{{ALVOS_DT_INICIO}}": "",
                    "{{ALVOS_DT_FINAL}}": "",
                    "{{ALVOS_CLIENTE}}": "",
                }
            )

        riscos = None
        id_riscos = modelos.get("MODELO_GESTAO_RISCOS")
        if opcoes.gestao_riscos:
            riscos = _carregar_gestao_riscos(
                configuracoes=configuracoes,
                servicos=servicos,
                cliente=cliente,
                log_fn=log_fn,
            )
            if riscos is not None and riscos.total_itens > 0:
                substituicoes.update(substituicoes_gestao_riscos(riscos))
            else:
                if riscos is not None and riscos.total_itens == 0:
                    log_fn(
                        "Gestão de riscos sem itens — slide omitido.",
                        "aviso",
                    )
                substituicoes.update(
                    {"{{QTD_RISCOS}}": "0", "{{RISCOS_ABA}}": ""}
                )
                if id_riscos:
                    slides_para_remover.append(id_riscos)
                riscos = None
        else:
            log_fn("Gestão de riscos desmarcada — slide omitido.", "info")
            if id_riscos:
                slides_para_remover.append(id_riscos)
            substituicoes.update({"{{QTD_RISCOS}}": "0", "{{RISCOS_ABA}}": ""})

        acoes = None
        id_acoes = modelos.get("MODELO_ACOES_SEMANAIS")
        if opcoes.acoes_semanais:
            acoes = _carregar_acoes_semanais(
                configuracoes=configuracoes,
                servicos=servicos,
                cliente=cliente,
                log_fn=log_fn,
            )
            if acoes is not None and acoes.total_itens > 0:
                substituicoes.update(substituicoes_acoes_semanais(acoes))
            else:
                if acoes is not None and acoes.total_itens == 0:
                    log_fn("Ações semanais sem itens — slide omitido.", "aviso")
                substituicoes.update(
                    {
                        "{{QTD_ACOES}}": "0",
                        "{{ACOES_ABA}}": "",
                        "{{ACOES_DATA}}": "",
                        "{{ACOES_CLIENTE}}": "",
                    }
                )
                if id_acoes:
                    slides_para_remover.append(id_acoes)
                acoes = None
        else:
            log_fn("Ações semanais desmarcadas — slide omitido.", "info")
            if id_acoes:
                slides_para_remover.append(id_acoes)
            substituicoes.update(
                {
                    "{{QTD_ACOES}}": "0",
                    "{{ACOES_ABA}}": "",
                    "{{ACOES_DATA}}": "",
                    "{{ACOES_CLIENTE}}": "",
                }
            )

        equipes = None
        id_equipes = modelos.get("MODELO_EQUIPES_PAPEIS")
        if opcoes.equipes_papeis:
            equipes = _carregar_equipes_papeis(
                configuracoes=configuracoes,
                servicos=servicos,
                cliente=cliente,
                log_fn=log_fn,
            )
            if equipes is not None and equipes.total_itens > 0:
                substituicoes.update(substituicoes_equipes_papeis(equipes))
            else:
                if equipes is not None and equipes.total_itens == 0:
                    log_fn("Equipes e papéis sem itens — slide omitido.", "aviso")
                substituicoes.update(
                    {
                        "{{QTD_EQUIPES}}": "0",
                        "{{EQUIPES_DATA}}": "",
                        "{{EQUIPES_ABA}}": "",
                    }
                )
                if id_equipes:
                    slides_para_remover.append(id_equipes)
                equipes = None
        else:
            log_fn("Equipes e papéis desmarcado — slide omitido.", "info")
            if id_equipes:
                slides_para_remover.append(id_equipes)
            substituicoes.update(
                {
                    "{{QTD_EQUIPES}}": "0",
                    "{{EQUIPES_DATA}}": "",
                    "{{EQUIPES_ABA}}": "",
                }
            )

        # Limpa os marcadores de modelo ({{MODELO_*}}) da apresentacao gerada.
        for marcador in _MARCADORES_MODELO:
            substituicoes[f"{{{{{marcador}}}}}"] = ""

        aplicar_substituicoes(
            slides=servicos.slides,
            id_apresentacao=id_copia,
            substituicoes=substituicoes,
        )

        if opcoes.controle_horas:
            _renderizar_controle_horas(
                configuracoes=configuracoes,
                servicos=servicos,
                cliente=cliente,
                id_copia=id_copia,
                modelos=modelos,
                slides_para_remover=slides_para_remover,
                data_referencia=data_referencia,
                log_fn=log_fn,
            )
        else:
            log_fn("Controle de Horas desmarcado — slide omitido.", "info")
            for m in ("MODELO_CONTROLE_HORAS", "MODELO_CONTROLE_HORAS_ANALISTAS"):
                if m in modelos:
                    slides_para_remover.append(modelos[m])

        if opcoes.cronograma:
            _renderizar_cronograma(
                configuracoes=configuracoes,
                servicos=servicos,
                cliente=cliente,
                id_copia=id_copia,
                modelos=modelos,
                slides_para_remover=slides_para_remover,
                log_fn=log_fn,
            )
        else:
            log_fn("Cronograma desmarcado — slide omitido.", "info")
            if "MODELO_CRONOGRAMA" in modelos:
                slides_para_remover.append(modelos["MODELO_CRONOGRAMA"])

        if grupos is not None:
            slides_por_chave = {
                chave: modelos[marcador]
                for chave, marcador in (
                    ("concluidos", "MODELO_PF_CONCLUIDOS"),
                    ("pendentes", "MODELO_PF_PENDENTES"),
                    ("em_andamento", "MODELO_PF_EM_ANDAMENTO"),
                )
                if marcador in modelos
            }
            renderizar_tabelas_projeto_funcional(
                slides=servicos.slides,
                presentation_id=id_copia,
                grupos=grupos,
                slides_por_chave=slides_por_chave or None,
            )

        if alvos is not None and id_alvos:
            renderizar_tabela_alvos(
                slides=servicos.slides,
                presentation_id=id_copia,
                alvos=alvos,
                slide_id=id_alvos,
            )

        if riscos is not None and id_riscos:
            renderizar_tabela_gestao_riscos(
                slides=servicos.slides,
                presentation_id=id_copia,
                dados=riscos,
                slide_id=id_riscos,
            )

        if acoes is not None and id_acoes:
            renderizar_tabela_acoes_semanais(
                slides=servicos.slides,
                presentation_id=id_copia,
                dados=acoes,
                slide_id=id_acoes,
            )

        if equipes is not None and id_equipes:
            ids_eq = [id_equipes]
            n_lotes = max(
                1,
                (len(equipes.itens) + 20) // 21,
            )
            n_lotes = min(n_lotes, 2)
            for _ in range(n_lotes - 1):
                copia = duplicar_slide(servicos.slides, id_copia, id_equipes)
                base = indice_do_slide(servicos.slides, id_copia, ids_eq[-1])
                mover_slides(servicos.slides, id_copia, [copia], base + 1)
                ids_eq.append(copia)
            sobra = renderizar_tabelas_equipes_papeis(
                slides=servicos.slides,
                presentation_id=id_copia,
                dados=equipes,
                slide_ids=ids_eq,
            )
            slides_para_remover.extend(sobra)

        # Dedup ids (pode marcar o mesmo slide mais de uma vez)
        if slides_para_remover:
            unicos = list(dict.fromkeys(slides_para_remover))
            remover_slides(servicos.slides, id_copia, unicos)

        link_arquivo = obter_link_arquivo(drive=servicos.drive, id_arquivo=id_copia)
        _publicar_na_pasta_cliente(
            configuracoes=configuracoes,
            servicos=servicos,
            cliente=cliente,
            data_referencia=data_referencia,
            id_copia=id_copia,
            nome_arquivo=nome_arquivo,
            log_fn=log_fn,
        )
        caminhos_locais = _salvar_download_local(
            configuracoes=configuracoes,
            servicos=servicos,
            id_copia=id_copia,
            data_referencia=data_referencia,
            nome_arquivo=nome_arquivo,
            nome_coordenadora=cliente.coordenadora,
            log_fn=log_fn,
        )
    except Exception:
        remover_arquivo(drive=servicos.drive, id_arquivo=id_copia)
        raise

    return ResultadoExecucao(
        cliente=cliente.nome_curto,
        sucesso=True,
        url_pdf=link_arquivo,
        mensagem="Apresentacao publicada com sucesso.",
        caminhos_locais=caminhos_locais,
    )


def _publicar_na_pasta_cliente(
    configuracoes: Configuracoes,
    servicos: ServicosGoogle,
    cliente: ClienteFila,
    data_referencia: date,
    id_copia: str,
    nome_arquivo: str,
    log_fn: LogFn,
) -> None:
    """Copia o Status Report para a pasta do cliente (backup continua na pasta GHR)."""
    from status_report.infraestrutura.repositorio_cadastros import buscar_pasta_cliente
    from status_report.infraestrutura.repositorio_postgres import PostgresVpnIndisponivel

    email_delegado = (configuracoes.usuario_delegado or "").strip() or "o usuário Google delegado"
    try:
        pasta = buscar_pasta_cliente(
            configuracoes,
            codigo_cliente=cliente.codigo_cliente,
            nome_cliente=cliente.nome_curto,
        )
    except PostgresVpnIndisponivel:
        log_fn(
            "Aviso: sem Postgres/VPN — nao foi possivel consultar a pasta do cliente. "
            "Mantido so o backup GHR.",
            "aviso",
        )
        return
    if pasta is None:
        log_fn(
            f"Aviso: pasta Drive do cliente '{cliente.nome_curto}' nao cadastrada "
            "(aba Cadastros → Pastas dos clientes). Mantido so o backup GHR.",
            "aviso",
        )
        return

    id_pasta = (pasta.id_pasta_drive or "").strip()
    if not id_pasta:
        log_fn(
            f"Aviso: cadastro de pasta do cliente '{cliente.nome_curto}' sem ID Drive.",
            "aviso",
        )
        return

    ok, detalhe = verificar_acesso_pasta(servicos.drive, id_pasta)
    if not ok:
        if detalhe == "sem_acesso":
            log_fn(
                f"Aviso: sem acesso a pasta do cliente '{cliente.nome_curto}'. "
                f"Compartilhe a pasta com {email_delegado} (Editor) e tente novamente.",
                "aviso",
            )
        else:
            log_fn(
                f"Aviso: nao foi possivel acessar a pasta do cliente "
                f"'{cliente.nome_curto}': {detalhe}",
                "aviso",
            )
        return

    try:
        id_destino = criar_ou_obter_pasta_cliente_mes_dia(
            drive=servicos.drive,
            id_pasta_cliente=id_pasta,
            data_referencia=data_referencia,
            nome_cliente=cliente.nome_curto,
        )
        id_copia_cliente = copiar_arquivo_para_pasta(
            drive=servicos.drive,
            id_arquivo=id_copia,
            id_pasta_destino=id_destino,
            nome=nome_arquivo,
        )
        link_cliente = obter_link_arquivo(servicos.drive, id_copia_cliente)
        log_fn(
            f"Copia na pasta do cliente ({detalhe} / "
            f"{data_referencia.strftime('%Y-%m')}): {link_cliente}",
            "ok",
        )
    except Exception as erro:  # noqa: BLE001
        texto = str(erro).lower()
        if "not found" in texto or "403" in texto or "404" in texto:
            log_fn(
                f"Aviso: falha ao gravar na pasta do cliente '{cliente.nome_curto}'. "
                f"Verifique se {email_delegado} tem permissao de Editor na pasta.",
                "aviso",
            )
        else:
            log_fn(
                f"Aviso: falha ao publicar na pasta do cliente '{cliente.nome_curto}': {erro}",
                "aviso",
            )


def _salvar_download_local(
    configuracoes: Configuracoes,
    servicos: ServicosGoogle,
    id_copia: str,
    data_referencia: date,
    nome_arquivo: str,
    nome_coordenadora: str,
    log_fn: LogFn,
) -> list[str]:
    if not configuracoes.salvar_download_local:
        return []
    salvos, avisos = baixar_apresentacoes_locais(
        drive=servicos.drive,
        id_apresentacao=id_copia,
        pasta_base=configuracoes.pasta_download_local_resolvida(),
        data_referencia=data_referencia,
        nome_arquivo=nome_arquivo,
        nome_coordenadora=nome_coordenadora,
    )
    for caminho in salvos:
        rotulo = "PDF" if caminho.suffix.lower() == ".pdf" else "PowerPoint"
        log_fn(f"{rotulo} salvo localmente: {caminho}", "ok")
    for aviso in avisos:
        log_fn(f"Aviso: {aviso}", "aviso")
    return [str(caminho) for caminho in salvos]


def _renderizar_controle_horas(
    configuracoes: Configuracoes,
    servicos: ServicosGoogle,
    cliente: ClienteFila,
    id_copia: str,
    modelos: dict[str, str],
    slides_para_remover: list[str],
    data_referencia: date,
    log_fn: LogFn,
) -> None:
    """Preenche os slides de Controle de Horas ou os marca para remocao."""
    id_principal = modelos.get("MODELO_CONTROLE_HORAS")
    id_analistas = modelos.get("MODELO_CONTROLE_HORAS_ANALISTAS")
    if id_principal is None:
        return

    ch = _carregar_controle_horas(configuracoes, cliente, log_fn)
    if ch is None:
        slides_para_remover.extend(
            sid for sid in (id_principal, id_analistas) if sid
        )
        return

    ids_analistas: list[str] = []
    if id_analistas:
        analistas = [b for b in ch.analistas if b.funcao == "ANALISTA"]
        if analistas:
            lotes = max(1, (len(analistas) + 2) // 3)
            ids_analistas = [id_analistas]
            for _ in range(lotes - 1):
                copia = duplicar_slide(servicos.slides, id_copia, id_analistas)
                base = indice_do_slide(servicos.slides, id_copia, id_analistas)
                mover_slides(servicos.slides, id_copia, [copia], base + 1)
                ids_analistas.append(copia)
        else:
            # 1 FTE: so a tabela Analista no slide principal; remove o modelo.
            slides_para_remover.append(id_analistas)

    slides_para_remover.extend(
        renderizar_controle_horas(
            slides=servicos.slides,
            presentation_id=id_copia,
            slide_principal_id=id_principal,
            slide_analistas_ids=ids_analistas or None,
            ch=ch,
            data_referencia=data_referencia,
        )
    )


def _carregar_controle_horas(
    configuracoes: Configuracoes,
    cliente: ClienteFila,
    log_fn: LogFn,
):
    """Consulta o ERP e agrega o Controle de Horas do projeto selecionado."""
    if not configuracoes.oracle_configurado():
        log_fn("Aviso: Oracle nao configurado; Controle de Horas nao gerado.", "aviso")
        return None
    nr_seq_proj = (cliente.nr_seq_proj or "").strip()
    if not nr_seq_proj:
        log_fn(
            "Aviso: projeto nao selecionado; Controle de Horas nao gerado.", "aviso"
        )
        return None
    nr_seq_cliente = (cliente.nr_seq_cliente or "").strip() or 0
    try:
        planejado = consultar_horas_planejado(configuracoes, nr_seq_cliente, nr_seq_proj)
        realizado = consultar_horas_realizado(configuracoes, nr_seq_cliente, nr_seq_proj)
        previsto_etapas = consultar_horas_previsto_etapas(
            configuracoes, nr_seq_cliente, nr_seq_proj
        )
    except Exception as erro:
        log_fn(f"Aviso: falha ao consultar Controle de Horas no ERP: {erro}", "aviso")
        return None

    ch = montar_controle_horas(planejado, realizado, previsto_etapas)
    if ch is None:
        log_fn("Aviso: sem dados de Controle de Horas para o projeto.", "aviso")
    else:
        log_fn(
            f"Controle de Horas: previsto {ch.previsto_total}h, "
            f"realizado {ch.realizado_total}h.",
            "info",
        )
    return ch


def _renderizar_cronograma(
    configuracoes: Configuracoes,
    servicos: ServicosGoogle,
    cliente: ClienteFila,
    id_copia: str,
    modelos: dict[str, str],
    slides_para_remover: list[str],
    log_fn: LogFn,
) -> None:
    """Preenche o(s) slide(s) de Cronograma ou marca o modelo para remocao."""
    id_modelo = modelos.get("MODELO_CRONOGRAMA")
    if id_modelo is None:
        return

    cronograma = _carregar_cronograma(configuracoes, cliente, log_fn)
    if cronograma is None:
        slides_para_remover.append(id_modelo)
        return

    n_lotes = max(1, (len(cronograma.linhas) + 15) // 16)
    ids = [id_modelo]
    for _ in range(n_lotes - 1):
        copia = duplicar_slide(servicos.slides, id_copia, id_modelo)
        base = indice_do_slide(servicos.slides, id_copia, ids[-1])
        mover_slides(servicos.slides, id_copia, [copia], base + 1)
        ids.append(copia)

    sobra = renderizar_cronograma(
        slides=servicos.slides,
        presentation_id=id_copia,
        slide_ids=ids,
        cronograma=cronograma,
    )
    slides_para_remover.extend(sobra)


def _carregar_cronograma(
    configuracoes: Configuracoes,
    cliente: ClienteFila,
    log_fn: LogFn,
):
    """Consulta o ERP e monta o cronograma resumido do projeto."""
    if not configuracoes.oracle_configurado():
        log_fn("Aviso: Oracle nao configurado; Cronograma nao gerado.", "aviso")
        return None
    nr_seq_proj = (cliente.nr_seq_proj or "").strip()
    if not nr_seq_proj:
        log_fn("Aviso: projeto nao selecionado; Cronograma nao gerado.", "aviso")
        return None
    nr_seq_cliente = (cliente.nr_seq_cliente or "").strip() or 0
    try:
        cabecalhos = consultar_cronograma_cabecalho(
            configuracoes, nr_seq_cliente, nr_seq_proj
        )
        cab = escolher_cabecalho_cronograma(cabecalhos)
        if cab is None:
            log_fn("Aviso: sem cronograma EL para o projeto.", "aviso")
            return None
        etapas = consultar_cronograma_etapas(configuracoes, cab.nr_sequencia)
    except Exception as erro:
        log_fn(f"Aviso: falha ao consultar Cronograma no ERP: {erro}", "aviso")
        return None

    cronograma = montar_cronograma_resumido(cabecalhos, etapas)
    if cronograma is None:
        log_fn("Aviso: sem etapas de Cronograma para o projeto.", "aviso")
    else:
        log_fn(
            f"Cronograma: {len(cronograma.linhas)} etapa(s) "
            f"({cronograma.cabecalho.ds_objetivo}).",
            "info",
        )
    return cronograma


def _carregar_grupos_projeto_funcional(
    configuracoes: Configuracoes,
    servicos: ServicosGoogle,
    cliente: ClienteFila,
    log_fn: LogFn,
) -> ProjetoFuncionalAgrupado | None:
    """Le e agrupa itens do Projeto Funcional. Falhas retornam None."""
    codigo_projeto = extrair_codigo_projeto(cliente.cliente_id_completo)
    if not codigo_projeto:
        log_fn(
            f"Aviso: nao identifiquei o codigo do projeto em "
            f"'{cliente.cliente_id_completo}'. Tabelas nao geradas.",
            "aviso",
        )
        return None

    try:
        from status_report.infraestrutura.repositorio_cadastros import (
            PAINEL_PROJETO_FUNCIONAL,
            listar_mapeamentos_painel,
        )

        link = buscar_link_projeto_funcional(configuracoes, codigo_projeto)
        mapeamentos = listar_mapeamentos_painel(
            configuracoes, PAINEL_PROJETO_FUNCIONAL, apenas_ativos=True
        )
        _, itens = ler_itens_projeto_funcional(
            sheets=servicos.sheets,
            drive=servicos.drive,
            spreadsheet_id=extrair_id_planilha(link),
            mapeamentos=mapeamentos or None,
        )
        grupos = agrupar_por_status(itens)
        log_fn(
            f"Projeto {codigo_projeto}: {grupos.total_concluidos} concluidos, "
            f"{grupos.total_em_andamento} em andamento, "
            f"{grupos.total_pendentes} pendentes.",
            "info",
        )
        return grupos
    except ProjetoNaoEncontradoNoCadastro:
        log_fn(
            f"Aviso: projeto {codigo_projeto} nao esta no cadastro de "
            "Projeto Funcional (aba Cadastros). Tabelas nao geradas.",
            "aviso",
        )
        return None
    except Exception as erro:
        log_fn(f"Aviso: falha ao montar tabelas do Projeto Funcional: {erro}", "aviso")
        return None


def _carregar_alvos(
    configuracoes: Configuracoes,
    servicos: ServicosGoogle,
    cliente: ClienteFila,
    log_fn: LogFn,
) -> AlvosSemana | None:
    """Le a aba semanal mais recente da planilha de Alvos."""
    codigo_projeto = extrair_codigo_projeto(cliente.cliente_id_completo)
    if not codigo_projeto:
        log_fn(
            f"Aviso: nao identifiquei o codigo do projeto em "
            f"'{cliente.cliente_id_completo}'. Alvos nao gerados.",
            "aviso",
        )
        return None

    try:
        from status_report.infraestrutura.repositorio_cadastros import (
            PAINEL_ALVOS,
            listar_mapeamentos_painel,
        )

        link = buscar_link_alvos(configuracoes, codigo_projeto)
        mapeamentos = listar_mapeamentos_painel(
            configuracoes, PAINEL_ALVOS, apenas_ativos=True
        )
        alvos = ler_alvos_semana(
            sheets=servicos.sheets,
            drive=servicos.drive,
            spreadsheet_id=extrair_id_planilha_alvos(link),
            mapeamentos=mapeamentos or None,
        )
        log_fn(
            f"Alvos ({alvos.nome_aba}): {alvos.total_itens} item(ns) "
            f"[{alvos.dt_inicio} → {alvos.dt_final}].",
            "info",
        )
        return alvos
    except AlvosNaoEncontradoNoCadastro:
        log_fn(
            f"Aviso: projeto {codigo_projeto} nao esta no cadastro de "
            "Alvos (aba Cadastros). Slide omitido.",
            "aviso",
        )
        return None
    except Exception as erro:
        log_fn(f"Aviso: falha ao montar Alvos: {erro}", "aviso")
        return None


def _carregar_gestao_riscos(
    configuracoes: Configuracoes,
    servicos: ServicosGoogle,
    cliente: ClienteFila,
    log_fn: LogFn,
) -> GestaoRiscos | None:
    """Le a planilha de Gestao de Riscos (aba fixa ou datada futura)."""
    codigo_projeto = extrair_codigo_projeto(cliente.cliente_id_completo)
    if not codigo_projeto:
        log_fn(
            f"Aviso: nao identifiquei o codigo do projeto em "
            f"'{cliente.cliente_id_completo}'. Gestao de Riscos nao gerada.",
            "aviso",
        )
        return None

    try:
        from status_report.infraestrutura.repositorio_cadastros import (
            PAINEL_GESTAO_RISCOS,
            listar_mapeamentos_painel,
        )

        link = buscar_link_gestao_riscos(configuracoes, codigo_projeto)
        mapeamentos = listar_mapeamentos_painel(
            configuracoes, PAINEL_GESTAO_RISCOS, apenas_ativos=True
        )
        dados = ler_gestao_riscos(
            sheets=servicos.sheets,
            drive=servicos.drive,
            spreadsheet_id=extrair_id_planilha_riscos(link),
            mapeamentos=mapeamentos or None,
        )
        log_fn(
            f"Gestão de riscos ({dados.nome_aba}): {dados.total_itens} item(ns).",
            "info",
        )
        return dados
    except GestaoRiscosNaoEncontradaNoCadastro:
        log_fn(
            f"Aviso: projeto {codigo_projeto} nao esta no cadastro de "
            "Gestão de riscos (aba Cadastros). Slide omitido.",
            "aviso",
        )
        return None
    except Exception as erro:
        log_fn(f"Aviso: falha ao montar Gestão de riscos: {erro}", "aviso")
        return None


def _carregar_acoes_semanais(
    configuracoes: Configuracoes,
    servicos: ServicosGoogle,
    cliente: ClienteFila,
    log_fn: LogFn,
) -> AcoesSemanais | None:
    """Le a aba semanal mais recente da planilha de Acoes."""
    codigo_projeto = extrair_codigo_projeto(cliente.cliente_id_completo)
    if not codigo_projeto:
        log_fn(
            f"Aviso: nao identifiquei o codigo do projeto em "
            f"'{cliente.cliente_id_completo}'. Acoes semanais nao geradas.",
            "aviso",
        )
        return None

    try:
        from status_report.infraestrutura.repositorio_cadastros import (
            PAINEL_ACOES_SEMANAIS,
            listar_mapeamentos_painel,
        )

        link = buscar_link_acoes_semanais(configuracoes, codigo_projeto)
        mapeamentos = listar_mapeamentos_painel(
            configuracoes, PAINEL_ACOES_SEMANAIS, apenas_ativos=True
        )
        dados = ler_acoes_semanais(
            sheets=servicos.sheets,
            drive=servicos.drive,
            spreadsheet_id=extrair_id_planilha_acoes(link),
            mapeamentos=mapeamentos or None,
        )
        log_fn(
            f"Ações semanais ({dados.nome_aba}): {dados.total_itens} item(ns).",
            "info",
        )
        return dados
    except AcoesSemanaisNaoEncontradasNoCadastro:
        log_fn(
            f"Aviso: projeto {codigo_projeto} nao esta no cadastro de "
            "Ações semanais (aba Cadastros). Slide omitido.",
            "aviso",
        )
        return None
    except Exception as erro:
        log_fn(f"Aviso: falha ao montar Ações semanais: {erro}", "aviso")
        return None


def _carregar_equipes_papeis(
    configuracoes: Configuracoes,
    servicos: ServicosGoogle,
    cliente: ClienteFila,
    log_fn: LogFn,
) -> EquipesPapeis | None:
    """Le o snapshot da coluna de data mais recente de Equipes e Papeis."""
    codigo_projeto = extrair_codigo_projeto(cliente.cliente_id_completo)
    if not codigo_projeto:
        log_fn(
            f"Aviso: nao identifiquei o codigo do projeto em "
            f"'{cliente.cliente_id_completo}'. Equipes e papeis nao geradas.",
            "aviso",
        )
        return None

    try:
        link = buscar_link_equipes_papeis(configuracoes, codigo_projeto)
        dados = ler_equipes_papeis(
            sheets=servicos.sheets,
            drive=servicos.drive,
            spreadsheet_id=extrair_id_planilha_equipes(link),
        )
        data_txt = (
            dados.data_referencia.strftime("%d/%m/%Y")
            if dados.data_referencia
            else dados.nome_aba
        )
        log_fn(
            f"Equipes e papéis ({data_txt}): {dados.total_itens} item(ns)"
            + (
                f" (exibindo {len(dados.itens)})"
                if dados.total_itens > len(dados.itens)
                else ""
            )
            + ".",
            "info",
        )
        return dados
    except EquipesPapeisNaoEncontradasNoCadastro:
        log_fn(
            f"Aviso: projeto {codigo_projeto} nao esta no cadastro de "
            "Equipes e papéis (aba Cadastros). Slide omitido.",
            "aviso",
        )
        return None
    except Exception as erro:
        log_fn(f"Aviso: falha ao montar Equipes e papéis: {erro}", "aviso")
        return None
