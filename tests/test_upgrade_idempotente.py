# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_upgrade_idempotente.py
TITULO: Fase 3 — upgrade idempotente (rodar duas vezes não muda nada)
DATA: 16/12/2026 19:17
MODIFICADO: 16/12/2026 19:17
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Diagnóstico de 16/12/2026: três upgrades seguidos num projeto recém-gerado
e o diff de hashes entre eles. Em regime estável, cada upgrade ainda:

- reescrevia ``.github/ISSUE_TEMPLATE/*.md`` e criava um backup com carimbo
  novo, mesmo sem mudança (``IssueTemplateMerger._merge_markdown`` marcava o
  corpo como "updated" quando a similaridade passava de 70%, inclusive 100%);
- regravava ``.git-hooks/pre-commit.secrets`` e o reportava como ``updated``
  com o mesmo conteúdo;
- dizia "já está atualizado" olhando só os ``created`` — ``updated`` e
  ``merged`` não contavam.

Os demais pontos (consolidação do ``.copilot-rules``, ``updated_at`` e
``specify init``) dependem de decisão: ver
docs/planning/QUESTIONARIO-FASE3-UPGRADE-IDEMPOTENTE-2026-12-16.md.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.lib import project
from scripts.lib.config import CreatedItem, ProjectConfig
from scripts.lib.flows import upgrade as upgrade_mod
from scripts.lib.issue_template_merge import IssueTemplateMerger

_ROOT = Path(__file__).resolve().parent.parent
_NOME = "proj-idem"
_TPL_ISSUE = (
    _ROOT / "scaffold" / "templates" / "base-configs" / "common" / "ISSUE_TEMPLATE"
)


# ===========================================================================
# IssueTemplateMerger
# ===========================================================================


def _backups(pasta: Path, nome: str) -> list[Path]:
    return sorted(
        p
        for p in pasta.iterdir()
        if p.name.startswith(nome + ".") and p.name.endswith(".backup")
    )


@pytest.mark.parametrize(
    "nome", ["bug_report.md", "feature_request.md", "improvement.md"]
)
def test_issue_template_igual_ao_template_e_skipped_sem_backup(
    tmp_path: Path, nome: str
) -> None:
    pasta = tmp_path / ".github" / "ISSUE_TEMPLATE"
    pasta.mkdir(parents=True)
    template = (_TPL_ISSUE / nome).read_text(encoding="utf-8")
    arquivo = pasta / nome
    arquivo.write_text(template, encoding="utf-8")

    item = IssueTemplateMerger().merge(arquivo, template, interactive=False)

    assert item.status == "skipped"
    assert arquivo.read_text(encoding="utf-8") == template
    assert _backups(pasta, nome) == []


def test_issue_template_segundo_merge_nao_reescreve(tmp_path: Path) -> None:
    pasta = tmp_path / ".github" / "ISSUE_TEMPLATE"
    pasta.mkdir(parents=True)
    arquivo = pasta / "bug_report.md"
    arquivo.write_text("---\nname: Bug\n---\n\n## Descrição antiga\n", encoding="utf-8")
    template = "---\nname: Bug\nlabels: [bug]\n---\n\n## Descrição antiga\n"

    primeiro = IssueTemplateMerger().merge(arquivo, template, interactive=False)
    depois_do_primeiro = arquivo.read_text(encoding="utf-8")
    segundo = IssueTemplateMerger().merge(arquivo, template, interactive=False)

    assert primeiro.status == "merged" and "labels" in depois_do_primeiro
    assert segundo.status == "skipped"
    assert arquivo.read_text(encoding="utf-8") == depois_do_primeiro
    assert len(_backups(pasta, "bug_report.md")) == 1


def test_issue_template_corpo_novo_do_template_ainda_atualiza(tmp_path: Path) -> None:
    pasta = tmp_path / ".github" / "ISSUE_TEMPLATE"
    pasta.mkdir(parents=True)
    arquivo = pasta / "bug_report.md"
    arquivo.write_text(
        "---\nname: Bug\n---\n\n## Descrição\n\nPassos para reproduzir o erro\n",
        encoding="utf-8",
    )
    template = "---\nname: Bug\n---\n\n## Descrição\n\nPassos para reproduzir o erro\n\n## Ambiente\n"
    item = IssueTemplateMerger().merge(arquivo, template, interactive=False)
    assert item.status == "merged"
    assert "## Ambiente" in arquivo.read_text(encoding="utf-8")


# ===========================================================================
# pre-commit.secrets
# ===========================================================================


def _cfg(alvo: Path) -> ProjectConfig:
    return ProjectConfig(
        project_name=_NOME,
        project_title="Proj Idem",
        description="",
        domain="programming",
        language="python",
        github_repo=None,
        target_dir=alvo,
        created_at="2026-12-16T19:30:00-03:00",
    )


def _hook(itens: list[CreatedItem]) -> CreatedItem:
    return next(i for i in itens if i.path.name == "pre-commit.secrets")


def test_hook_de_seguranca_criado_ja_e_executavel(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    item = _hook(project.create_structure(cfg))
    assert item.status == "created"
    assert os.access(item.path, os.X_OK)


def test_hook_de_seguranca_igual_e_skipped(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    project.create_structure(cfg)
    hook = cfg.project_path / ".git-hooks" / "pre-commit.secrets"
    antes = hook.stat().st_mtime_ns

    item = _hook(project.create_structure(cfg))

    assert item.status == "skipped"
    assert hook.stat().st_mtime_ns == antes


def test_hook_de_seguranca_diferente_e_atualizado(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    project.create_structure(cfg)
    hook = cfg.project_path / ".git-hooks" / "pre-commit.secrets"
    hook.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")

    item = _hook(project.create_structure(cfg))

    assert item.status == "updated"
    assert hook.read_text(encoding="utf-8") != "#!/bin/sh\nexit 0\n"
    assert os.access(hook, os.X_OK)


def test_hook_de_seguranca_sem_permissao_de_execucao_e_corrigido(
    tmp_path: Path,
) -> None:
    cfg = _cfg(tmp_path)
    project.create_structure(cfg)
    hook = cfg.project_path / ".git-hooks" / "pre-commit.secrets"
    hook.chmod(0o644)

    item = _hook(project.create_structure(cfg))

    assert item.status == "updated"
    assert os.access(hook, os.X_OK)


# ===========================================================================
# Mensagem final: updated e merged também são mudanças
# ===========================================================================


@pytest.mark.parametrize(
    ("status", "conta"),
    [("created", 1), ("updated", 1), ("merged", 1), ("skipped", 0), ("drift", 0)],
)
def test_alterados_conta_created_updated_e_merged(
    tmp_path: Path, status: str, conta: int
) -> None:
    itens = [CreatedItem(path=tmp_path / "x", kind="file", status=status)]  # type: ignore[arg-type]
    assert len(upgrade_mod._alterados(itens)) == conta


# ===========================================================================
# Integração: o segundo upgrade não toca nesses arquivos
# ===========================================================================


@pytest.fixture(scope="module")
def projeto_base(tmp_path_factory: pytest.TempPathFactory) -> Path:
    base = tmp_path_factory.mktemp("upgrade-idem")
    r = subprocess.run(
        [
            sys.executable,
            str(_ROOT / "scripts" / "scaffold.py"),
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
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    return base / _NOME


def _upgrade(alvo: Path, monkeypatch: pytest.MonkeyPatch) -> list[CreatedItem]:
    capturado: list[CreatedItem] = []

    def _resumo(results: list[CreatedItem], **_k: object) -> None:
        capturado.extend(results)

    monkeypatch.setattr(upgrade_mod, "print_final_summary", _resumo)
    args = argparse.Namespace(
        target_dir=str(alvo),
        force=False,
        ci=True,
        json_output=False,
        dry_run=False,
        no_log=True,
        log_dir=None,
    )
    assert upgrade_mod.flow_upgrade(args) == 0
    return capturado


def test_segundo_upgrade_nao_reescreve_issue_templates_nem_hook(
    projeto_base: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    alvo = tmp_path / _NOME
    shutil.copytree(projeto_base, alvo, symlinks=True)
    monkeypatch.setattr(project, "run_speckit_init", lambda _cfg: [])

    _upgrade(alvo, monkeypatch)
    pasta = alvo / ".github" / "ISSUE_TEMPLATE"
    backups_antes = sorted(p.name for p in pasta.glob("*.backup"))
    segundo = _upgrade(alvo, monkeypatch)

    alvos = {
        alvo / ".git-hooks" / "pre-commit.secrets",
        pasta / "bug_report.md",
        pasta / "feature_request.md",
        pasta / "improvement.md",
    }
    status = {i.path: i.status for i in segundo if i.path in alvos}
    assert status and set(status.values()) == {"skipped"}, status
    assert sorted(p.name for p in pasta.glob("*.backup")) == backups_antes


def test_primeiro_upgrade_de_projeto_novo_nao_reescreve_issue_templates(
    projeto_base: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    alvo = tmp_path / _NOME
    shutil.copytree(projeto_base, alvo, symlinks=True)
    monkeypatch.setattr(project, "run_speckit_init", lambda _cfg: [])

    _upgrade(alvo, monkeypatch)

    assert list((alvo / ".github" / "ISSUE_TEMPLATE").glob("*.backup")) == []
