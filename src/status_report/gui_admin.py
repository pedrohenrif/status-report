"""Aba de administracao: cadastro de usuarios e consulta de logs."""
from __future__ import annotations

import threading
import tkinter as tk
from datetime import datetime
from tkinter import ttk
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from status_report.configuracao import Configuracoes
    from status_report.infraestrutura.repositorio_postgres import Usuario


def construir_aba_admin(
    pai: tk.Frame,
    *,
    config: Configuracoes,
    usuario: Usuario,
    log_fn: Callable[[str, str], None],
    after: Callable,
) -> None:
    """Monta a aba Admin com cadastro e logs filtraveis."""
    from status_report import gui as g

    notebook = ttk.Notebook(pai, style="GHR.TNotebook")
    notebook.pack(fill="both", expand=True, padx=4, pady=4)

    aba_users = tk.Frame(notebook, bg=g.COR_FUNDO)
    aba_logs = tk.Frame(notebook, bg=g.COR_FUNDO)
    notebook.add(aba_users, text="  Usuários  ")
    notebook.add(aba_logs, text="  Logs de acesso  ")

    _construir_usuarios(
        aba_users, config=config, usuario=usuario, log_fn=log_fn, after=after
    )
    _construir_logs(aba_logs, config=config, log_fn=log_fn, after=after)


