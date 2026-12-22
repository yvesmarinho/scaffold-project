# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: switch.py
TITULO: Troca de IA no upgrade — arquivos que sobraram da IA anterior
DATA: 17/12/2026 09:33
MODIFICADO: 17/12/2026 09:34
VERSÃO: 1.0.0
DEPEND: scripts/lib/ai/registry.py, scripts/lib/project.py
STATUS: DEV

``--upgrade --ai-assistant <ia>`` troca a IA do projeto (17/12/2026). O
upgrade aplica a nova IA e grava no ``.scaffold-state.yaml``, mas não apaga
nada da IA que saiu: este módulo só lista esses arquivos, para o dono do
projeto decidir.

Fontes da lista:

- ``AIPlugin.owned_paths`` de cada plugin que saiu;
- o manifesto ``.specify/integrations/<integração>.manifest.json`` de cada
  integração do SpecKit que saiu, e os arquivos que ele registra.

Só entram caminhos que existem e ficam dentro do projeto.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING

from .registry import resolve_plugins

if TYPE_CHECKING:
    from ..config import ProjectConfig

log = logging.getLogger(__name__)

_MANIFESTOS = Path(".specify") / "integrations"


def _integracoes(ai_assistant: str) -> set[str]:
    """Integrações do ``specify`` usadas por ``ai_assistant``."""
    from ..project import _AI_TO_SPECIFY

    return set(_AI_TO_SPECIFY.get(ai_assistant, []))


def _arquivos_do_manifesto(raiz: Path, integracao: str) -> list[Path]:
    """
    O manifesto da integração e os arquivos que ele registra.

    Manifesto ilegível ou fora do formato esperado entra sozinho na lista.
    """
    manifesto = raiz / _MANIFESTOS / f"{integracao}.manifest.json"
    if not manifesto.is_file():
        return []
    caminhos = [manifesto]
    try:
        dados = json.loads(manifesto.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as error:
        log.warning("Manifesto %s ilegível: %s", manifesto.name, error)
        return caminhos
    arquivos = dados.get("files") if isinstance(dados, dict) else None
    if isinstance(arquivos, dict):
        caminhos.extend(raiz / rel for rel in arquivos if isinstance(rel, str))
    return caminhos


def arquivos_da_ia_anterior(config: ProjectConfig, ia_anterior: str) -> list[Path]:
    """
    Arquivos que só existiam por causa de ``ia_anterior`` e a IA atual não usa.

    A IA atual é ``config.ai_assistant``. Nada é apagado.

    :param config: Configuração do projeto, já com a IA nova.
    :type config: ProjectConfig
    :param ia_anterior: IA gravada no state antes da troca.
    :type ia_anterior: str
    :return: Caminhos absolutos, ordenados, sem repetição.
    :rtype: list[Path]

    :Example:

    >>> sorted(_integracoes("both"))
    ['claude', 'copilot']
    """
    raiz = config.project_path
    atuais = {p.name for p in resolve_plugins(config.ai_assistant)}
    candidatos: list[Path] = []
    for plugin in resolve_plugins(ia_anterior):
        if plugin.name not in atuais:
            candidatos.extend(
                raiz / rel for rel in plugin.owned_paths(config.project_name)
            )
    for integracao in _integracoes(ia_anterior) - _integracoes(config.ai_assistant):
        candidatos.extend(_arquivos_do_manifesto(raiz, integracao))

    dentro = raiz.resolve()
    encontrados = {
        p
        for p in candidatos
        if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(dentro)
    }
    return sorted(encontrados, key=lambda p: str(p.relative_to(raiz)))
