#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NOME: update_core.py
TITULO: update-core — instala/atualiza o core global da sessão na versão fixada
DATA: 15/12/2026 11:15
MODIFICADO: 15/12/2026 11:19
VERSÃO: 0.1.0
DEPEND: lib.core_update (biblioteca padrão); git, gh e uv no PATH

Uso::

    python3 scripts/update_core.py [--dry-run] [--force] [--core-version ARQ]
    make update-core [ARGS="--dry-run"]
    update-core [--dry-run]            # instalado em ~/.local/bin

Saída: 0 ok; 1 falha (git/gh/uv ausente, clone, tag inexistente, segredo
ausente, falha do ``ocs-instalar``); 2 recusa (trava do ``ocs-instalar``,
``scaffold/core-version`` inválido ou uso inválido).

Quem mantém o quê (ADR-009): o código do core vive no obsidian-claude-system;
aqui só se fixa a tag e se chama o instalador de lá.

HISTÓRICO:
    15/12/2026 11:15 - 0.1.0 - Criação (issue #98).

STATUS: DEV
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.core_update.application import AtualizarCore, DiagnosticarCore  # noqa: E402
from lib.core_update.domain import (  # noqa: E402
    SAIDA_OK,
    SAIDA_RECUSA,
    CoreUpdateError,
    Diagnostico,
    EstadoInstalacao,
)
from lib.core_update.infrastructure import (  # noqa: E402
    GitRepositorioCore,
    RegistroJson,
    UvInstalador,
    arquivo_registro,
    ler_versao,
    origem_core,
    pasta_clone,
)

VERSAO_PADRAO = Path(__file__).resolve().parent.parent / "scaffold" / "core-version"
_ICONES = {
    EstadoInstalacao.EM_DIA: "✅",
    EstadoInstalacao.ATRASADA: "⚠️ ",
    EstadoInstalacao.A_FRENTE: "ℹ️ ",
    EstadoInstalacao.DIVERGENTE: "⚠️ ",
    EstadoInstalacao.NAO_INSTALADA: "⚠️ ",
    EstadoInstalacao.INDETERMINADA: "❔",
}


def config_logging() -> bool:
    """Configuração única de logging (stderr)."""
    if logging.getLogger().hasHandlers():
        return True
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s",
    )
    return True


def _saida(texto: str) -> None:
    sys.stdout.write(texto + "\n")


def _erro(texto: str) -> None:
    sys.stderr.write(texto + "\n")


def _curto(commit: str | None) -> str:
    return commit[:7] if commit else "—"


def _mostrar(diag: Diagnostico) -> None:
    _saida(f"Core fixado:   {diag.fixada.tag} ({_curto(diag.commit_fixado)})")
    _saida(f"Core instalado: {_curto(diag.commit_instalado)}")
    _saida(f"{_ICONES[diag.estado]} Instalação {diag.estado.value}")
    if diag.estado is EstadoInstalacao.ATRASADA:
        _saida("   Rode `make update-core` para atualizar.")
    if diag.detalhe:
        _saida(f"   {diag.detalhe}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="update-core",
        description=(
            "Instala ou atualiza o core global da sessão (ocs, skills, hooks, "
            "timer) na versão fixada em scaffold/core-version, a partir de um "
            "clone dedicado do obsidian-claude-system."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="compara a versão instalada com a fixada, sem instalar",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="repassa --force ao ocs-instalar (skills antigas editadas à mão)",
    )
    parser.add_argument(
        "--core-version",
        type=Path,
        default=VERSAO_PADRAO,
        help="arquivo com a tag fixada (padrão: scaffold/core-version)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Ponto de entrada. Converte as exceções do domínio em código de saída."""
    config_logging()
    try:
        args = _parser().parse_args(argv)
    except SystemExit as saida:
        return SAIDA_OK if saida.code in (0, None) else SAIDA_RECUSA

    env = dict(os.environ)
    home = Path.home()
    try:
        versao = ler_versao(args.core_version)
        repo = GitRepositorioCore(pasta_clone(env, home), origem_core(env))
        if args.dry_run:
            registro = RegistroJson(arquivo_registro(env, home))
            _mostrar(DiagnosticarCore(repo, registro).executar(versao))
            return SAIDA_OK
        resultado = AtualizarCore(repo, UvInstalador()).executar(
            versao, force=args.force
        )
    except CoreUpdateError as erro:
        _erro(f"❌ update-core: {erro}")
        return erro.codigo

    _saida(
        f"✅ Core {resultado.versao.tag} instalado ({_curto(resultado.commit)})"
        + (" — clone dedicado criado" if resultado.clonado else "")
    )
    return SAIDA_OK


if __name__ == "__main__":
    sys.exit(main())
