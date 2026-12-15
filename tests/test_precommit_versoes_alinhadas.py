# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_precommit_versoes_alinhadas.py
TITULO: Hooks de lint do pre-commit rodam a versão do uv.lock (via `uv run`)
DATA: 24/11/2026 13:24
MODIFICADO: 15/12/2026 11:57
VERSÃO: 3.0.0
DEPEND: pytest, pyyaml
STATUS: DEV

Histórico:
- 1.0.0 (24/11/2026 13:40): exigia `rev` do hook == versão do uv.lock (PR #59).
  Efeito colateral: todo PR do Dependabot que subisse ruff/black/bandit no
  uv.lock ficava bloqueado até alguém editar o .pre-commit-config.yaml à mão.
- 2.0.0 (24/11/2026 14:10): elimina a duplicação em vez de vigiá-la — ruff,
  black e bandit viram hooks `repo: local` executados por `uv run`, então a
  única fonte da versão é o uv.lock (mesma do CI).
- 3.0.0 (15/12/2026 11:57): o black sai; o formatador é o `ruff format` no
  editor, no pre-commit (hook `ruff-format`), no CI e no `make format`.
  Markdown fica fora do `ruff format` (exemplos de código em docs).
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parent.parent
_FERRAMENTAS = ("ruff", "bandit")
_REPOS_REMOTOS = (
    "https://github.com/astral-sh/ruff-pre-commit",
    "https://github.com/psf/black",
    "https://github.com/pycqa/bandit",
)


def _config() -> dict:
    return yaml.safe_load(
        (_ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    )


def _hooks_locais() -> dict[str, dict]:
    return {
        hook["id"]: hook
        for repo in _config()["repos"]
        if repo.get("repo") == "local"
        for hook in repo["hooks"]
    }


def test_sem_repos_remotos_com_versao_propria() -> None:
    repos = {r.get("repo") for r in _config()["repos"]}
    assert not repos & set(_REPOS_REMOTOS), (
        "ruff/black/bandit não devem fixar versão própria no pre-commit — use hook local "
        "com `uv run` (versão vem do uv.lock)"
    )


@pytest.mark.parametrize("ferramenta", _FERRAMENTAS)
def test_hook_local_roda_via_uv(ferramenta: str) -> None:
    hook = _hooks_locais().get(ferramenta)
    assert hook is not None, f"hook local '{ferramenta}' ausente"
    assert hook["language"] == "system"
    partes = hook["entry"].split()
    # "uv run [--extra X] <ferramenta> ..." — versão vem do uv.lock
    assert partes[:2] == ["uv", "run"] and ferramenta in partes, hook["entry"]
    assert "python" in hook.get("types", []), "hook deve rodar só em arquivos Python"


def test_ferramentas_declaradas_no_pyproject() -> None:
    """`uv run <ferramenta>` precisa que ela esteja nas dependências do projeto."""
    import tomllib

    pyproject = tomllib.loads((_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    extras = pyproject["project"].get("optional-dependencies", {})
    declaradas = " ".join(dep for grupo in extras.values() for dep in grupo)
    for ferramenta in _FERRAMENTAS:
        assert ferramenta in declaradas, (
            f"{ferramenta} fora de [project.optional-dependencies]"
        )


# ---------------------------------------------------------------------------
# Formatador único: ruff format (black removido em 15/12/2026)
# ---------------------------------------------------------------------------


def _pyproject() -> dict:
    import tomllib

    return tomllib.loads((_ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_hook_ruff_format_via_uv() -> None:
    hook = _hooks_locais().get("ruff-format")
    assert hook is not None, "hook local 'ruff-format' ausente"
    assert hook["entry"].split()[:4] == ["uv", "run", "ruff", "format"], hook["entry"]
    assert "python" in hook.get("types", [])


def test_black_fora_do_precommit() -> None:
    entradas = " ".join(h.get("entry", "") for h in _hooks_locais().values())
    assert "black" not in _hooks_locais()
    assert "black" not in entradas.split()


def test_black_fora_do_pyproject() -> None:
    pyproject = _pyproject()
    assert "black" not in pyproject.get("tool", {}), "[tool.black] deve sair"
    extras = pyproject["project"].get("optional-dependencies", {})
    deps = [d for grupo in extras.values() for d in grupo]
    assert not [d for d in deps if d.split(">")[0].split("=")[0].strip() == "black"]


def test_ruff_format_ignora_markdown() -> None:
    excluidos = _pyproject()["tool"]["ruff"].get("format", {}).get("exclude", [])
    assert "*.md" in excluidos


def test_ci_verifica_formato_com_ruff() -> None:
    ci = (_ROOT / ".github" / "workflows" / "ci-template.yml").read_text(
        encoding="utf-8"
    )
    assert "ruff format --check" in ci


def test_make_format_usa_ruff() -> None:
    """Valida o comando efetivo: o Makefile tem dois alvos `format` (o último vale)."""
    import shutil
    import subprocess

    make = shutil.which("make")
    if make is None:
        pytest.skip("make ausente")
    saida = subprocess.run(
        [make, "-n", "format"], cwd=_ROOT, capture_output=True, text=True, check=True
    ).stdout
    assert "ruff format" in saida
    assert "black" not in saida


def test_editor_formata_com_ruff() -> None:
    import json

    settings = json.loads(
        (_ROOT / ".vscode" / "settings.json").read_text(encoding="utf-8")
    )
    assert settings["[python]"]["editor.defaultFormatter"] == "charliermarsh.ruff"
    assert not [k for k in settings if k.startswith(("python.linting.", "isort."))]
    recomendadas = json.loads(
        (_ROOT / ".vscode" / "extensions.json").read_text(encoding="utf-8")
    )["recommendations"]
    assert "ms-python.black-formatter" not in recomendadas
    assert "ms-python.isort" not in recomendadas
