# -*- coding: utf-8 -*-
"""
NOME: domain.py
TITULO: Domínio do update-core — versão fixada, estados e exceções
DATA: 15/12/2026 11:15
MODIFICADO: 15/12/2026 11:16
VERSÃO: 0.1.0
DEPEND: biblioteca padrão

Sem dependência de git, uv ou sistema de arquivos: só regras e contratos.

HISTÓRICO:
    15/12/2026 11:15 - 0.1.0 - Criação (contrato, antes dos testes; issue #98).

STATUS: DEV
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

_PADRAO_TAG = re.compile(r"^v\d+\.\d+\.\d+$")
_PADRAO_COMMIT = re.compile(r"^[0-9a-f]{40}$")

# Códigos de saída do update-core, os mesmos do ``ocs-instalar``.
SAIDA_OK = 0
SAIDA_FALHA = 1
SAIDA_RECUSA = 2


# ---------------------------------------------------------------------------
# Exceções semânticas
# ---------------------------------------------------------------------------


class CoreUpdateError(Exception):
    """Base das falhas do update-core. ``codigo`` é o código de saída da CLI."""

    codigo: int = SAIDA_FALHA


class VersaoInvalidaError(CoreUpdateError):
    """``scaffold/core-version`` ausente, vazio ou fora do formato ``vX.Y.Z``."""

    codigo = SAIDA_RECUSA


class FerramentaAusenteError(CoreUpdateError):
    """``git``, ``gh`` ou ``uv`` não encontrado no PATH."""


class CloneError(CoreUpdateError):
    """Falha ao clonar, buscar tags ou trocar a tag do clone dedicado."""


class TagInexistenteError(CoreUpdateError):
    """A tag fixada não existe no repositório do core."""


class SegredoAusenteError(CoreUpdateError):
    """``<clone>/.secrets/obsidian.json`` não existe: o instalador não pode rodar."""


class RegistroInvalidoError(CoreUpdateError):
    """``instalacao.json`` do core existe, mas não é legível ou não tem o commit."""


class InstaladorFalhouError(CoreUpdateError):
    """``ocs-instalar`` saiu com 1: falha numa etapa da instalação."""


class InstaladorRecusouError(CoreUpdateError):
    """``ocs-instalar`` saiu com 2: recusa da trava (retrocesso, árvore suja)."""

    codigo = SAIDA_RECUSA


# ---------------------------------------------------------------------------
# Value objects
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class VersaoCore:
    """
    Tag do core fixada no scaffold (``vX.Y.Z``).

    :Example:

    >>> VersaoCore.de_texto(" v0.4.0\\n").tag
    'v0.4.0'
    >>> VersaoCore.de_texto("0.4.0")
    Traceback (most recent call last):
    ...
    lib.core_update.domain.VersaoInvalidaError: versão do core inválida: '0.4.0' (esperado vX.Y.Z)
    """

    tag: str

    def __post_init__(self) -> None:
        if not isinstance(self.tag, str) or not _PADRAO_TAG.match(self.tag):
            raise VersaoInvalidaError(
                f"versão do core inválida: {self.tag!r} (esperado vX.Y.Z)"
            )

    @classmethod
    def de_texto(cls, texto: str) -> VersaoCore:
        """Lê a versão do conteúdo de ``scaffold/core-version``."""
        if not isinstance(texto, str):
            raise VersaoInvalidaError("versão do core inválida: conteúdo não é texto")
        return cls(texto.strip())


class EstadoInstalacao(Enum):
    """Comparação entre o core instalado e a tag fixada."""

    EM_DIA = "em dia"
    ATRASADA = "atrasada"
    A_FRENTE = "à frente"
    DIVERGENTE = "divergente"
    NAO_INSTALADA = "não instalada"
    INDETERMINADA = "indeterminada"


@dataclass(frozen=True)
class Diagnostico:
    """Resultado do ``--dry-run``: nada é instalado nem alterado."""

    fixada: VersaoCore
    commit_fixado: str | None
    commit_instalado: str | None
    estado: EstadoInstalacao
    detalhe: str = ""


def commit_valido(commit: object) -> bool:
    """
    Diz se ``commit`` é um SHA-1 completo em minúsculas.

    :Example:

    >>> commit_valido("5a924b16c92e454c065b3a1284ad99bfed313d86")
    True
    >>> commit_valido("5a924b1")
    False
    """
    return isinstance(commit, str) and bool(_PADRAO_COMMIT.match(commit))


def classificar(
    commit_instalado: str | None,
    commit_fixado: str | None,
    instalado_antes_do_fixado: bool | None,
    fixado_antes_do_instalado: bool | None,
) -> EstadoInstalacao:
    """
    Classifica a instalação a partir dos commits e da ancestralidade no git.

    ``*_antes_do_*`` é ``None`` quando a ancestralidade não pôde ser calculada
    (por exemplo, sem clone dedicado).

    :Example:

    >>> classificar(None, "a" * 40, None, None)
    <EstadoInstalacao.NAO_INSTALADA: 'não instalada'>
    >>> classificar("a" * 40, "a" * 40, None, None)
    <EstadoInstalacao.EM_DIA: 'em dia'>
    >>> classificar("a" * 40, "b" * 40, True, False)
    <EstadoInstalacao.ATRASADA: 'atrasada'>
    """
    if commit_instalado is None:
        return EstadoInstalacao.NAO_INSTALADA
    if commit_fixado is None:
        return EstadoInstalacao.INDETERMINADA
    if commit_instalado == commit_fixado:
        return EstadoInstalacao.EM_DIA
    if instalado_antes_do_fixado:
        return EstadoInstalacao.ATRASADA
    if fixado_antes_do_instalado:
        return EstadoInstalacao.A_FRENTE
    if instalado_antes_do_fixado is None or fixado_antes_do_instalado is None:
        return EstadoInstalacao.INDETERMINADA
    return EstadoInstalacao.DIVERGENTE
