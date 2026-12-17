# -*- coding: utf-8 -*-
"""
-------------------------------------------------------------------------
NOME..: claude.py
LANG..: Python3
TITULO: Plugin de integração do Claude Code (Anthropic) no scaffold
DATA..: 23/06/2026 10:00
MODIFICADO: 17/12/2026 09:33
VERSÃO: 0.1.0
HOST..: local
LOCAL.: scripts/lib/ai/plugins/
OBS...: Encapsula toda a lógica de setup do Claude Code:
        - Arquivos de template (CLAUDE.md, .claude/settings.json)
        - Cópia de configuração Claude (commands, skills)

DEPEND: scripts/lib/project.py

-------------------------------------------------------------------------
Modifications.....:
 Date          Rev    Author           Description
 23/06/2026    1      scaffold         Elaboração

-------------------------------------------------------------------------
STATUS: DEV
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..base import AIPlugin

if TYPE_CHECKING:
    from ...config import CreatedItem, ProjectConfig


class ClaudePlugin(AIPlugin):
    """
    Plugin de integração do Claude Code (Anthropic) no scaffold.

    Cria CLAUDE.md, .claude/settings.json e copia commands/skills
    da pasta template para o projeto gerado.
    """

    name = "claude"
    label = "Claude Code (Anthropic)"

    def owned_paths(self, project_name: str) -> list[str]:
        """
        Arquivos do Claude Code: os de ``get_files`` e os slash commands do scaffold.

        :param project_name: Nome do projeto (não usado pelo Claude).
        :type project_name: str
        :return: Caminhos relativos à raiz do projeto.
        :rtype: list[str]

        >>> "CLAUDE.md" in ClaudePlugin().owned_paths("app")
        True
        """
        from ...project import _CLAUDE_TEMPLATES

        comandos = _CLAUDE_TEMPLATES / "commands"
        extras = (
            [f".claude/commands/{f.name}" for f in sorted(comandos.glob("*.md"))]
            if comandos.is_dir()
            else []
        )
        return super().owned_paths(project_name) + extras

    def get_dirs(self) -> list[str]:
        """
        Retorna diretórios exclusivos do Claude Code.

        Nota: .claude/, .claude/commands e .claude/skills já estão em
        DIRS_BASE de project.py, portanto não precisam ser repetidos aqui.

        :return: Lista vazia (diretórios já declarados em DIRS_BASE).
        :rtype: list[str]

        >>> ClaudePlugin().get_dirs()
        []
        """
        return []

    def get_files(self) -> list[tuple[str, str]]:
        """
        Retorna os templates de arquivos exclusivos do Claude Code.

        Delega para project.get_claude_files() para manter os templates
        centralizados em project.py.

        :return: Lista de (caminho_relativo, conteúdo_template).
        :rtype: list[tuple[str, str]]
        """
        from ...project import get_claude_files

        return get_claude_files()

    def setup(self, config: ProjectConfig) -> list[CreatedItem]:
        """
        Executa setup completo do Claude Code em projeto recém-criado.

        Copia CLAUDE.md personalizado, settings.json e demais assets
        Claude (commands, skills) do template para o projeto.

        :param config: Configuração do projeto.
        :type config: ProjectConfig
        :return: Lista de itens criados.
        :rtype: list[CreatedItem]
        """
        from ...project import copy_claude_config

        return list(copy_claude_config(config))

    def upgrade(self, config: ProjectConfig, force: bool = False) -> list[CreatedItem]:
        """
        Re-aplica configuração do Claude Code em projeto existente.

        :param config: Configuração do projeto.
        :type config: ProjectConfig
        :param force: Se True, sobrescreve arquivos existentes.
        :type force: bool
        :return: Lista de itens processados.
        :rtype: list[CreatedItem]
        """
        from ...project import copy_claude_config

        return list(copy_claude_config(config, force=force))
