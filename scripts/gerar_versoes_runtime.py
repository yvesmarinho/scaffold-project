#!/usr/bin/env python3
# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: gerar_versoes_runtime.py
TITULO: Gera o manifesto de versões publicadas dos arquivos de runtime
DATA: 15/12/2026 15:08
MODIFICADO: 15/12/2026 15:11
VERSÃO: 1.0.0
DEPEND: git (opcional)
STATUS: DEV

O ``--upgrade`` atualiza sozinho um arquivo de runtime do projeto quando ele
bate com uma versão já publicada pelo scaffold (o usuário não o editou). Este
script grava ``scaffold/templates/runtime/versoes-conhecidas.json`` com o
sha256 de cada versão: a atual, as do manifesto anterior e todas as do
histórico do git (no caminho de hoje e no antigo, ``scripts/<rel>``).

O manifesto só cresce: uma versão registrada nunca sai. Sem git (ou com clone
raso), usa o que estiver disponível.

Uso::

    python3 scripts/gerar_versoes_runtime.py          # grava
    python3 scripts/gerar_versoes_runtime.py --check  # 1 se desatualizado

Histórico:
    1.0.0 (15/12/2026): versão inicial (docs/bugs/BUG-upgrade-nao-propaga-fix-sanitize.md).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.project import RUNTIME_FILES  # noqa: E402

_RAIZ = Path(__file__).resolve().parents[1]
_RUNTIME = Path("scaffold") / "templates" / "runtime" / "scripts"
MANIFESTO = _RAIZ / "scaffold" / "templates" / "runtime" / "versoes-conhecidas.json"
_SP = ZoneInfo("America/Sao_Paulo")

log = logging.getLogger(__name__)


def _git(*args: str) -> subprocess.CompletedProcess[bytes] | None:
    """Roda git na raiz do repositório; ``None`` se o git não existir."""
    git = shutil.which("git")
    if git is None:
        return None
    try:
        return subprocess.run(
            [git, "-C", str(_RAIZ), *args], capture_output=True, check=False
        )
    except OSError:
        return None


def _historico(rel: str) -> set[str]:
    """sha256 de cada versão de ``rel`` no git (caminho atual e antigo)."""
    hashes: set[str] = set()
    for caminho in ((_RUNTIME / rel).as_posix(), f"scripts/{rel}"):
        proc = _git("log", "--all", "--format=%H", "--", caminho)
        if proc is None or proc.returncode != 0:
            continue
        for commit in proc.stdout.decode().split():
            arvore = _git("ls-tree", commit, "--", caminho)
            if arvore is None or arvore.stdout.startswith(b"120000"):
                continue  # ausente ou symlink (scripts/<rel> após a fatia 4)
            blob = _git("show", f"{commit}:{caminho}")
            if blob is not None and blob.returncode == 0:
                hashes.add(hashlib.sha256(blob.stdout).hexdigest())
    return hashes


def _ler_manifesto() -> dict[str, list[str]]:
    """Arquivos do manifesto atual; ``{}`` se não existir."""
    if not MANIFESTO.exists():
        return {}
    dados = json.loads(MANIFESTO.read_text(encoding="utf-8"))
    arquivos: dict[str, list[str]] = dados["arquivos"]
    return arquivos


def calcular() -> dict[str, list[str]]:
    """
    Manifesto completo: anterior ∪ versão atual ∪ histórico do git.

    :rtype: dict[str, list[str]]
    """
    anterior = _ler_manifesto()
    resultado: dict[str, list[str]] = {}
    for rel in RUNTIME_FILES:
        atual = hashlib.sha256((_RAIZ / _RUNTIME / rel).read_bytes()).hexdigest()
        hashes = set(anterior.get(rel, [])) | {atual} | _historico(rel)
        resultado[rel] = sorted(hashes)
    return resultado


def main(argv: list[str] | None = None) -> int:
    """Grava o manifesto ou, com ``--check``, diz se está desatualizado."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[3])
    parser.add_argument("--check", action="store_true", help="só confere")
    args = parser.parse_args(argv)

    try:
        anterior = _ler_manifesto()
        novo = calcular()
    except (OSError, ValueError, KeyError) as erro:
        log.error("Falha ao calcular o manifesto: %s", erro)
        return 1

    if novo == anterior:
        log.info("Manifesto em dia: %s", MANIFESTO.relative_to(_RAIZ))
        return 0
    if args.check:
        faltando = sorted(r for r in novo if set(novo[r]) - set(anterior.get(r, [])))
        extras = sorted(set(anterior) - set(novo))
        log.error(
            "Manifesto desatualizado (faltam versões de: %s; sobram: %s). "
            "Rode: make runtime-hashes",
            ", ".join(faltando) or "-",
            ", ".join(extras) or "-",
        )
        return 1

    agora = datetime.now(_SP).strftime("%d/%m/%Y %H:%M")
    criado = agora
    if MANIFESTO.exists():
        criado = json.loads(MANIFESTO.read_text(encoding="utf-8"))["_meta"]["criado_em"]
    conteudo = {
        "_meta": {"criado_em": criado, "modificado_em": agora},
        "schema_version": 1,
        "descricao": (
            "sha256 de todas as versões publicadas de cada arquivo de runtime. "
            "Gerado por scripts/gerar_versoes_runtime.py; não editar à mão."
        ),
        "arquivos": novo,
    }
    MANIFESTO.write_text(
        json.dumps(conteudo, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    log.info("Manifesto gravado: %s", MANIFESTO.relative_to(_RAIZ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
