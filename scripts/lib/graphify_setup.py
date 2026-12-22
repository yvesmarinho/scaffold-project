# -*- coding: utf-8 -*-
"""
NOME: graphify_setup.py
TITULO: graphify no projeto gerado — seção no CLAUDE.md, extração e item no TODO
DATA: 17/12/2026 14:45
MODIFICADO: 17/12/2026 14:46
VERSÃO: 0.1.0
DEPEND: lib.config

Fase 4, item 6, do plano de conclusão (decisão D6):

- criação: seção ``## graphify`` no ``CLAUDE.md`` e ``graphify update .``
  (só AST, sem custo de API); graphify ausente ou com falha só gera aviso;
  ``--ci`` não extrai;
- ``--upgrade``: só a seção, sem extrair;
- enquanto ``graphify-out/graph.json`` não existir, o ``docs/TODO.md`` do
  projeto ganha um item para rodar a extração.

Tudo é idempotente: a segunda passada não muda nada.

HISTÓRICO:
    17/12/2026 14:45 - 0.1.0 - Criação (Fase 4, item 6).

STATUS: DEV
"""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
from collections.abc import Callable
from typing import Any

from .config import CreatedItem, ProjectConfig

log = logging.getLogger(__name__)

TIMEOUT_EXTRACAO = 300

SECAO_GRAPHIFY = """## graphify

Este projeto tem um grafo de conhecimento em `graphify-out/` (god nodes, \
comunidades e relações entre arquivos). A pasta não é versionada: \
recrie-a com `graphify update .`.

Regras:
- Para perguntas sobre o código, rode primeiro `graphify query "<pergunta>"` \
quando `graphify-out/graph.json` existir. Use `graphify path "<A>" "<B>"` \
para relações e `graphify explain "<conceito>"` para um conceito: devolvem \
um subgrafo, em geral bem menor que o `GRAPH_REPORT.md` ou um grep.
- Se existir `graphify-out/wiki/index.md`, use-o para navegar em vez de ler \
o código bruto.
- Leia `graphify-out/GRAPH_REPORT.md` só para revisão ampla de arquitetura \
ou quando query/path/explain não bastarem.
- Depois de alterar o código, rode `graphify update .` para manter o grafo \
atual (só AST, sem custo de API).
"""

ITEM_TODO = (
    "- [ ] Gerar o grafo de conhecimento: rodar `graphify update .` na raiz "
    "do projeto (cria `graphify-out/`; ver a seção graphify do `CLAUDE.md`)"
)

_TITULO_SECAO = re.compile(r"^## graphify[ \t]*$", re.MULTILINE)
_TITULO_PENDENTE = re.compile(r"^## [^\n]*Pendente[^\n]*\n(?:[ \t]*\n)?", re.MULTILINE)

Executor = Callable[..., "subprocess.CompletedProcess[Any]"]
Localizador = Callable[[str], "str | None"]


def garantir_secao_graphify(config: ProjectConfig) -> CreatedItem:
    """
    Acrescenta a seção ``## graphify`` ao fim do ``CLAUDE.md``, se faltar.

    Sem ``CLAUDE.md`` (projeto só com Copilot) nada é criado.

    :param config: configuração do projeto.
    :return: ``updated``, ``skipped`` ou ``warning`` (falha de leitura/escrita).
    """
    caminho = config.project_path / "CLAUDE.md"
    if not caminho.is_file():
        return CreatedItem(caminho, "file", "skipped", "sem CLAUDE.md")
    try:
        texto = caminho.read_text(encoding="utf-8")
        if _TITULO_SECAO.search(texto):
            return CreatedItem(caminho, "file", "skipped", "seção graphify já existe")
        separador = (
            "" if texto.endswith("\n\n") else ("\n" if texto.endswith("\n") else "\n\n")
        )
        caminho.write_text(texto + separador + SECAO_GRAPHIFY, encoding="utf-8")
    except (OSError, UnicodeDecodeError) as erro:
        log.warning("Seção graphify não gravada em %s: %s", caminho, erro)
        return CreatedItem(
            caminho, "file", "warning", f"seção graphify não gravada: {erro}"
        )
    return CreatedItem(caminho, "file", "updated", "seção graphify acrescentada")