def _construir_usuarios(
    pai: tk.Frame,
    *,
    config: Configuracoes,
    usuario: Usuario,
    log_fn: Callable[[str, str], None],
    after: Callable,
) -> None:
    from status_report import gui as g

    card = g.CartaoArredondado(pai, expandir=True)
    card.pack(fill="both", expand=True, padx=6, pady=6)
    corpo = card.inner

    tk.Label(
        corpo,
        text="Cadastro de usuários",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO,
        font=(g.FONTE, 12, "bold"),
    ).pack(anchor="w")
    tk.Label(
        corpo,
        text="Sem senha — a coordenadora informa só o nome de usuário ao abrir o app.",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 9),
    ).pack(anchor="w", pady=(2, 10))

    form = tk.Frame(corpo, bg=g.COR_CARD)
    form.pack(fill="x")

    var_nome = tk.StringVar()
    var_exibicao = tk.StringVar()
    var_papel = tk.StringVar(value="admin")

    tk.Label(
        form,
        text="NOME DE USUÁRIO",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 8, "bold"),
    ).grid(row=0, column=0, sticky="w")
    g.CampoArredondado(form, var_nome, largura_px=200).grid(
        row=1, column=0, sticky="w", pady=(4, 0)
    )

    tk.Label(
        form,
        text="NOME EXIBIÇÃO",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 8, "bold"),
    ).grid(row=0, column=1, sticky="w", padx=(12, 0))
    g.CampoArredondado(form, var_exibicao, largura_px=220).grid(
        row=1, column=1, sticky="w", padx=(12, 0), pady=(4, 0)
    )

    tk.Label(
        form,
        text="PAPEL",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO_SUAVE,
        font=(g.FONTE, 8, "bold"),
    ).grid(row=0, column=2, sticky="w", padx=(12, 0))
    combo_papel = ttk.Combobox(
        form,
        textvariable=var_papel,
        values=("admin", "coordenadora"),
        state="readonly",
        width=14,
        style="GHR.TCombobox",
    )
    combo_papel.grid(row=1, column=2, sticky="w", padx=(12, 0), pady=(4, 0))
    # Padrao atual: todas as coordenadoras entram como admin (aba Cadastros).

    cols = ("id", "usuario", "exibicao", "papel", "ativo")
    tree = ttk.Treeview(corpo, columns=cols, show="headings", height=12)
    for col, titulo, larg in (
        ("id", "ID", 50),
        ("usuario", "Usuário", 140),
        ("exibicao", "Exibição", 180),
        ("papel", "Papel", 110),
        ("ativo", "Ativo", 70),
    ):
        tree.heading(col, text=titulo)
        tree.column(col, width=larg, anchor="w")

    def atualizar_lista() -> None:
        from status_report.infraestrutura.repositorio_postgres import listar_usuarios

        try:
            users = listar_usuarios(config)
        except Exception as e:
            log_fn(f"Falha ao listar usuários: {e}", "erro")
            return

        def _ui() -> None:
            for item in tree.get_children():
                tree.delete(item)
            for u in users:
                tree.insert(
                    "",
                    "end",
                    iid=str(u.id),
                    values=(
                        u.id,
                        u.nome_usuario,
                        u.nome_exibicao,
                        u.papel,
                        "sim" if u.ativo else "não",
                    ),
                )

        after(0, _ui)

    def cadastrar() -> None:
        from status_report.infraestrutura.repositorio_postgres import (
            criar_usuario,
            registrar_log,
        )

        nome = var_nome.get().strip()
        exibicao = var_exibicao.get().strip() or nome
        papel = var_papel.get().strip() or "coordenadora"
        if not nome:
            log_fn("Informe o nome de usuário.", "aviso")
            return

        def _job() -> None:
            try:
                novo = criar_usuario(
                    config,
                    nome_usuario=nome,
                    nome_exibicao=exibicao,
                    papel=papel,
                )
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao="admin_criar_usuario",
                    detalhe=f"{novo.nome_usuario} ({novo.papel})",
                    usuario_id=usuario.id,
                )
                log_fn(f"Usuário '{novo.nome_usuario}' cadastrado.", "ok")
                after(
                    0,
                    lambda: (var_nome.set(""), var_exibicao.set(""), atualizar_lista()),
                )
            except Exception as e:
                log_fn(f"Não foi possível cadastrar: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    def alternar_ativo() -> None:
        from status_report.infraestrutura.repositorio_postgres import (
            definir_ativo_usuario,
            registrar_log,
        )

        sel = tree.selection()
        if not sel:
            log_fn("Selecione um usuário na lista.", "aviso")
            return
        uid = int(sel[0])
        vals = tree.item(sel[0], "values")
        ativo_atual = str(vals[4]).lower() in {"sim", "true", "1"}
        novo_ativo = not ativo_atual
        nome_alvo = str(vals[1])

        def _job() -> None:
            try:
                definir_ativo_usuario(config, uid, novo_ativo)
                registrar_log(
                    config,
                    nome_usuario=usuario.nome_usuario,
                    acao="admin_ativar_usuario" if novo_ativo else "admin_desativar_usuario",
                    detalhe=nome_alvo,
                    usuario_id=usuario.id,
                )
                log_fn(
                    f"Usuário '{nome_alvo}' {'ativado' if novo_ativo else 'desativado'}.",
                    "ok",
                )
                after(0, atualizar_lista)
            except Exception as e:
                log_fn(f"Falha ao atualizar usuário: {e}", "erro")

        threading.Thread(target=_job, daemon=True).start()

    acoes = tk.Frame(form, bg=g.COR_CARD)
    acoes.grid(row=1, column=3, sticky="w", padx=(14, 0))
    g.BotaoArredondado(
        acoes,
        "Cadastrar",
        cadastrar,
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
        pad_x=14,
        pad_y=8,
        tamanho=10,
    ).pack(side="left", padx=(8, 0))

    moldura = tk.Frame(corpo, bg=g.COR_CARD)
    moldura.pack(fill="both", expand=True, pady=(14, 0))
    scroll = tk.Scrollbar(moldura, command=tree.yview, width=12)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")

    threading.Thread(target=atualizar_lista, daemon=True).start()


def _construir_logs(
    pai: tk.Frame,
    *,
    config: Configuracoes,
    log_fn: Callable[[str, str], None],
    after: Callable,
) -> None:
    from status_report import gui as g

    card = g.CartaoArredondado(pai, expandir=True)
    card.pack(fill="both", expand=True, padx=6, pady=6)
    corpo = card.inner

    tk.Label(
        corpo,
        text="Logs de acesso",
        bg=g.COR_CARD,
        fg=g.COR_TEXTO,
        font=(g.FONTE, 12, "bold"),
    ).pack(anchor="w")

    filtros = tk.Frame(corpo, bg=g.COR_CARD)
    filtros.pack(fill="x", pady=(8, 6))

    var_user = tk.StringVar()
    var_acao = tk.StringVar()
    var_ip = tk.StringVar()
    var_de = tk.StringVar()
    var_ate = tk.StringVar()

    def _campo(label: str, var: tk.StringVar, col: int, larg: int = 140) -> None:
        tk.Label(
            filtros,
            text=label,
            bg=g.COR_CARD,
            fg=g.COR_TEXTO_SUAVE,
            font=(g.FONTE, 8, "bold"),
        ).grid(row=0, column=col, sticky="w", padx=(0 if col == 0 else 8, 0))
        g.CampoArredondado(filtros, var, largura_px=larg).grid(
            row=1,
            column=col,
            sticky="w",
            padx=(0 if col == 0 else 8, 0),
            pady=(4, 0),
        )

    _campo("USUÁRIO", var_user, 0, 130)
    _campo("AÇÃO", var_acao, 1, 130)
    _campo("IP", var_ip, 2, 110)
    _campo("DE (DD/MM/AAAA)", var_de, 3, 120)
    _campo("ATÉ (DD/MM/AAAA)", var_ate, 4, 120)

    cols = ("quando", "usuario", "acao", "detalhe", "ip", "host", "ok")
    tree = ttk.Treeview(corpo, columns=cols, show="headings", height=14)
    for col, titulo, larg in (
        ("quando", "Quando", 140),
        ("usuario", "Usuário", 110),
        ("acao", "Ação", 130),
        ("detalhe", "Detalhe", 220),
        ("ip", "IP", 110),
        ("host", "Hostname", 120),
        ("ok", "OK", 40),
    ):
        tree.heading(col, text=titulo)
        tree.column(col, width=larg, anchor="w")

    def _parse_data(texto: str):
        t = (texto or "").strip()
        if not t:
            return None
        return datetime.strptime(t, "%d/%m/%Y").date()

    def filtrar() -> None:
        from status_report.infraestrutura.repositorio_postgres import listar_logs

        try:
            de = _parse_data(var_de.get())
            ate = _parse_data(var_ate.get())
        except ValueError:
            log_fn("Datas dos filtros devem estar em DD/MM/AAAA.", "aviso")
            return

        def _job() -> None:
            try:
                logs = listar_logs(
                    config,
                    nome_usuario=var_user.get(),
                    acao=var_acao.get(),
                    ip_local=var_ip.get(),
                    data_inicio=de,
                    data_fim=ate,
                )
            except Exception as e:
                log_fn(f"Falha ao carregar logs: {e}", "erro")
                return

            def _ui() -> None:
                for item in tree.get_children():
                    tree.delete(item)
                for lg in logs:
                    quando = (
                        lg.criado_em.strftime("%d/%m/%Y %H:%M:%S") if lg.criado_em else ""
                    )
                    tree.insert(
                        "",
                        "end",
                        values=(
                            quando,
                            lg.nome_usuario,
                            lg.acao,
                            (lg.detalhe or "")[:120],
                            lg.ip_local or "",
                            lg.hostname or "",
                            "sim" if lg.sucesso else "não",
                        ),
                    )

            after(0, _ui)

        threading.Thread(target=_job, daemon=True).start()

    g.BotaoArredondado(
        filtros,
        "Filtrar",
        filtrar,
        cor=g.COR_PRIMARIA,
        cor_hover=g.COR_PRIMARIA_HOVER,
        cor_fundo=g.COR_CARD,
        pad_x=16,
        pad_y=8,
        tamanho=10,
    ).grid(row=1, column=5, sticky="w", padx=(12, 0), pady=(4, 0))

    moldura = tk.Frame(
        corpo, bg=g.COR_CARD, highlightthickness=1, highlightbackground=g.COR_BORDA
    )
    moldura.pack(fill="both", expand=True, pady=(10, 0))
    scroll = tk.Scrollbar(moldura, command=tree.yview, width=12)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")

    filtrar()
