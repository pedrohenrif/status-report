"""Aba Cadastros: fontes de dados por slide (Postgres)."""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from status_report.configuracao import Configuracoes
    from status_report.infraestrutura.repositorio_postgres import Usuario


def construir_aba_cadastros(
    pai: tk.Frame,
    *,
    config: Configuracoes,
    usuario: Usuario,
    log_fn: Callable[[str, str], None],
    after: Callable,
) -> None:
    from status_report import gui as g

    notebook = ttk.Notebook(pai, style="GHR.TNotebook")
    notebook.pack(fill="both", expand=True, padx=4, pady=4)

    aba_pf = tk.Frame(notebook, bg=g.COR_FUNDO)
    notebook.add(aba_pf, text="  Projeto Funcional  ")
    _construir_projeto_funcional(
        aba_pf, config=config, usuario=usuario, log_fn=log_fn, after=after
    )

    aba_pastas = tk.Frame(notebook, bg=g.COR_FUNDO)
    notebook.add(aba_pastas, text="  Pastas dos clientes  ")
    _construir_pastas_cliente(
        aba_pastas, config=config, usuario=usuario, log_fn=log_fn, after=after
    )

    aba_paineis = tk.Frame(notebook, bg=g.COR_FUNDO)
    notebook.add(aba_paineis, text="  Painéis / Colunas  ")
    _construir_mapeamento_paineis(
        aba_paineis, config=config, usuario=usuario, log_fn=log_fn, after=after
    )

    # Placeholders dos proximos slides (padrao a definir com a coordenacao)
    for nome in (
        "Assuntos gerais",
        "Auditoria técnica",
    ):
        frame = tk.Frame(notebook, bg=g.COR_FUNDO)
        notebook.add(frame, text=f"  {nome}  ")
        if nome == "Assuntos gerais":
            _placeholder_assuntos_gerais(frame)
        else:
            _placeholder_slide(frame, nome)

    aba_alvos = tk.Frame(notebook, bg=g.COR_FUNDO)
    notebook.add(aba_alvos, text="  Alvos  ")
    _construir_alvos(
        aba_alvos, config=config, usuario=usuario, log_fn=log_fn, after=after
    )

    aba_riscos = tk.Frame(notebook, bg=g.COR_FUNDO)
    notebook.add(aba_riscos, text="  Gestão de riscos  ")
    _construir_gestao_riscos(
        aba_riscos, config=config, usuario=usuario, log_fn=log_fn, after=after
    )

    aba_acoes = tk.Frame(notebook, bg=g.COR_FUNDO)
    notebook.add(aba_acoes, text="  Ações semanais  ")
    _construir_acoes_semanais(
        aba_acoes, config=config, usuario=usuario, log_fn=log_fn, after=after
    )

    aba_equipes = tk.Frame(notebook, bg=g.COR_FUNDO)
    notebook.add(aba_equipes, text="  Equipes e papéis  ")
    _construir_equipes_papeis(
        aba_equipes, config=config, usuario=usuario, log_fn=log_fn, after=after
    )


def _placeholder_slide(pai: tk.Frame, nome: str) -> None:
    from status_report import gui as g

    card = g.CartaoArredondado(pai, expandir=True, raio=22)
    card.pack(fill="both", expand=True, padx=6, pady=6)
    tk.Label(
        card.inner,
        text=nome,
        bg=g.COR_CARD,
        fg=g.COR_TEXTO,
        font=(g.FONTE, 12, "bold"),
    ).pack(anchor="w")
    tk.Label(
        card.inner,
        text=(
            "Cadastro deste slide ainda não foi liberado.\n"
            "Assim que o padrão for definido com a coordenação, "
            "os campos de link/fonte entram aqui."
        ),
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 9),
        justify="left",
    ).pack(anchor="w", pady=(8, 0))


def _placeholder_assuntos_gerais(pai: tk.Frame) -> None:
    from status_report import gui as g

    card = g.CartaoArredondado(pai, expandir=True, raio=22)
    card.pack(fill="both", expand=True, padx=6, pady=6)
    tk.Label(
        card.inner,
        text="Assuntos gerais",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO,
        font=(g.FONTE, 12, "bold"),
    ).pack(anchor="w")
    tk.Label(
        card.inner,
        text=(
            "Este slide não usa cadastro fixo.\n\n"
            "Na geração do Status Report, marque “Assuntos gerais” nos slides "
            "do cliente e cole o texto no popup que aparece ao clicar em Gerar.\n\n"
            "No template, use {{ASSUNTOS_GERAIS}} no conteúdo e "
            "{{MODELO_ASSUNTOS_GERAIS}} no slide-modelo."
        ),
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 9),
        justify="left",
        wraplength=720,
    ).pack(anchor="w", pady=(8, 0))


