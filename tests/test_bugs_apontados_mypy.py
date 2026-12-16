"""
Testes de regressão — bugs reais encontrados pelo mypy (PR #69).

1. ``IssueTemplateMerger._merge_markdown``: template sem frontmatter (ou com
   frontmatter inválido / não-mapeamento) e arquivo existente com frontmatter
   → ``_deep_merge(None, ...)`` levantava ``TypeError``.
2. ``scripts/manage.py`` (coroutine sem ``await``): o arquivo foi removido em
   16/12/2026 (fase 1 do plano de conclusão), junto com o teste.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from scripts.lib.issue_template_merge import IssueTemplateMerger

_EXISTENTE_COM_FM = """---
name: Bug
labels: [bug, meu-label]
---
## Descrição
Texto customizado pelo usuário.
"""


def _issue_file(tmp_path: Path, content: str) -> Path:
    path = tmp_path / ".github" / "ISSUE_TEMPLATE" / "bug_report.md"
    path.parent.mkdir(parents=True)
    path.write_text(content, encoding="utf-8")
    return path


def _frontmatter(text: str) -> dict:
    assert text.startswith("---\n"), text[:80]
    return yaml.safe_load(text.split("---\n")[1])


@pytest.mark.parametrize(
    "template",
    [
        "## Descrição\nSem frontmatter nenhum.\n",
        "---\nname: [quebrado\n---\n## Descrição\n",  # YAML inválido
        "---\n- lista\n- nao-mapeamento\n---\n## Descrição\n",  # não é dict
        "---\nso-texto\n---\n## Descrição\n",  # escalar
    ],
)
def test_template_sem_frontmatter_valido_preserva_o_do_usuario(tmp_path, template):
    path = _issue_file(tmp_path, _EXISTENTE_COM_FM)

    item = IssueTemplateMerger().merge(path, template, interactive=False)

    assert item.status != "error", item.message
    fm = _frontmatter(path.read_text(encoding="utf-8"))
    assert fm["name"] == "Bug"
    assert fm["labels"] == ["bug", "meu-label"]


def test_existente_com_frontmatter_nao_mapeamento_nao_quebra(tmp_path):
    path = _issue_file(tmp_path, "---\n- a\n- b\n---\n## Corpo\n")
    template = "---\nname: Bug\nlabels: [bug]\n---\n## Corpo\n"

    item = IssueTemplateMerger().merge(path, template, interactive=False)

    assert item.status != "error", item.message
    assert _frontmatter(path.read_text(encoding="utf-8"))["name"] == "Bug"


def test_merge_normal_user_wins_continua_funcionando(tmp_path):
    path = _issue_file(tmp_path, _EXISTENTE_COM_FM)
    template = (
        "---\nname: Bug Report\nlabels: [bug]\nassignees: []\n---\n## Descrição\n"
    )

    item = IssueTemplateMerger().merge(path, template, interactive=False)

    assert item.status != "error", item.message
    fm = _frontmatter(path.read_text(encoding="utf-8"))
    assert fm["name"] == "Bug"  # usuário vence
    assert "assignees" in fm  # chave nova do template entra
