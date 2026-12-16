# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_upgrade_dry_run.py
TITULO: --upgrade com --dry-run não pode alterar o projeto
DATA: 16/12/2026 14:23
MODIFICADO: 16/12/2026 14:23
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Bug de 16/12/2026 (docs/bugs/BUG-upgrade-ignora-dry-run.md): o ``main()``
despachava o ``--upgrade`` antes de olhar o ``--dry-run`` e o
``flow_upgrade`` ignorava a flag, então a "simulação" aplicava o upgrade de
verdade. O upgrade ainda não tem simulação própria: a combinação é recusada
com erro claro (saída 2), sem tocar em nenhum arquivo.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.lib.flows.upgrade import flow_upgrade

_ROOT = Path(__file__).parent.parent
_SCAFFOLD = [sys.executable, str(_ROOT / "scripts" / "scaffold.py")]
_NOME = "proj-dry"


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.setdefault("GIT_AUTHOR_NAME", "Test User")
    env.setdefault("GIT_AUTHOR_EMAIL", "test@example.com")
    env.setdefault("GIT_COMMITTER_NAME", "Test User")
    env.setdefault("GIT_COMMITTER_EMAIL", "test@example.com")
    return subprocess.run(
        [*_SCAFFOLD, *args], capture_output=True, text=True, env=env, check=False
    )


def _foto(raiz: Path) -> dict[str, bytes | str]:
    """Conteúdo de cada arquivo (e alvo de cada symlink) fora do .git."""
    foto: dict[str, bytes | str] = {}
    for caminho in sorted(raiz.rglob("*")):
        rel = caminho.relative_to(raiz)
        if rel.parts[0] == ".git":
            continue
        if caminho.is_symlink():
            foto[str(rel)] = f"-> {os.readlink(caminho)}"
        elif caminho.is_file():
            foto[str(rel)] = caminho.read_bytes()
    return foto


@pytest.fixture(scope="module")
def projeto(tmp_path_factory: pytest.TempPathFactory) -> Path:
    base = tmp_path_factory.mktemp("upgrade-dry-run")
    r = _run(
        [
            "--new",
            "--ci",
            "--no-log",
            "--name",
            _NOME,
            "--domain",
            "programming",
            "--language",
            "python",
            "--target-dir",
            str(base),
            "--no-github-setup",
        ]
    )
    assert r.returncode == 0, r.stderr[-2000:]
    proj = base / _NOME
    # Deixa o projeto "desatualizado": o upgrade de verdade recriaria isto.
    (proj / "docs" / "INDEX.md").unlink()
    return proj


@pytest.mark.parametrize(
    "args",
    [
        ["upgrade", "--dry-run", "--ci"],
        ["--upgrade", "--dry-run", "--ci"],
        ["upgrade", "--dry-run"],
    ],
    ids=["subcomando", "flag-legada", "sem-ci"],
)
def test_upgrade_dry_run_recusado_sem_alterar_nada(
    projeto: Path, args: list[str]
) -> None:
    antes = _foto(projeto)

    r = _run([*args, "--no-log", "--target-dir", str(projeto)])

    assert r.returncode == 2, r.stdout[-2000:] + r.stderr[-2000:]
    assert "--dry-run" in r.stdout + r.stderr
    assert _foto(projeto) == antes


def test_upgrade_dry_run_json_devolve_erro_em_json(projeto: Path) -> None:
    antes = _foto(projeto)

    r = _run(
        [
            "upgrade",
            "--dry-run",
            "--json",
            "--ci",
            "--no-log",
            "--target-dir",
            str(projeto),
        ]
    )

    assert r.returncode == 2
    saida = json.loads(r.stdout)
    assert "--dry-run" in saida["error"]
    assert _foto(projeto) == antes


def test_flow_upgrade_com_dry_run_nao_le_nem_escreve(tmp_path: Path) -> None:
    """Chamado direto (ex.: pelo menu), o flow também recusa antes de tudo."""
    args = argparse.Namespace(
        target_dir=str(tmp_path / "nao-existe"),
        dry_run=True,
        json_output=False,
        ci=True,
        force=False,
    )

    assert flow_upgrade(args) == 2
    assert not (tmp_path / "nao-existe").exists()


def test_upgrade_sem_dry_run_continua_aplicando(projeto: Path) -> None:
    r = _run(["upgrade", "--ci", "--no-log", "--target-dir", str(projeto)])

    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert (projeto / "docs" / "INDEX.md").exists()