def _construir_projeto_funcional(
    pai: tk.Frame,
    *,
    config: Configuracoes,
    usuario: Usuario,
    log_fn: Callable[[str, str], None],
    after: Callable,
) -> None:
    from status_report import gui as g

    card = g.CartaoArredondado(pai, expandir=True, raio=22)
    card.pack(fill="both", expand=True, padx=6, pady=6)
    corpo = card.inner

    tk.Label(
        corpo,
        text="Projeto Funcional — cadastro de links",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO,
        font=(g.FONTE, 12, "bold"),
    ).pack(anchor="w")
    tk.Label(
        corpo,
        text=(
            "Substitui a aba Projetos_Funcionais do Excel/Sheets. "
            "Informe o ID do projeto (com código XXXX-YY) e o link da planilha."
        ),
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 9),
        wraplength=720,
        justify="left",
    ).pack(anchor="w", pady=(2, 10))

    form = tk.Frame(corpo, bg=g.COR_CARD)
    form.pack(fill="x")

    var_id = tk.StringVar()
    var_codigo = tk.StringVar()
    var_link = tk.StringVar()
    var_coord = tk.StringVar(value=usuario.nome_exibicao or usuario.nome_usuario)

    def _lbl(texto: str, col: int) -> None:
        tk.Label(
            form,
            text=texto,
            bg=g.COR_CARD,
            fg=g.COR_TEXTO_SUAVE,
            font=(g.FONTE, 8, "bold"),
        ).grid(row=0, column=col, sticky="w", padx=(0 if col == 0 else 8, 0))

    _lbl("ID DO PROJETO", 0)
    g.CampoArredondado(form, var_id, largura_px=260).grid(
        row=1, column=0, sticky="w", pady=(4, 0)
    )
    _lbl("CÓDIGO (opcional)", 1)
    g.CampoArredondado(form, var_codigo, largura_px=110).grid(
        row=1, column=1, sticky="w", padx=(8, 0), pady=(4, 0)
    )
    _lbl("COORDENADORA", 2)
    g.CampoArredondado(form, var_coord, largura_px=140).grid(
        row=1, column=2, sticky="w", padx=(8, 0), pady=(4, 0)
    )

    tk.Label(
        form,
        text="LINK DA PLANILHA (Sheets ou Drive)",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 8, "bold"),
    ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(10, 0))
    g.CampoArredondado(form, var_link, largura_px=520).grid(
        row=3, column=0, columnspan=3, sticky="w", pady=(4, 0)
    )

    cols = ("id", "codigo", "id_projeto", "coordenadora", "link", "ativo")
    tree = ttk.Treeview(corpo, columns=cols, show="headings", height=11)
    for col, titulo, larg in (
        ("id", "ID", 40),
        ("codigo", "Código", 80),
        ("id_projeto", "ID projeto", 220),
        ("coordenadora", "Coordenadora", 110),
        ("link", "Link", 220),
        ("ativo", "Ativo", 50),
    ):
        tree.heading(col, text=titulo)
        tree.column(col, width=larg, anchor="w")

    def atualizar_lista() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            listar_projetos_funcionais,
        )

        try:
            itens = listar_projetos_funcionais(config)
        except Exception as e:
            log_fn(f"Falha ao listar cadastros PF: {e}", "erro")
            return

        def _ui() -> None:
            for item in tree.get_children():
                tree.delete(item)
            for c in itens:
                tree.insert(
                    "",
                    "end",
                    iid=str(c.id),
                    values=(
                        c.id,
                        c.codigo_projeto,
                        c.id_projeto[:80],
                        c.coordenadora,
                        c.link_planilha[:80],
                        "sim" if c.ativo else "não",
                    ),
                )

        after(0, _ui)

    def salvar() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            upsert_projeto_funcional,
        )
        from status_report.infraestrutura.repositorio_postgres import registrar_log

        def _job() -> None:
            try:
                novo = upsert_projeto_funcional(
                    config,
                    codigo_projeto=var_codigo.get(),
                    id_projeto=var_id.get(),
                    link_planilha=var_link.get(),
                    coordenadora=var_coord.get(),
                    atualizado_por=usuario.nome_usuario,
                )
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao="cadastro_pf_salvar",
                    detalhe=novo.codigo_projeto,
                    usuario_id=usuario.id,
                )
                log_fn(f"Projeto Funcional {novo.codigo_projeto} salvo.", "ok")
                after(
                    0,
                    lambda: (
                        var_id.set(""),
                        var_codigo.set(""),
                        var_link.set(""),
                        atualizar_lista(),
                    ),
                )
            except Exception as e:
                log_fn(f"Não foi possível salvar: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    def carregar_selecionado(_evento=None) -> None:
        sel = tree.selection()
        if not sel:
            return
        vals = tree.item(sel[0], "values")
        var_codigo.set(str(vals[1]))
        var_id.set(str(vals[2]))
        var_coord.set(str(vals[3]))
        # link pode estar truncado na lista — recarrega completo
        from status_report.infraestrutura.repositorio_cadastros import (
            listar_projetos_funcionais,
        )

        def _job() -> None:
            try:
                for c in listar_projetos_funcionais(config):
                    if str(c.id) == str(vals[0]):
                        link, idp, cod, coord = (
                            c.link_planilha,
                            c.id_projeto,
                            c.codigo_projeto,
                            c.coordenadora,
                        )
                        after(
                            0,
                            lambda: (
                                var_link.set(link),
                                var_id.set(idp),
                                var_codigo.set(cod),
                                var_coord.set(coord),
                            ),
                        )
                        return
            except Exception as e:
                log_fn(f"Falha ao carregar item: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    def alternar_ativo() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            definir_ativo_projeto_funcional,
        )
        from status_report.infraestrutura.repositorio_postgres import registrar_log

        sel = tree.selection()
        if not sel:
            log_fn("Selecione um cadastro na lista.", "aviso")
            return
        uid = int(sel[0])
        vals = tree.item(sel[0], "values")
        ativo_atual = str(vals[5]).lower() in {"sim", "true", "1"}
        novo = not ativo_atual

        def _job() -> None:
            try:
                definir_ativo_projeto_funcional(config, uid, novo)
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao="cadastro_pf_ativar" if novo else "cadastro_pf_desativar",
                    detalhe=str(vals[1]),
                    usuario_id=usuario.id,
                )
                log_fn(
                    f"Cadastro {vals[1]} {'ativado' if novo else 'desativado'}.",
                    "ok",
                )
                after(0, atualizar_lista)
            except Exception as e:
                log_fn(f"Falha ao atualizar: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    acoes = tk.Frame(form, bg=g.COR_CARD)
    acoes.grid(row=3, column=3, sticky="w", padx=(12, 0), pady=(4, 0))
    g.BotaoArredondado(
        acoes,
        "Salvar",
        salvar,
        cor=g.COR_SUCESSO,
        cor_hover=g.COR_SUCESSO_HOVER,
        cor_fundo=g.COR_CARD,
        pad_x=16,
        pad_y=8,
        tamanho=10,
    ).pack(side="left")
    g.BotaoArredondado(
        acoes,
        "Ativar / Desativar",
        alternar_ativo,
        cor=g.COR_PRIMARIA,
        cor_hover=g.COR_PRIMARIA_HOVER,
        cor_fundo=g.COR_CARD,
        pad_x=12,
        pad_y=8,
        tamanho=10,
    ).pack(side="left", padx=(8, 0))

    moldura = tk.Frame(corpo, bg=g.COR_CARD)
    moldura.pack(fill="both", expand=True, pady=(14, 0))
    scroll = tk.Scrollbar(moldura, command=tree.yview, width=12)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    tree.bind("<<TreeviewSelect>>", carregar_selecionado)

    threading.Thread(target=atualizar_lista, daemon=True).start()


def _construir_pastas_cliente(
    pai: tk.Frame,
    *,
    config: Configuracoes,
    usuario: Usuario,
    log_fn: Callable[[str, str], None],
    after: Callable,
) -> None:
    from status_report import gui as g

    card = g.CartaoArredondado(pai, expandir=True, raio=22)
    card.pack(fill="both", expand=True, padx=6, pady=6)
    corpo = card.inner

    email = (config.usuario_delegado or "").strip() or "o e-mail Google delegado"

    tk.Label(
        corpo,
        text="Pastas dos clientes — destino do Status Report",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO,
        font=(g.FONTE, 12, "bold"),
    ).pack(anchor="w")
    tk.Label(
        corpo,
        text=(
            "Cole o link da pasta Drive do cliente. Na geração, o arquivo vai para:\n"
            "Pasta do cliente / AAAA-MM / AAAA-MM-DD - NomeCliente\n"
            f"Também continua o backup na pasta GHR. Compartilhe a pasta com {email} (Editor)."
        ),
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 9),
        wraplength=740,
        justify="left",
    ).pack(anchor="w", pady=(2, 10))

    form = tk.Frame(corpo, bg=g.COR_CARD)
    form.pack(fill="x")

    var_codigo = tk.StringVar()
    var_nome = tk.StringVar()
    var_link = tk.StringVar()
    var_coord = tk.StringVar(value=usuario.nome_exibicao or usuario.nome_usuario)

    def _lbl(texto: str, col: int) -> None:
        tk.Label(
            form,
            text=texto,
            bg=g.COR_CARD,
            fg=g.COR_TEXTO_SUAVE,
            font=(g.FONTE, 8, "bold"),
        ).grid(row=0, column=col, sticky="w", padx=(0 if col == 0 else 8, 0))

    _lbl("CÓDIGO CLIENTE", 0)
    g.CampoArredondado(form, var_codigo, largura_px=120).grid(
        row=1, column=0, sticky="w", pady=(4, 0)
    )
    _lbl("NOME DO CLIENTE", 1)
    g.CampoArredondado(form, var_nome, largura_px=220).grid(
        row=1, column=1, sticky="w", padx=(8, 0), pady=(4, 0)
    )
    _lbl("COORDENADORA", 2)
    g.CampoArredondado(form, var_coord, largura_px=140).grid(
        row=1, column=2, sticky="w", padx=(8, 0), pady=(4, 0)
    )

    tk.Label(
        form,
        text="LINK DA PASTA NO DRIVE",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 8, "bold"),
    ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(10, 0))
    g.CampoArredondado(form, var_link, largura_px=520).grid(
        row=3, column=0, columnspan=3, sticky="w", pady=(4, 0)
    )

    cols = ("id", "codigo", "nome", "coordenadora", "link", "ativo")
    tree = ttk.Treeview(corpo, columns=cols, show="headings", height=11)
    for col, titulo, larg in (
        ("id", "ID", 40),
        ("codigo", "Código", 80),
        ("nome", "Cliente", 180),
        ("coordenadora", "Coordenadora", 110),
        ("link", "Pasta", 260),
        ("ativo", "Ativo", 50),
    ):
        tree.heading(col, text=titulo)
        tree.column(col, width=larg, anchor="w")

    def atualizar_lista() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            listar_pastas_cliente,
        )

        try:
            itens = listar_pastas_cliente(config)
        except Exception as e:
            log_fn(f"Falha ao listar pastas: {e}", "erro")
            return

        def _ui() -> None:
            for item in tree.get_children():
                tree.delete(item)
            for c in itens:
                tree.insert(
                    "",
                    "end",
                    iid=str(c.id),
                    values=(
                        c.id,
                        c.codigo_cliente,
                        c.nome_cliente,
                        c.coordenadora,
                        c.link_pasta[:90],
                        "sim" if c.ativo else "não",
                    ),
                )

        after(0, _ui)

    def salvar() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            upsert_pasta_cliente,
        )
        from status_report.infraestrutura.repositorio_postgres import registrar_log

        def _job() -> None:
            try:
                novo = upsert_pasta_cliente(
                    config,
                    codigo_cliente=var_codigo.get(),
                    nome_cliente=var_nome.get(),
                    link_pasta=var_link.get(),
                    coordenadora=var_coord.get(),
                    atualizado_por=usuario.nome_usuario,
                )
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao="cadastro_pasta_salvar",
                    detalhe=f"{novo.codigo_cliente or '-'} {novo.nome_cliente}",
                    usuario_id=usuario.id,
                )
                log_fn(f"Pasta do cliente '{novo.nome_cliente}' salva.", "ok")
                after(
                    0,
                    lambda: (
                        var_codigo.set(""),
                        var_nome.set(""),
                        var_link.set(""),
                        atualizar_lista(),
                    ),
                )
            except Exception as e:
                log_fn(f"Não foi possível salvar a pasta: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    def carregar_selecionado(_evento=None) -> None:
        sel = tree.selection()
        if not sel:
            return
        vals = tree.item(sel[0], "values")
        from status_report.infraestrutura.repositorio_cadastros import (
            listar_pastas_cliente,
        )

        def _job() -> None:
            try:
                for c in listar_pastas_cliente(config):
                    if str(c.id) == str(vals[0]):
                        codigo, nome, link, coord = (
                            c.codigo_cliente,
                            c.nome_cliente,
                            c.link_pasta,
                            c.coordenadora,
                        )
                        after(
                            0,
                            lambda: (
                                var_codigo.set(codigo),
                                var_nome.set(nome),
                                var_link.set(link),
                                var_coord.set(coord),
                            ),
                        )
                        return
            except Exception as e:
                log_fn(f"Falha ao carregar pasta: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    def alternar_ativo() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            definir_ativo_pasta_cliente,
        )
        from status_report.infraestrutura.repositorio_postgres import registrar_log

        sel = tree.selection()
        if not sel:
            log_fn("Selecione uma pasta na lista.", "aviso")
            return
        uid = int(sel[0])
        vals = tree.item(sel[0], "values")
        ativo_atual = str(vals[5]).lower() in {"sim", "true", "1"}
        novo = not ativo_atual

        def _job() -> None:
            try:
                definir_ativo_pasta_cliente(config, uid, novo)
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao="cadastro_pasta_ativar" if novo else "cadastro_pasta_desativar",
                    detalhe=str(vals[2]),
                    usuario_id=usuario.id,
                )
                log_fn(
                    f"Pasta '{vals[2]}' {'ativada' if novo else 'desativada'}.",
                    "ok",
                )
                after(0, atualizar_lista)
            except Exception as e:
                log_fn(f"Falha ao atualizar pasta: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    acoes = tk.Frame(form, bg=g.COR_CARD)
    acoes.grid(row=3, column=3, sticky="w", padx=(12, 0), pady=(4, 0))
    g.BotaoArredondado(
        acoes,
        "Salvar",
        salvar,
        cor=g.COR_SUCESSO,
        cor_hover=g.COR_SUCESSO_HOVER,
        cor_fundo=g.COR_CARD,
        pad_x=16,
        pad_y=8,
        tamanho=10,
        raio=16,
    ).pack(side="left")
    g.BotaoArredondado(
        acoes,
        "Ativar / Desativar",
        alternar_ativo,
        cor=g.COR_PRIMARIA,
        cor_hover=g.COR_PRIMARIA_HOVER,
        cor_fundo=g.COR_CARD,
        pad_x=12,
        pad_y=8,
        tamanho=10,
        raio=16,
    ).pack(side="left", padx=(8, 0))

    moldura = tk.Frame(corpo, bg=g.COR_CARD)
    moldura.pack(fill="both", expand=True, pady=(14, 0))
    scroll = tk.Scrollbar(moldura, command=tree.yview, width=12)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    tree.bind("<<TreeviewSelect>>", carregar_selecionado)

    threading.Thread(target=atualizar_lista, daemon=True).start()


def _construir_mapeamento_paineis(
    pai: tk.Frame,
    *,
    config: Configuracoes,
    usuario: Usuario,
    log_fn: Callable[[str, str], None],
    after: Callable,
) -> None:
    from status_report import gui as g
    from status_report.infraestrutura.repositorio_cadastros import (
        PAINEIS_DISPONIVEIS,
        PAINEL_PROJETO_FUNCIONAL,
    )

    card = g.CartaoArredondado(pai, expandir=True, raio=22)
    card.pack(fill="both", expand=True, padx=6, pady=6)
    corpo = card.inner

    tk.Label(
        corpo,
        text="Controle dos painéis — mapeamento de colunas",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO,
        font=(g.FONTE, 12, "bold"),
    ).pack(anchor="w")
    tk.Label(
        corpo,
        text=(
            "Se o Excel/Sheets mudar o nome das colunas, ajuste aqui os cabeçalhos "
            "(separados por |). Desmarque “Extrair” para ignorar a coluna. "
            "Exemplos da coordenação podem ser cadastrados assim que chegarem."
        ),
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 9),
        wraplength=740,
        justify="left",
    ).pack(anchor="w", pady=(2, 10))

    topo = tk.Frame(corpo, bg=g.COR_CARD)
    topo.pack(fill="x")
    tk.Label(
        topo, text="PAINEL", bg=g.COR_CARD, fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 8, "bold"),
    ).pack(side="left")
    rotulos = {codigo: nome for codigo, nome in PAINEIS_DISPONIVEIS}
    var_painel = tk.StringVar(
        value=rotulos.get(PAINEL_PROJETO_FUNCIONAL, "Projeto Funcional")
    )
    combo_painel = ttk.Combobox(
        topo,
        values=list(rotulos.values()),
        textvariable=var_painel,
        state="readonly",
        width=28,
        font=(g.FONTE, 9),
        style="GHR.TCombobox",
    )
    combo_painel.pack(side="left", padx=(8, 0))

    form = tk.Frame(corpo, bg=g.COR_CARD)
    form.pack(fill="x", pady=(12, 0))

    var_campo = tk.StringVar()
    var_rotulo = tk.StringVar()
    var_cabecalhos = tk.StringVar()
    var_ordem = tk.StringVar(value="90")
    var_extrair = tk.BooleanVar(value=True)

    def _lbl(texto: str, col: int, row: int = 0) -> None:
        tk.Label(
            form, text=texto, bg=g.COR_CARD, fg=g.COR_TEXTO_SUAVE,
            font=(g.FONTE, 8, "bold"),
        ).grid(row=row, column=col, sticky="w", padx=(0 if col == 0 else 8, 0))

    _lbl("CAMPO INTERNO", 0)
    g.CampoArredondado(form, var_campo, largura_px=140).grid(
        row=1, column=0, sticky="w", pady=(4, 0)
    )
    _lbl("RÓTULO", 1)
    g.CampoArredondado(form, var_rotulo, largura_px=160).grid(
        row=1, column=1, sticky="w", padx=(8, 0), pady=(4, 0)
    )
    _lbl("ORDEM", 2)
    g.CampoArredondado(form, var_ordem, largura_px=70).grid(
        row=1, column=2, sticky="w", padx=(8, 0), pady=(4, 0)
    )
    tk.Checkbutton(
        form,
        text="Extrair",
        variable=var_extrair,
        bg=g.COR_CARD,
        fg=g.COR_TEXTO,
        activebackground=g.COR_CARD,
        selectcolor=g.COR_CAMPO,
        font=(g.FONTE, 9),
    ).grid(row=1, column=3, sticky="w", padx=(12, 0), pady=(4, 0))

    _lbl("CABEÇALHOS NO EXCEL (ex.: descricao|descrição item)", 0, 2)
    g.CampoArredondado(form, var_cabecalhos, largura_px=520).grid(
        row=3, column=0, columnspan=3, sticky="w", pady=(4, 0)
    )

    cols = ("id", "campo", "rotulo", "cabecalhos", "extrair", "ordem", "ativo")
    tree = ttk.Treeview(corpo, columns=cols, show="headings", height=10)
    for col, titulo, larg in (
        ("id", "ID", 40),
        ("campo", "Campo", 110),
        ("rotulo", "Rótulo", 130),
        ("cabecalhos", "Cabeçalhos", 240),
        ("extrair", "Extrair", 60),
        ("ordem", "Ordem", 50),
        ("ativo", "Ativo", 50),
    ):
        tree.heading(col, text=titulo)
        tree.column(col, width=larg, anchor="w")

    def _codigo_painel() -> str:
        nome = var_painel.get()
        for codigo, rotulo in PAINEIS_DISPONIVEIS:
            if rotulo == nome:
                return codigo
        return PAINEL_PROJETO_FUNCIONAL

    def atualizar_lista() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            listar_mapeamentos_painel,
        )

        painel = _codigo_painel()
        try:
            itens = listar_mapeamentos_painel(config, painel)
        except Exception as e:
            log_fn(f"Falha ao listar mapeamento: {e}", "erro")
            return

        def _ui() -> None:
            for item in tree.get_children():
                tree.delete(item)
            for m in itens:
                tree.insert(
                    "",
                    "end",
                    iid=str(m.id),
                    values=(
                        m.id,
                        m.campo_interno,
                        m.rotulo,
                        m.cabecalhos,
                        "sim" if m.extrair else "não",
                        m.ordem,
                        "sim" if m.ativo else "não",
                    ),
                )

        after(0, _ui)

    def salvar() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            upsert_mapeamento_painel,
        )
        from status_report.infraestrutura.repositorio_postgres import registrar_log

        try:
            ordem = int((var_ordem.get() or "0").strip())
        except ValueError:
            log_fn("Ordem precisa ser um número.", "aviso")
            return

        def _job() -> None:
            try:
                novo = upsert_mapeamento_painel(
                    config,
                    painel=_codigo_painel(),
                    campo_interno=var_campo.get(),
                    rotulo=var_rotulo.get(),
                    cabecalhos=var_cabecalhos.get(),
                    extrair=bool(var_extrair.get()),
                    ordem=ordem,
                    atualizado_por=usuario.nome_usuario,
                )
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao="cadastro_mapeamento_salvar",
                    detalhe=f"{novo.painel}.{novo.campo_interno}",
                    usuario_id=usuario.id,
                )
                log_fn(f"Mapeamento '{novo.campo_interno}' salvo.", "ok")
                after(0, atualizar_lista)
            except Exception as e:
                log_fn(f"Não foi possível salvar o mapeamento: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    def carregar_selecionado(_evento=None) -> None:
        sel = tree.selection()
        if not sel:
            return
        vals = tree.item(sel[0], "values")
        var_campo.set(str(vals[1]))
        var_rotulo.set(str(vals[2]))
        var_cabecalhos.set(str(vals[3]))
        var_extrair.set(str(vals[4]).lower() in {"sim", "true", "1"})
        var_ordem.set(str(vals[5]))

    def alternar_extrair() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            definir_extrair_mapeamento,
        )

        sel = tree.selection()
        if not sel:
            log_fn("Selecione uma coluna na lista.", "aviso")
            return
        vals = tree.item(sel[0], "values")
        atual = str(vals[4]).lower() in {"sim", "true", "1"}

        def _job() -> None:
            try:
                definir_extrair_mapeamento(config, int(sel[0]), not atual)
                log_fn(
                    f"Coluna '{vals[1]}' agora "
                    f"{'extrai' if not atual else 'não extrai'}.",
                    "ok",
                )
                after(0, atualizar_lista)
            except Exception as e:
                log_fn(f"Falha ao atualizar: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    acoes = tk.Frame(form, bg=g.COR_CARD)
    acoes.grid(row=3, column=3, sticky="w", padx=(12, 0), pady=(4, 0))
    g.BotaoArredondado(
        acoes, "Salvar", salvar,
        cor=g.COR_SUCESSO, cor_hover=g.COR_SUCESSO_HOVER,
        cor_fundo=g.COR_CARD, pad_x=16, pad_y=8, tamanho=10, raio=16,
    ).pack(side="left")
    g.BotaoArredondado(
        acoes, "Extrair sim/não", alternar_extrair,
        cor=g.COR_PRIMARIA, cor_hover=g.COR_PRIMARIA_HOVER,
        cor_fundo=g.COR_CARD, pad_x=12, pad_y=8, tamanho=10, raio=16,
    ).pack(side="left", padx=(8, 0))

    moldura = tk.Frame(corpo, bg=g.COR_CARD)
    moldura.pack(fill="both", expand=True, pady=(14, 0))
    scroll = tk.Scrollbar(moldura, command=tree.yview, width=12)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    tree.bind("<<TreeviewSelect>>", carregar_selecionado)
    combo_painel.bind("<<ComboboxSelected>>", lambda _e: atualizar_lista())

    threading.Thread(target=atualizar_lista, daemon=True).start()


def _construir_alvos(
    pai: tk.Frame,
    *,
    config: Configuracoes,
    usuario: Usuario,
    log_fn: Callable[[str, str], None],
    after: Callable,
) -> None:
    from status_report import gui as g

    card = g.CartaoArredondado(pai, expandir=True, raio=22)
    card.pack(fill="both", expand=True, padx=6, pady=6)
    corpo = card.inner

    tk.Label(
        corpo,
        text="Alvos — cadastro de planilhas",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO,
        font=(g.FONTE, 12, "bold"),
    ).pack(anchor="w")
    tk.Label(
        corpo,
        text=(
            "Cole o link do Excel/Sheets de Alvos do projeto. "
            "Na geração, o app abre a aba semanal mais recente "
            "(DDMMYYYY / DD-MM-YYYY / DD/MM/YYYY) e monta a tabela "
            "Origem | Dono | Descrição/Ação | Desfecho. "
            "Copel (0020-26) já vem cadastrada como exemplo."
        ),
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 9),
        wraplength=740,
        justify="left",
    ).pack(anchor="w", pady=(2, 10))

    form = tk.Frame(corpo, bg=g.COR_CARD)
    form.pack(fill="x")

    var_id = tk.StringVar()
    var_codigo = tk.StringVar()
    var_link = tk.StringVar()
    var_coord = tk.StringVar(value=usuario.nome_exibicao or usuario.nome_usuario)

    def _lbl(texto: str, col: int) -> None:
        tk.Label(
            form,
            text=texto,
            bg=g.COR_CARD,
            fg=g.COR_TEXTO_SUAVE,
            font=(g.FONTE, 8, "bold"),
        ).grid(row=0, column=col, sticky="w", padx=(0 if col == 0 else 8, 0))

    _lbl("ID DO PROJETO", 0)
    g.CampoArredondado(form, var_id, largura_px=260).grid(
        row=1, column=0, sticky="w", pady=(4, 0)
    )
    _lbl("CÓDIGO (opcional)", 1)
    g.CampoArredondado(form, var_codigo, largura_px=110).grid(
        row=1, column=1, sticky="w", padx=(8, 0), pady=(4, 0)
    )
    _lbl("COORDENADORA", 2)
    g.CampoArredondado(form, var_coord, largura_px=140).grid(
        row=1, column=2, sticky="w", padx=(8, 0), pady=(4, 0)
    )

    tk.Label(
        form,
        text="LINK DA PLANILHA DE ALVOS",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 8, "bold"),
    ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(10, 0))
    g.CampoArredondado(form, var_link, largura_px=520).grid(
        row=3, column=0, columnspan=3, sticky="w", pady=(4, 0)
    )

    cols = ("id", "codigo", "id_projeto", "coordenadora", "link", "ativo")
    tree = ttk.Treeview(corpo, columns=cols, show="headings", height=11)
    for col, titulo, larg in (
        ("id", "ID", 40),
        ("codigo", "Código", 80),
        ("id_projeto", "ID projeto", 220),
        ("coordenadora", "Coordenadora", 110),
        ("link", "Link", 220),
        ("ativo", "Ativo", 50),
    ):
        tree.heading(col, text=titulo)
        tree.column(col, width=larg, anchor="w")

    def atualizar_lista() -> None:
        from status_report.infraestrutura.repositorio_cadastros import listar_alvos

        try:
            itens = listar_alvos(config)
        except Exception as e:
            log_fn(f"Falha ao listar Alvos: {e}", "erro")
            return

        def _ui() -> None:
            for item in tree.get_children():
                tree.delete(item)
            for c in itens:
                tree.insert(
                    "",
                    "end",
                    iid=str(c.id),
                    values=(
                        c.id,
                        c.codigo_projeto,
                        c.id_projeto[:80],
                        c.coordenadora,
                        c.link_planilha[:80],
                        "sim" if c.ativo else "não",
                    ),
                )

        after(0, _ui)

    def salvar() -> None:
        from status_report.infraestrutura.repositorio_cadastros import upsert_alvos
        from status_report.infraestrutura.repositorio_postgres import registrar_log

        def _job() -> None:
            try:
                novo = upsert_alvos(
                    config,
                    codigo_projeto=var_codigo.get(),
                    id_projeto=var_id.get(),
                    link_planilha=var_link.get(),
                    coordenadora=var_coord.get(),
                    atualizado_por=usuario.nome_usuario,
                )
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao="cadastro_alvos_salvar",
                    detalhe=novo.codigo_projeto,
                    usuario_id=usuario.id,
                )
                log_fn(f"Alvos {novo.codigo_projeto} salvo.", "ok")
                after(
                    0,
                    lambda: (
                        var_id.set(""),
                        var_codigo.set(""),
                        var_link.set(""),
                        atualizar_lista(),
                    ),
                )
            except Exception as e:
                log_fn(f"Não foi possível salvar Alvos: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    def carregar_selecionado(_evento=None) -> None:
        sel = tree.selection()
        if not sel:
            return
        vals = tree.item(sel[0], "values")
        from status_report.infraestrutura.repositorio_cadastros import listar_alvos

        def _job() -> None:
            try:
                for c in listar_alvos(config):
                    if str(c.id) == str(vals[0]):
                        link, idp, cod, coord = (
                            c.link_planilha,
                            c.id_projeto,
                            c.codigo_projeto,
                            c.coordenadora,
                        )
                        after(
                            0,
                            lambda: (
                                var_link.set(link),
                                var_id.set(idp),
                                var_codigo.set(cod),
                                var_coord.set(coord),
                            ),
                        )
                        return
            except Exception as e:
                log_fn(f"Falha ao carregar Alvos: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    def alternar_ativo() -> None:
        from status_report.infraestrutura.repositorio_cadastros import definir_ativo_alvos
        from status_report.infraestrutura.repositorio_postgres import registrar_log

        sel = tree.selection()
        if not sel:
            log_fn("Selecione um cadastro na lista.", "aviso")
            return
        uid = int(sel[0])
        vals = tree.item(sel[0], "values")
        ativo_atual = str(vals[5]).lower() in {"sim", "true", "1"}
        novo = not ativo_atual

        def _job() -> None:
            try:
                definir_ativo_alvos(config, uid, novo)
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao="cadastro_alvos_ativar" if novo else "cadastro_alvos_desativar",
                    detalhe=str(vals[1]),
                    usuario_id=usuario.id,
                )
                log_fn(
                    f"Alvos '{vals[1]}' {'ativado' if novo else 'desativado'}.",
                    "ok",
                )
                after(0, atualizar_lista)
            except Exception as e:
                log_fn(f"Falha ao atualizar Alvos: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    acoes = tk.Frame(form, bg=g.COR_CARD)
    acoes.grid(row=3, column=3, sticky="w", padx=(12, 0), pady=(4, 0))
    g.BotaoArredondado(
        acoes, "Salvar", salvar,
        cor=g.COR_SUCESSO, cor_hover=g.COR_SUCESSO_HOVER,
        cor_fundo=g.COR_CARD, pad_x=16, pad_y=8, tamanho=10, raio=16,
    ).pack(side="left")
    g.BotaoArredondado(
        acoes, "Ativar / Desativar", alternar_ativo,
        cor=g.COR_PRIMARIA, cor_hover=g.COR_PRIMARIA_HOVER,
        cor_fundo=g.COR_CARD, pad_x=12, pad_y=8, tamanho=10, raio=16,
    ).pack(side="left", padx=(8, 0))

    moldura = tk.Frame(corpo, bg=g.COR_CARD)
    moldura.pack(fill="both", expand=True, pady=(14, 0))
    scroll = tk.Scrollbar(moldura, command=tree.yview, width=12)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    tree.bind("<<TreeviewSelect>>", carregar_selecionado)

    threading.Thread(target=atualizar_lista, daemon=True).start()


def _construir_gestao_riscos(
    pai: tk.Frame,
    *,
    config: Configuracoes,
    usuario: Usuario,
    log_fn: Callable[[str, str], None],
    after: Callable,
) -> None:
    from status_report import gui as g

    card = g.CartaoArredondado(pai, expandir=True, raio=22)
    card.pack(fill="both", expand=True, padx=6, pady=6)
    corpo = card.inner

    tk.Label(
        corpo,
        text="Gestão de riscos — cadastro de planilhas",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO,
        font=(g.FONTE, 12, "bold"),
    ).pack(anchor="w")
    tk.Label(
        corpo,
        text=(
            "Cole o link do Excel/Sheets de Gestão de Riscos. "
            "Hoje o app lê a aba “Gestão de Riscos”. "
            "Se no futuro aparecerem abas por data, ele passa a usar a mais recente. "
            "Copel (0020-26) já vem cadastrada como exemplo."
        ),
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 9),
        wraplength=740,
        justify="left",
    ).pack(anchor="w", pady=(2, 10))

    form = tk.Frame(corpo, bg=g.COR_CARD)
    form.pack(fill="x")

    var_id = tk.StringVar()
    var_codigo = tk.StringVar()
    var_link = tk.StringVar()
    var_coord = tk.StringVar(value=usuario.nome_exibicao or usuario.nome_usuario)

    def _lbl(texto: str, col: int) -> None:
        tk.Label(
            form,
            text=texto,
            bg=g.COR_CARD,
            fg=g.COR_TEXTO_SUAVE,
            font=(g.FONTE, 8, "bold"),
        ).grid(row=0, column=col, sticky="w", padx=(0 if col == 0 else 8, 0))

    _lbl("ID DO PROJETO", 0)
    g.CampoArredondado(form, var_id, largura_px=260).grid(
        row=1, column=0, sticky="w", pady=(4, 0)
    )
    _lbl("CÓDIGO (opcional)", 1)
    g.CampoArredondado(form, var_codigo, largura_px=110).grid(
        row=1, column=1, sticky="w", padx=(8, 0), pady=(4, 0)
    )
    _lbl("COORDENADORA", 2)
    g.CampoArredondado(form, var_coord, largura_px=140).grid(
        row=1, column=2, sticky="w", padx=(8, 0), pady=(4, 0)
    )

    tk.Label(
        form,
        text="LINK DA PLANILHA DE GESTÃO DE RISCOS",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 8, "bold"),
    ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(10, 0))
    g.CampoArredondado(form, var_link, largura_px=520).grid(
        row=3, column=0, columnspan=3, sticky="w", pady=(4, 0)
    )

    cols = ("id", "codigo", "id_projeto", "coordenadora", "link", "ativo")
    tree = ttk.Treeview(corpo, columns=cols, show="headings", height=11)
    for col, titulo, larg in (
        ("id", "ID", 40),
        ("codigo", "Código", 80),
        ("id_projeto", "ID projeto", 220),
        ("coordenadora", "Coordenadora", 110),
        ("link", "Link", 220),
        ("ativo", "Ativo", 50),
    ):
        tree.heading(col, text=titulo)
        tree.column(col, width=larg, anchor="w")

    def atualizar_lista() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            listar_gestao_riscos,
        )

        try:
            itens = listar_gestao_riscos(config)
        except Exception as e:
            log_fn(f"Falha ao listar Gestão de riscos: {e}", "erro")
            return

        def _ui() -> None:
            for item in tree.get_children():
                tree.delete(item)
            for c in itens:
                tree.insert(
                    "",
                    "end",
                    iid=str(c.id),
                    values=(
                        c.id,
                        c.codigo_projeto,
                        c.id_projeto[:80],
                        c.coordenadora,
                        c.link_planilha[:80],
                        "sim" if c.ativo else "não",
                    ),
                )

        after(0, _ui)

    def salvar() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            upsert_gestao_riscos,
        )
        from status_report.infraestrutura.repositorio_postgres import registrar_log

        def _job() -> None:
            try:
                novo = upsert_gestao_riscos(
                    config,
                    codigo_projeto=var_codigo.get(),
                    id_projeto=var_id.get(),
                    link_planilha=var_link.get(),
                    coordenadora=var_coord.get(),
                    atualizado_por=usuario.nome_usuario,
                )
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao="cadastro_riscos_salvar",
                    detalhe=novo.codigo_projeto,
                    usuario_id=usuario.id,
                )
                log_fn(f"Gestão de riscos {novo.codigo_projeto} salva.", "ok")
                after(
                    0,
                    lambda: (
                        var_id.set(""),
                        var_codigo.set(""),
                        var_link.set(""),
                        atualizar_lista(),
                    ),
                )
            except Exception as e:
                log_fn(f"Não foi possível salvar Gestão de riscos: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    def carregar_selecionado(_evento=None) -> None:
        sel = tree.selection()
        if not sel:
            return
        vals = tree.item(sel[0], "values")
        from status_report.infraestrutura.repositorio_cadastros import (
            listar_gestao_riscos,
        )

        def _job() -> None:
            try:
                for c in listar_gestao_riscos(config):
                    if str(c.id) == str(vals[0]):
                        link, idp, cod, coord = (
                            c.link_planilha,
                            c.id_projeto,
                            c.codigo_projeto,
                            c.coordenadora,
                        )
                        after(
                            0,
                            lambda: (
                                var_link.set(link),
                                var_id.set(idp),
                                var_codigo.set(cod),
                                var_coord.set(coord),
                            ),
                        )
                        return
            except Exception as e:
                log_fn(f"Falha ao carregar Gestão de riscos: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    def alternar_ativo() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            definir_ativo_gestao_riscos,
        )
        from status_report.infraestrutura.repositorio_postgres import registrar_log

        sel = tree.selection()
        if not sel:
            log_fn("Selecione um cadastro na lista.", "aviso")
            return
        uid = int(sel[0])
        vals = tree.item(sel[0], "values")
        ativo_atual = str(vals[5]).lower() in {"sim", "true", "1"}
        novo = not ativo_atual

        def _job() -> None:
            try:
                definir_ativo_gestao_riscos(config, uid, novo)
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao=(
                        "cadastro_riscos_ativar"
                        if novo
                        else "cadastro_riscos_desativar"
                    ),
                    detalhe=str(vals[1]),
                    usuario_id=usuario.id,
                )
                log_fn(
                    f"Gestão de riscos '{vals[1]}' "
                    f"{'ativada' if novo else 'desativada'}.",
                    "ok",
                )
                after(0, atualizar_lista)
            except Exception as e:
                log_fn(f"Falha ao atualizar Gestão de riscos: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    acoes = tk.Frame(form, bg=g.COR_CARD)
    acoes.grid(row=3, column=3, sticky="w", padx=(12, 0), pady=(4, 0))
    g.BotaoArredondado(
        acoes, "Salvar", salvar,
        cor=g.COR_SUCESSO, cor_hover=g.COR_SUCESSO_HOVER,
        cor_fundo=g.COR_CARD, pad_x=16, pad_y=8, tamanho=10, raio=16,
    ).pack(side="left")
    g.BotaoArredondado(
        acoes, "Ativar / Desativar", alternar_ativo,
        cor=g.COR_PRIMARIA, cor_hover=g.COR_PRIMARIA_HOVER,
        cor_fundo=g.COR_CARD, pad_x=12, pad_y=8, tamanho=10, raio=16,
    ).pack(side="left", padx=(8, 0))

    moldura = tk.Frame(corpo, bg=g.COR_CARD)
    moldura.pack(fill="both", expand=True, pady=(14, 0))
    scroll = tk.Scrollbar(moldura, command=tree.yview, width=12)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    tree.bind("<<TreeviewSelect>>", carregar_selecionado)

    threading.Thread(target=atualizar_lista, daemon=True).start()


def _construir_acoes_semanais(
    pai: tk.Frame,
    *,
    config: Configuracoes,
    usuario: Usuario,
    log_fn: Callable[[str, str], None],
    after: Callable,
) -> None:
    from status_report import gui as g

    card = g.CartaoArredondado(pai, expandir=True, raio=22)
    card.pack(fill="both", expand=True, padx=6, pady=6)
    corpo = card.inner

    tk.Label(
        corpo,
        text="Ações semanais — cadastro de planilhas",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO,
        font=(g.FONTE, 12, "bold"),
    ).pack(anchor="w")
    tk.Label(
        corpo,
        text=(
            "Cole o link do Excel/Sheets (aba Processo serve como base). "
            "Na geração, o app abre a aba semanal mais recente "
            "(DDMMYYYY / DD-MM-YYYY / DD/MM/YYYY) e monta a tabela "
            "Descrição | Responsável | Status | Desfecho. "
            "Copel (0020-26) já vem cadastrada."
        ),
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 9),
        wraplength=740,
        justify="left",
    ).pack(anchor="w", pady=(2, 10))

    form = tk.Frame(corpo, bg=g.COR_CARD)
    form.pack(fill="x")

    var_id = tk.StringVar()
    var_codigo = tk.StringVar()
    var_link = tk.StringVar()
    var_coord = tk.StringVar(value=usuario.nome_exibicao or usuario.nome_usuario)

    def _lbl(texto: str, col: int) -> None:
        tk.Label(
            form,
            text=texto,
            bg=g.COR_CARD,
            fg=g.COR_TEXTO_SUAVE,
            font=(g.FONTE, 8, "bold"),
        ).grid(row=0, column=col, sticky="w", padx=(0 if col == 0 else 8, 0))

    _lbl("ID DO PROJETO", 0)
    g.CampoArredondado(form, var_id, largura_px=260).grid(
        row=1, column=0, sticky="w", pady=(4, 0)
    )
    _lbl("CÓDIGO (opcional)", 1)
    g.CampoArredondado(form, var_codigo, largura_px=110).grid(
        row=1, column=1, sticky="w", padx=(8, 0), pady=(4, 0)
    )
    _lbl("COORDENADORA", 2)
    g.CampoArredondado(form, var_coord, largura_px=140).grid(
        row=1, column=2, sticky="w", padx=(8, 0), pady=(4, 0)
    )

    tk.Label(
        form,
        text="LINK DA PLANILHA DE AÇÕES SEMANAIS",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 8, "bold"),
    ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(10, 0))
    g.CampoArredondado(form, var_link, largura_px=520).grid(
        row=3, column=0, columnspan=3, sticky="w", pady=(4, 0)
    )

    cols = ("id", "codigo", "id_projeto", "coordenadora", "link", "ativo")
    tree = ttk.Treeview(corpo, columns=cols, show="headings", height=11)
    for col, titulo, larg in (
        ("id", "ID", 40),
        ("codigo", "Código", 80),
        ("id_projeto", "ID projeto", 220),
        ("coordenadora", "Coordenadora", 110),
        ("link", "Link", 220),
        ("ativo", "Ativo", 50),
    ):
        tree.heading(col, text=titulo)
        tree.column(col, width=larg, anchor="w")

    def atualizar_lista() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            listar_acoes_semanais,
        )

        try:
            itens = listar_acoes_semanais(config)
        except Exception as e:
            log_fn(f"Falha ao listar Ações semanais: {e}", "erro")
            return

        def _ui() -> None:
            for item in tree.get_children():
                tree.delete(item)
            for c in itens:
                tree.insert(
                    "",
                    "end",
                    iid=str(c.id),
                    values=(
                        c.id,
                        c.codigo_projeto,
                        c.id_projeto[:80],
                        c.coordenadora,
                        c.link_planilha[:80],
                        "sim" if c.ativo else "não",
                    ),
                )

        after(0, _ui)

    def salvar() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            upsert_acoes_semanais,
        )
        from status_report.infraestrutura.repositorio_postgres import registrar_log

        def _job() -> None:
            try:
                novo = upsert_acoes_semanais(
                    config,
                    codigo_projeto=var_codigo.get(),
                    id_projeto=var_id.get(),
                    link_planilha=var_link.get(),
                    coordenadora=var_coord.get(),
                    atualizado_por=usuario.nome_usuario,
                )
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao="cadastro_acoes_salvar",
                    detalhe=novo.codigo_projeto,
                    usuario_id=usuario.id,
                )
                log_fn(f"Ações semanais {novo.codigo_projeto} salvas.", "ok")
                after(
                    0,
                    lambda: (
                        var_id.set(""),
                        var_codigo.set(""),
                        var_link.set(""),
                        atualizar_lista(),
                    ),
                )
            except Exception as e:
                log_fn(f"Não foi possível salvar Ações semanais: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    def carregar_selecionado(_evento=None) -> None:
        sel = tree.selection()
        if not sel:
            return
        vals = tree.item(sel[0], "values")
        from status_report.infraestrutura.repositorio_cadastros import (
            listar_acoes_semanais,
        )

        def _job() -> None:
            try:
                for c in listar_acoes_semanais(config):
                    if str(c.id) == str(vals[0]):
                        link, idp, cod, coord = (
                            c.link_planilha,
                            c.id_projeto,
                            c.codigo_projeto,
                            c.coordenadora,
                        )
                        after(
                            0,
                            lambda: (
                                var_link.set(link),
                                var_id.set(idp),
                                var_codigo.set(cod),
                                var_coord.set(coord),
                            ),
                        )
                        return
            except Exception as e:
                log_fn(f"Falha ao carregar Ações semanais: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    def alternar_ativo() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            definir_ativo_acoes_semanais,
        )
        from status_report.infraestrutura.repositorio_postgres import registrar_log

        sel = tree.selection()
        if not sel:
            log_fn("Selecione um cadastro na lista.", "aviso")
            return
        uid = int(sel[0])
        vals = tree.item(sel[0], "values")
        ativo_atual = str(vals[5]).lower() in {"sim", "true", "1"}
        novo = not ativo_atual

        def _job() -> None:
            try:
                definir_ativo_acoes_semanais(config, uid, novo)
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao=(
                        "cadastro_acoes_ativar" if novo else "cadastro_acoes_desativar"
                    ),
                    detalhe=str(vals[1]),
                    usuario_id=usuario.id,
                )
                log_fn(
                    f"Ações semanais '{vals[1]}' "
                    f"{'ativadas' if novo else 'desativadas'}.",
                    "ok",
                )
                after(0, atualizar_lista)
            except Exception as e:
                log_fn(f"Falha ao atualizar Ações semanais: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    barra = tk.Frame(form, bg=g.COR_CARD)
    barra.grid(row=3, column=3, sticky="w", padx=(12, 0), pady=(4, 0))
    g.BotaoArredondado(
        barra, "Salvar", salvar,
        cor=g.COR_SUCESSO, cor_hover=g.COR_SUCESSO_HOVER,
        cor_fundo=g.COR_CARD, pad_x=16, pad_y=8, tamanho=10, raio=16,
    ).pack(side="left")
    g.BotaoArredondado(
        barra, "Ativar / Desativar", alternar_ativo,
        cor=g.COR_PRIMARIA, cor_hover=g.COR_PRIMARIA_HOVER,
        cor_fundo=g.COR_CARD, pad_x=12, pad_y=8, tamanho=10, raio=16,
    ).pack(side="left", padx=(8, 0))

    moldura = tk.Frame(corpo, bg=g.COR_CARD)
    moldura.pack(fill="both", expand=True, pady=(14, 0))
    scroll = tk.Scrollbar(moldura, command=tree.yview, width=12)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    tree.bind("<<TreeviewSelect>>", carregar_selecionado)

    threading.Thread(target=atualizar_lista, daemon=True).start()


def _construir_equipes_papeis(
    pai: tk.Frame,
    *,
    config: Configuracoes,
    usuario: Usuario,
    log_fn: Callable[[str, str], None],
    after: Callable,
) -> None:
    from status_report import gui as g

    card = g.CartaoArredondado(pai, expandir=True, raio=22)
    card.pack(fill="both", expand=True, padx=6, pady=6)
    corpo = card.inner

    tk.Label(
        corpo,
        text="Equipes e papéis — cadastro de planilhas",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO,
        font=(g.FONTE, 12, "bold"),
    ).pack(anchor="w")
    tk.Label(
        corpo,
        text=(
            "Cole o link do Excel/Sheets (aba Modelo). "
            "Na geração, o app usa a coluna de data mais recente com dados "
            "e monta até 2 slides: Papel/Processo | Dono | Key User. "
            "Copel (0020-26) já vem cadastrada."
        ),
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 9),
        wraplength=740,
        justify="left",
    ).pack(anchor="w", pady=(2, 10))

    form = tk.Frame(corpo, bg=g.COR_CARD)
    form.pack(fill="x")

    var_id = tk.StringVar()
    var_codigo = tk.StringVar()
    var_link = tk.StringVar()
    var_coord = tk.StringVar(value=usuario.nome_exibicao or usuario.nome_usuario)

    def _lbl(texto: str, col: int) -> None:
        tk.Label(
            form,
            text=texto,
            bg=g.COR_CARD,
            fg=g.COR_TEXTO_SUAVE,
            font=(g.FONTE, 8, "bold"),
        ).grid(row=0, column=col, sticky="w", padx=(0 if col == 0 else 8, 0))

    _lbl("ID DO PROJETO", 0)
    g.CampoArredondado(form, var_id, largura_px=260).grid(
        row=1, column=0, sticky="w", pady=(4, 0)
    )
    _lbl("CÓDIGO (opcional)", 1)
    g.CampoArredondado(form, var_codigo, largura_px=110).grid(
        row=1, column=1, sticky="w", padx=(8, 0), pady=(4, 0)
    )
    _lbl("COORDENADORA", 2)
    g.CampoArredondado(form, var_coord, largura_px=140).grid(
        row=1, column=2, sticky="w", padx=(8, 0), pady=(4, 0)
    )

    tk.Label(
        form,
        text="LINK DA PLANILHA DE EQUIPES E PAPÉIS",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 8, "bold"),
    ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(10, 0))
    g.CampoArredondado(form, var_link, largura_px=520).grid(
        row=3, column=0, columnspan=3, sticky="w", pady=(4, 0)
    )

    cols = ("id", "codigo", "id_projeto", "coordenadora", "link", "ativo")
    tree = ttk.Treeview(corpo, columns=cols, show="headings", height=11)
    for col, titulo, larg in (
        ("id", "ID", 40),
        ("codigo", "Código", 80),
        ("id_projeto", "ID projeto", 220),
        ("coordenadora", "Coordenadora", 110),
        ("link", "Link", 220),
        ("ativo", "Ativo", 50),
    ):
        tree.heading(col, text=titulo)
        tree.column(col, width=larg, anchor="w")

    def atualizar_lista() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            listar_equipes_papeis,
        )

        try:
            itens = listar_equipes_papeis(config)

            def _ui() -> None:
                tree.delete(*tree.get_children())
                for c in itens:
                    tree.insert(
                        "",
                        "end",
                        iid=str(c.id),
                        values=(
                            c.id,
                            c.codigo_projeto,
                            c.id_projeto,
                            c.coordenadora,
                            c.link_planilha,
                            "Sim" if c.ativo else "Não",
                        ),
                    )

            after(0, _ui)
        except Exception as e:
            log_fn(f"Falha ao listar Equipes e papéis: {e}", "erro")

    def carregar_selecionado(_evt=None) -> None:
        sel = tree.selection()
        if not sel:
            return
        vals = tree.item(sel[0], "values")
        var_codigo.set(str(vals[1]))
        var_id.set(str(vals[2]))
        var_coord.set(str(vals[3]))
        var_link.set(str(vals[4]))

    def salvar() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            upsert_equipes_papeis,
        )
        from status_report.infraestrutura.repositorio_postgres import registrar_log

        def _job() -> None:
            try:
                novo = upsert_equipes_papeis(
                    config,
                    codigo_projeto=var_codigo.get(),
                    id_projeto=var_id.get(),
                    link_planilha=var_link.get(),
                    coordenadora=var_coord.get(),
                    atualizado_por=usuario.nome_usuario,
                )
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao="cadastro_equipes_salvar",
                    detalhe=novo.codigo_projeto,
                    usuario_id=usuario.id,
                )
                log_fn(f"Equipes e papéis {novo.codigo_projeto} salvos.", "ok")
                after(0, atualizar_lista)
            except Exception as e:
                log_fn(f"Não foi possível salvar Equipes e papéis: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    def alternar_ativo() -> None:
        from status_report.infraestrutura.repositorio_cadastros import (
            definir_ativo_equipes_papeis,
        )
        from status_report.infraestrutura.repositorio_postgres import registrar_log

        sel = tree.selection()
        if not sel:
            log_fn("Selecione um cadastro na lista.", "aviso")
            return
        uid = int(sel[0])
        vals = tree.item(sel[0], "values")
        ativo_atual = str(vals[5]).lower() in {"sim", "true", "1"}
        novo = not ativo_atual

        def _job() -> None:
            try:
                definir_ativo_equipes_papeis(config, uid, novo)
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao=(
                        "cadastro_equipes_ativar"
                        if novo
                        else "cadastro_equipes_desativar"
                    ),
                    detalhe=str(vals[1]),
                    usuario_id=usuario.id,
                )
                log_fn(
                    f"Equipes e papéis '{vals[1]}' "
                    f"{'ativados' if novo else 'desativados'}.",
                    "ok",
                )
                after(0, atualizar_lista)
            except Exception as e:
                log_fn(f"Falha ao atualizar Equipes e papéis: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    barra = tk.Frame(form, bg=g.COR_CARD)
    barra.grid(row=3, column=3, sticky="w", padx=(12, 0), pady=(4, 0))
    g.BotaoArredondado(
        barra, "Salvar", salvar,
        cor=g.COR_SUCESSO, cor_hover=g.COR_SUCESSO_HOVER,
        cor_fundo=g.COR_CARD, pad_x=16, pad_y=8, tamanho=10, raio=16,
    ).pack(side="left")
    g.BotaoArredondado(
        barra, "Ativar / Desativar", alternar_ativo,
        cor=g.COR_PRIMARIA, cor_hover=g.COR_PRIMARIA_HOVER,
        cor_fundo=g.COR_CARD, pad_x=12, pad_y=8, tamanho=10, raio=16,
    ).pack(side="left", padx=(8, 0))

    moldura = tk.Frame(corpo, bg=g.COR_CARD)
    moldura.pack(fill="both", expand=True, pady=(14, 0))
    scroll = tk.Scrollbar(moldura, command=tree.yview, width=12)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    tree.bind("<<TreeviewSelect>>", carregar_selecionado)

    threading.Thread(target=atualizar_lista, daemon=True).start()
