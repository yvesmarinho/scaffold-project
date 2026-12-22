# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_gitignore_backups.py
TITULO: Projetos gerados ignoram os *.backup que o --upgrade cria
DATA: 15/12/2026 15:30
MODIFICADO: 17/12/2026 10:45
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Validação de 15/12/2026 (docs/bugs/BUG-upgrade-backup-sobrescrito.md): o
``--upgrade`` grava ``<arquivo>.backup`` (e ``<arquivo>.<carimbo>.backup``),
mas o ``.gitignore`` gerado não os ignorava; eles apareciam no ``git status``
e entravam num ``git add .``.

Regras cobertas:

- o template ``gitignore.tmpl`` tem ``*.backup``;
- no upgrade, o ``GitignoreMerger`` acrescenta ``*.backup`` **no fim**, numa
  seção própria, sem repetir o cabeçalho de segurança do topo;
- idempotente: a 2ª rodada não muda nada;
- ``.gitignore`` que já ignora ``*.backup`` fica intacto.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from scripts.lib.file_merge import GitignoreMerger

_RAIZ = Path(__file__).resolve().parents[1]
_TEMPLATE = _RAIZ / "scaffold" / "templates" / "base" / "gitignore.tmpl"

_SEGURANCA_COMPLETA = "\n".join(GitignoreMerger.CRITICAL_PATTERNS) + "\n"
# padrões de rotina no fim: *.backup e as pastas de backup do upgrade (17/12/2026)
_FIM = GitignoreMerger.TRAILING_PATTERNS


def _padroes(texto: str) -> list[str]:
    return [
        linha.strip()
        for linha in texto.splitlines()
        if linha.strip() and not linha.strip().startswith("#")
    ]


def test_template_ignora_backups() -> None:
    assert "*.backup" in _padroes(_TEMPLATE.read_text(encoding="utf-8"))


def test_merge_acrescenta_backup_no_fim_sem_novo_cabecalho(tmp_path: Path) -> None:
    gitignore = tmp_path / ".gitignore"
    original = "# Segurança\n" + _SEGURANCA_COMPLETA + "\n# Python\n__pycache__/\n"
    gitignore.write_text(original, encoding="utf-8")

    resultado = GitignoreMerger().merge(gitignore, "", interactive=False)

    texto = gitignore.read_text(encoding="utf-8")
    assert resultado.status == "created"
    assert texto.startswith(original)
    assert _padroes(texto)[-len(_FIM) :] == _FIM
    assert "Template Security" not in texto


def test_merge_com_seguranca_ausente_faz_os_dois(tmp_path: Path) -> None:
    gitignore = tmp_path / ".gitignore"
    gitignore.write_text("__pycache__/\n", encoding="utf-8")

    GitignoreMerger().merge(gitignore, "", interactive=False)

    padroes = _padroes(gitignore.read_text(encoding="utf-8"))
    assert padroes[0] == ".secrets/"
    assert padroes[-len(_FIM) :] == _FIM
    assert padroes.count("*.backup") == 1
    assert "__pycache__/" in padroes


def test_merge_idempotente(tmp_path: Path) -> None:
    gitignore = tmp_path / ".gitignore"
    gitignore.write_text(_SEGURANCA_COMPLETA, encoding="utf-8")

    GitignoreMerger().merge(gitignore, "", interactive=False)
    depois_1 = gitignore.read_text(encoding="utf-8")
    segundo = GitignoreMerger().merge(gitignore, "", interactive=False)

    assert segundo.status == "skipped"
    assert gitignore.read_text(encoding="utf-8") == depois_1


def test_merge_sem_quebra_de_linha_final(tmp_path: Path) -> None:
    gitignore = tmp_path / ".gitignore"
    gitignore.write_text(_SEGURANCA_COMPLETA + "dist/", encoding="utf-8")

    GitignoreMerger().merge(gitignore, "", interactive=False)

    padroes = _padroes(gitignore.read_text(encoding="utf-8"))
    assert "dist/" in padroes
    assert "dist/*.backup" not in padroes
    assert padroes[-len(_FIM) :] == _FIM


@pytest.mark.skipif(shutil.which("git") is None, reason="git ausente")
def test_git_ignora_backup_com_carimbo(tmp_path: Path) -> None:
    gitignore = tmp_path / ".gitignore"
    gitignore.write_text(_SEGURANCA_COMPLETA, encoding="utf-8")
    GitignoreMerger().merge(gitignore, "", interactive=False)
    git = shutil.which("git")
    assert git is not None
    subprocess.run([git, "init", "-q", str(tmp_path)], check=True)

    for nome in (
        ".vscode/settings.json.backup",
        ".vscode/settings.json.20261215-150809.backup",
    ):
        proc = subprocess.run(
            [git, "-C", str(tmp_path), "check-ignore", "-q", nome], check=False
        )
        assert proc.returncode == 0, nome