def extrair_grafo(
    config: ProjectConfig,
    executar: Executor = subprocess.run,
    localizar: Localizador = shutil.which,
    timeout: int = TIMEOUT_EXTRACAO,
) -> CreatedItem:
    """
    Roda ``graphify update .`` na pasta do projeto. Nunca levanta.

    :param config: configuração do projeto.
    :param executar: ``subprocess.run`` (injetável nos testes).
    :param localizar: ``shutil.which`` (injetável nos testes).
    :param timeout: limite em segundos.
    :return: ``created`` com o grafo gerado; ``warning`` se o graphify não
        está instalado ou falhou.
    """
    destino = config.project_path / "graphify-out"
    graphify = localizar("graphify")
    if graphify is None:
        return CreatedItem(
            destino, "dir", "warning",
            "graphify não instalado: grafo não gerado (item no docs/TODO.md)",
        )  # fmt: skip
    try:
        proc = executar(
            [graphify, "update", "."],
            cwd=config.project_path,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as erro:
        log.warning("graphify update falhou: %s", erro)
        return CreatedItem(destino, "dir", "warning", f"graphify falhou: {erro}")
    if proc.returncode != 0:
        log.warning("graphify update saiu com %s: %s", proc.returncode, proc.stderr)
        return CreatedItem(
            destino, "dir", "warning", f"graphify saiu com {proc.returncode}"
        )
    return CreatedItem(destino, "dir", "created", "grafo gerado (graphify update .)")


def registrar_todo_graphify(config: ProjectConfig) -> CreatedItem:
    """
    Põe no ``docs/TODO.md`` o item para gerar o grafo, se ele ainda não existe.

    O item vai para o início da seção "Pendente" (criada no fim se faltar);
    o resto do arquivo é preservado.

    :param config: configuração do projeto.
    :return: ``updated``, ``skipped`` (grafo existente ou item já presente) ou
        ``warning`` (sem ``docs/TODO.md`` ou falha de leitura/escrita).
    """
    caminho = config.project_path / "docs" / "TODO.md"
    if (config.project_path / "graphify-out" / "graph.json").is_file():
        return CreatedItem(caminho, "file", "skipped", "grafo já gerado")
    if not caminho.is_file():
        return CreatedItem(
            caminho, "file", "warning",
            "sem docs/TODO.md: rode `graphify update .` para gerar o grafo",
        )  # fmt: skip
    try:
        texto = caminho.read_text(encoding="utf-8")
        if "graphify update ." in texto:
            return CreatedItem(caminho, "file", "skipped", "item do graphify já existe")
        pendente = _TITULO_PENDENTE.search(texto)
        if pendente:
            novo = texto[: pendente.end()] + ITEM_TODO + "\n" + texto[pendente.end() :]
        else:
            fim = "" if texto.endswith("\n") else "\n"
            novo = f"{texto}{fim}\n## 🔵 Pendente\n\n{ITEM_TODO}\n"
        caminho.write_text(novo, encoding="utf-8")
    except (OSError, UnicodeDecodeError) as erro:
        log.warning("Item do graphify não gravado em %s: %s", caminho, erro)
        return CreatedItem(caminho, "file", "warning", f"TODO não atualizado: {erro}")
    return CreatedItem(caminho, "file", "updated", "item para gerar o grafo")


def preparar_graphify(
    config: ProjectConfig,
    extrair: bool,
    executar: Executor = subprocess.run,
    localizar: Localizador = shutil.which,
) -> list[CreatedItem]:
    """
    Seção no ``CLAUDE.md``, extração (se ``extrair``) e item no TODO.

    :param config: configuração do projeto.
    :param extrair: ``True`` na criação interativa; ``False`` no ``--ci`` e no
        ``--upgrade``.
    :return: os itens, na ordem: seção, extração (se houver), TODO.
    """
    itens = [garantir_secao_graphify(config)]
    if extrair:
        itens.append(extrair_grafo(config, executar=executar, localizar=localizar))
    itens.append(registrar_todo_graphify(config))
    return itens
