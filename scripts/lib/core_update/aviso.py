# -*- coding: utf-8 -*-
"""
NOME: aviso.py
TITULO: Aviso de core desatualizado para o --upgrade (sem instalar)
DATA: 17/12/2026 12:46
MODIFICADO: 17/12/2026 12:46
VERSÃO: 0.1.0
DEPEND: lib.core_update.application, lib.core_update.infrastructure

O ``--upgrade`` de um projeto mostra uma linha quando o core da sessão
(``ocs``) instalado está atrasado ou divergente em relação à tag fixada em
``scaffold/core-version`` (decisão D5 do plano de conclusão). Nunca instala,
nunca clona e não usa a rede: compara só com as tags do clone local.

Em máquina sem o core (sem clone ou sem registro, como no CI) fica em
silêncio, e nenhuma falha daqui interrompe o upgrade.

HISTÓRICO:
    17/12/2026 12:46 - 0.1.0 - Criação (Fase 4, item 4).

STATUS: DEV
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from pathlib import Path

from .application import DiagnosticarCore, RegistroInstalacao, RepositorioCore
from .domain import (
    CoreUpdateError,
    EstadoInstalacao,
    TagInexistenteError,
    VersaoCore,
)
from .infrastructure import (
    GitRepositorioCore,
    RegistroJson,
    arquivo_registro,
    ler_versao,
    origem_core,
    pasta_clone,
)

log = logging.getLogger(__name__)

_COMO_ATUALIZAR = "rode `make update-core` na pasta do scaffold-project"


def aviso_core(
    versao: VersaoCore,
    repositorio: RepositorioCore,
    registro: RegistroInstalacao,
) -> str | None:
    """
    Linha de aviso quando o core instalado precisa de update; senão ``None``.

    Avisa com o core ``atrasado`` ou ``divergente`` e com a tag fixada ausente
    do clone local (o pin é mais novo que o clone). Fica em silêncio com o
    core em dia, à frente, não instalado, sem clone ou com registro ilegível.

    :param versao: tag fixada em ``scaffold/core-version``.
    :param repositorio: clone dedicado do core (só leitura, sem rede).
    :param registro: registro da instalação gravado pelo ``ocs-instalar``.
    :return: a linha de aviso, ou ``None``.
    """
    if not repositorio.existe():
        return None
    try:
        diag = DiagnosticarCore(repositorio, registro).executar(versao, buscar=False)
    except TagInexistenteError:
        return (
            f"⚠️  Core da sessão (ocs) atrasado: a tag {versao.tag} fixada no "
            f"scaffold ainda não está no clone local; {_COMO_ATUALIZAR}"
        )
    except CoreUpdateError as erro:
        log.info("Aviso do core ignorado: %s", erro)
        return None

    if diag.estado is EstadoInstalacao.ATRASADA:
        return (
            f"⚠️  Core da sessão (ocs) atrasado em relação ao {versao.tag} "
            f"fixado no scaffold; {_COMO_ATUALIZAR}"
        )
    if diag.estado is EstadoInstalacao.DIVERGENTE:
        return (
            f"⚠️  Core da sessão (ocs) divergente do {versao.tag} fixado no "
            f"scaffold; {_COMO_ATUALIZAR}"
        )
    return None


def aviso_core_da_maquina(
    arquivo_versao: Path, env: Mapping[str, str], home: Path
) -> str | None:
    """
    :func:`aviso_core` com o clone e o registro reais desta máquina.

    Nunca levanta: ``core-version`` ausente ou inválido e falhas de leitura
    resultam em ``None``.

    :param arquivo_versao: ``scaffold/core-version`` do scaffold.
    :param env: variáveis de ambiente (``OCS_CORE_CLONE_DIR``, ``XDG_*``).
    :param home: pasta pessoal do usuário.
    :return: a linha de aviso, ou ``None``.
    """
    try:
        versao = ler_versao(arquivo_versao)
        repositorio = GitRepositorioCore(pasta_clone(env, home), origem_core(env))
        registro = RegistroJson(arquivo_registro(env, home))
        return aviso_core(versao, repositorio, registro)
    except (CoreUpdateError, OSError) as erro:
        log.info("Aviso do core ignorado: %s", erro)
        return None
