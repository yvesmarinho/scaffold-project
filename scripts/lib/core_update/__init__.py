# -*- coding: utf-8 -*-
"""
NOME: core_update
TITULO: update-core — distribui e atualiza o core global da sessão (issue #98)
DATA: 15/12/2026 11:15
MODIFICADO: 15/12/2026 11:15
VERSÃO: 0.1.0
DEPEND: biblioteca padrão (git, gh e uv chamados como processos)

O core (``ocs``, skills, hooks e timer) é mantido no obsidian-claude-system.
Este pacote só fixa a tag a instalar (``scaffold/core-version``), mantém um
clone dedicado nessa tag e chama o instalador do próprio core
(``uv run ocs-instalar --tudo``). Nenhum código do core vive aqui (ADR-009).

Camadas:

- ``domain``: versão fixada, estados da instalação e exceções semânticas;
- ``application``: casos de uso ``AtualizarCore`` e ``DiagnosticarCore``;
- ``infrastructure``: git/gh/uv como processos, arquivos e caminhos.

HISTÓRICO:
    15/12/2026 11:15 - 0.1.0 - Criação (issue #98).

STATUS: DEV
"""
