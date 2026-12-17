# -*- coding: utf-8 -*-
"""
-------------------------------------------------------------------------
NOME..: copilot.py
LANG..: Python3
TITULO: Plugin de integração do GitHub Copilot no scaffold
DATA..: 23/06/2026 10:00
MODIFICADO: 17/12/2026 09:33
VERSÃO: 0.3.0
HOST..: local
LOCAL.: scripts/lib/ai/plugins/
OBS...: Encapsula toda a lógica de setup do GitHub Copilot:
        - Diretório docs/copilot
        - Regras e instruções Copilot
        - Cópia de copilot-instructions

DEPEND: scripts/lib/templates.py, scripts/lib/project.py

-------------------------------------------------------------------------
Modifications.....:
 Date          Rev    Author           Description
 23/06/2026    1      scaffold         Elaboração
 16/12/2026    2      scaffold         Sem symlink para .copilot-shared (ADR-003, decisão 6)

-------------------------------------------------------------------------
STATUS: DEV
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..base import AIPlugin

if TYPE_CHECKING:
    from ...config import CreatedItem, ProjectConfig


class CopilotPlugin(AIPlugin):
    """
    Plugin de integração do GitHub Copilot no scaffold.

    Copia .copilot-rules.md do template, gera regras e instruções Copilot,
    e copia os arquivos de instrução do template para o projeto.
    """

    name = "copilot"
    label = "GitHub Copilot"

    def owned_paths(self, project_name: str) -> list[str]:
        """
        Arquivos do Copilot: regras genéricas, regras do projeto e instruções.

        :param project_name: Nome do projeto.
        :type project_name: str
        :return: Caminhos relativos à raiz do projeto.
        :rtype: list[str]

        >>> CopilotPlugin().owned_paths("app")[1]
        '.copilot-rules-app.md'
        """
        return [
            ".copilot-rules.md",
            f".copilot-rules-{project_name}.md",
            ".github/copilot-instructions.md",
        ]

    def get_dirs(self) -> list[str]:
        """
        Retorna diretórios exclusivos do GitHub Copilot.

        :return: Lista com o diretório docs/copilot.
        :rtype: list[str]

        >>> CopilotPlugin().get_dirs()
        ['docs/copilot']
        """
        return ["docs/copilot"]

    def get_files(self) -> list[tuple[str, str]]:
        """
        Retorna arquivos de template do Copilot.

        Os arquivos Copilot são gerados dinamicamente (não são templates
        estáticos), portanto esta lista está vazia.

        :return: Lista vazia.
        :rtype: list[tuple[str, str]]

        >>> CopilotPlugin().get_files()
        []
        """
        return []

    def setup(self, config: ProjectConfig) -> list[CreatedItem]:
        """
        Executa setup completo do GitHub Copilot em projeto recém-criado.

        Gera regras, gera instruções e copia
        os arquivos de instrução do template.

        :param config: Configuração do projeto.
        :type config: ProjectConfig
        :return: Lista de itens criados.
        :rtype: list[CreatedItem]
        """
        from ... import project, templates

        results: list[CreatedItem] = []
        results.append(templates.generate_copilot_rules(config))
        results.append(templates.generate_copilot_instructions(config))
        results.extend(project.copy_copilot_instructions(config))
        return results

    def upgrade(self, config: ProjectConfig, force: bool = False) -> list[CreatedItem]:
        """
        Re-aplica configuração do GitHub Copilot em projeto existente.

        :param config: Configuração do projeto.
        :type config: ProjectConfig
        :param force: Se True, sobrescreve arquivos existentes.
        :type force: bool
        :return: Lista de itens processados.
        :rtype: list[CreatedItem]
        """
        from ... import project, templates

        results: list[CreatedItem] = []
        results.append(templates.generate_copilot_rules(config))
        results.append(templates.generate_copilot_instructions(config))
        results.extend(project.copy_copilot_instructions(config, force=force))
        return results
