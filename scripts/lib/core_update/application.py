# -*- coding: utf-8 -*-
"""
NOME: application.py
TITULO: Casos de uso do update-core — atualizar e diagnosticar (--dry-run)
DATA: 15/12/2026 11:15
MODIFICADO: 17/12/2026 12:46
VERSÃO: 0.2.0
DEPEND: lib.core_update.domain

Os casos de uso dependem só das portas (``Protocol``) abaixo; git, gh e uv
ficam nos adaptadores de ``infrastructure``.

HISTÓRICO:
    15/12/2026 11:15 - 0.1.0 - Criação (issue #98).
    17/12/2026 12:46 - 0.2.0 - ``DiagnosticarCore.executar(buscar=False)``: só
        as tags locais, para o aviso do ``--upgrade`` (Fase 4, item 4).

STATUS: DEV
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .domain import (
    SAIDA_OK,
    SAIDA_RECUSA,
    CloneError,
    Diagnostico,
    InstaladorFalhouError,
    InstaladorRecusouError,
    SegredoAusenteError,
    TagInexistenteError,
    VersaoCore,
    classificar,
)

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Portas
# ---------------------------------------------------------------------------


class RepositorioCore(Protocol):
    """Clone dedicado do core (nunca o checkout de desenvolvimento)."""

    @property
    def caminho(self) -> Path: ...

    def existe(self) -> bool: ...

    def clonar(self) -> None: ...

    def buscar_tags(self) -> None: ...

    def commit_da_tag(self, tag: str) -> str | None: ...

    def tem_segredo(self) -> bool: ...

    def trocar_para(self, tag: str) -> None: ...

    def e_ancestral(self, a: str, b: str) -> bool | None: ...


class Instalador(Protocol):
    """Instalador do próprio core (``ocs-instalar --tudo``)."""

    def instalar(self, clone: Path, force: bool = False) -> int: ...


class RegistroInstalacao(Protocol):
    """Registro gravado pelo ``ocs-instalar`` (``instalacao.json``)."""

    def commit_instalado(self) -> str | None: ...


# ---------------------------------------------------------------------------
# Casos de uso
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ResultadoAtualizacao:
    """O que o ``update-core`` fez."""

    versao: VersaoCore
    commit: str
    clonado: bool


def _exigir_versao(versao: object) -> VersaoCore:
    if not isinstance(versao, VersaoCore):
        raise TypeError(f"versao deve ser VersaoCore, não {type(versao).__name__}")
    return versao


class AtualizarCore:
    """Põe o clone dedicado na tag fixada e chama o instalador do core."""

    def __init__(self, repositorio: RepositorioCore, instalador: Instalador) -> None:
        self._repo = repositorio
        self._instalador = instalador

    def executar(self, versao: VersaoCore, force: bool = False) -> ResultadoAtualizacao:
        """
        Atualiza o core para ``versao``.

        Ordem: clonar (se faltar) → buscar tags → conferir a tag → conferir o
        segredo → trocar a tag → instalar. Tudo o que pode recusar vem antes
        de mexer no clone, para não instalar pela metade.

        :raises CloneError: falha ao clonar, buscar ou trocar a tag.
        :raises TagInexistenteError: a tag fixada não existe no core.
        :raises SegredoAusenteError: falta ``<clone>/.secrets/obsidian.json``.
        :raises FerramentaAusenteError: git, gh ou uv fora do PATH.
        :raises InstaladorFalhouError: ``ocs-instalar`` saiu com 1 (ou outro código).
        :raises InstaladorRecusouError: ``ocs-instalar`` saiu com 2.
        """
        versao = _exigir_versao(versao)
        log.info("=== update-core: %s em %s ===", versao.tag, self._repo.caminho)

        clonado = False
        if not self._repo.existe():
            log.info("Clone dedicado ausente: clonando")
            self._repo.clonar()
            clonado = True

        self._repo.buscar_tags()
        commit = self._repo.commit_da_tag(versao.tag)
        if commit is None:
            raise TagInexistenteError(
                f"a tag {versao.tag} não existe no repositório do core "
                "(confira scaffold/core-version)"
            )

        if not self._repo.tem_segredo():
            segredo = self._repo.caminho / ".secrets" / "obsidian.json"
            raise SegredoAusenteError(
                f"falta {segredo} (configuração da REST API do Obsidian). "
                "Coloque o arquivo nesse caminho e rode de novo; o update-core "
                "não cria nem copia segredos"
            )

        self._repo.trocar_para(versao.tag)

        codigo = self._instalador.instalar(self._repo.caminho, force=force)
        if codigo == SAIDA_RECUSA:
            raise InstaladorRecusouError(
                "ocs-instalar recusou a instalação (trava: retrocesso de versão "
                "ou árvore suja); veja a mensagem acima"
            )
        if codigo != SAIDA_OK:
            raise InstaladorFalhouError(
                f"ocs-instalar falhou (saída {codigo}); veja a mensagem acima"
            )

        log.info("Core %s instalado (commit %s)", versao.tag, commit[:7])
        return ResultadoAtualizacao(versao=versao, commit=commit, clonado=clonado)


class DiagnosticarCore:
    """``--dry-run``: compara a instalação com a tag fixada, sem instalar."""

    def __init__(
        self, repositorio: RepositorioCore, registro: RegistroInstalacao
    ) -> None:
        self._repo = repositorio
        self._registro = registro

    def executar(self, versao: VersaoCore, buscar: bool = True) -> Diagnostico:
        """
        Diagnostica a instalação. Nunca clona, troca a tag nem instala; com o
        clone presente, só busca as tags (sem rede, usa as locais).

        :param buscar: ``False`` não busca as tags no remoto (sem rede).

        :raises RegistroInvalidoError: ``instalacao.json`` ilegível.
        :raises TagInexistenteError: a tag fixada não existe no clone.
        """
        versao = _exigir_versao(versao)
        instalado = self._registro.commit_instalado()

        if not self._repo.existe():
            estado = classificar(instalado, None, None, None)
            return Diagnostico(
                fixada=versao,
                commit_fixado=None,
                commit_instalado=instalado,
                estado=estado,
                detalhe=(
                    f"clone dedicado ausente em {self._repo.caminho}: "
                    "rode o update-core para clonar e instalar"
                ),
            )

        detalhe = ""
        if buscar:
            try:
                self._repo.buscar_tags()
            except CloneError as erro:
                log.warning("Sem acesso ao repositório do core: %s", erro)
                detalhe = (
                    "sem acesso ao repositório do core: comparado com as tags locais"
                )

        fixado = self._repo.commit_da_tag(versao.tag)
        if fixado is None:
            raise TagInexistenteError(
                f"a tag {versao.tag} não existe no clone do core "
                "(confira scaffold/core-version)"
            )

        antes: bool | None = None
        depois: bool | None = None
        if instalado is not None and instalado != fixado:
            antes = self._repo.e_ancestral(instalado, fixado)
            depois = self._repo.e_ancestral(fixado, instalado)

        return Diagnostico(
            fixada=versao,
            commit_fixado=fixado,
            commit_instalado=instalado,
            estado=classificar(instalado, fixado, antes, depois),
            detalhe=detalhe,
        )
