# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_ruff_projetos_gerados.py
TITULO: Projetos gerados usam ruff (format, lint e imports), sem black/isort/flake8
DATA: 15/12/2026 12:20
MODIFICADO: 15/12/2026 12:07
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Decisão do usuário (15/12/2026): "alterar tudo para ruff". O scaffold-project
trocou o black pelo `ruff format` (PR #101); os projetos que ele gera passam a
sair com a mesma configuração, para o editor e o pre-commit/CI não divergirem
(achado 1 do /code-review de 15/12/2026).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "scripts"))

from lib import templates, vscode  # noqa: E402

_PROIBIDAS = ("ms-python.black-formatter", "ms-python.flake8", "ms-python.isort")
_DOMINIOS = ("programming", "infrastructure", "analysis")


def _json(caminho: Path) -> dict:
    return json.loads(caminho.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# .vscode/settings.json e extensions.json gerados
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("dominio", _DOMINIOS)
def test_settings_python_formata_com_ruff(make_project_config, dominio: str) -> None:
    cfg = make_project_config(dominio, "python")
    vscode.generate_settings(cfg)
    settings = _json(cfg.project_path / ".vscode" / "settings.json")

    bloco = settings.get("[python]", {})
    assert bloco.get("editor.defaultFormatter") == "charliermarsh.ruff"
    acoes = bloco.get("editor.codeActionsOnSave", {})
    assert acoes.get("source.fixAll.ruff") == "explicit"
    assert acoes.get("source.organizeImports.ruff") == "explicit"


@pytest.mark.parametrize("dominio", _DOMINIOS)
def test_settings_python_sem_black_isort_flake8(
    make_project_config, dominio: str
) -> None:
    cfg = make_project_config(dominio, "python")
    vscode.generate_settings(cfg)
    texto = (cfg.project_path / ".vscode" / "settings.json").read_text(encoding="utf-8")
    for termo in ("black", "isort", "flake8", "python.linting."):
        assert termo not in texto, termo


def test_settings_python_formatter_nao_vaza_para_outras_linguagens(
    make_project_config,
) -> None:
    """O ruff só formata Python: o formatter fica no bloco `[python]`."""
    cfg = make_project_config("programming", "python")
    vscode.generate_settings(cfg)
    settings = _json(cfg.project_path / ".vscode" / "settings.json")
    assert settings.get("editor.defaultFormatter") != "charliermarsh.ruff"


@pytest.mark.parametrize("dominio", _DOMINIOS)
def test_extensions_python_recomenda_ruff(make_project_config, dominio: str) -> None:
    cfg = make_project_config(dominio, "python")
    vscode.generate_extensions(cfg)
    recomendadas = _json(cfg.project_path / ".vscode" / "extensions.json")[
        "recommendations"
    ]
    assert "charliermarsh.ruff" in recomendadas
    assert not [e for e in recomendadas if e in _PROIBIDAS]


def test_typescript_mantem_prettier(make_project_config) -> None:
    cfg = make_project_config("programming", "typescript")
    vscode.generate_settings(cfg)
    settings = _json(cfg.project_path / ".vscode" / "settings.json")
    assert settings["editor.defaultFormatter"] == "esbenp.prettier-vscode"


# ---------------------------------------------------------------------------
# Regras do Copilot geradas e templates distribuídos
# ---------------------------------------------------------------------------


def test_convencoes_python_so_citam_ruff() -> None:
    texto = templates._LANGUAGE_CONVENTIONS["python"]
    for termo in ("black", "isort", "flake8"):
        assert termo not in texto, termo
    assert "ruff format" in texto
    assert "ruff check" in texto


def test_regra_p0_de_imports_cita_so_ruff() -> None:
    assert "isort" not in templates._DOMAIN_P0_RULES["programming"]


def test_dependabot_pip_sem_black() -> None:
    tmpl = _ROOT / "scaffold/templates/base/github/dependabot-pip.yml.tmpl"
    texto = tmpl.read_text(encoding="utf-8")
    assert '"black"' not in texto
    assert '"ruff"' in texto


def test_mcp_questions_formatador_ruff() -> None:
    dados = yaml.safe_load(
        (_ROOT / "scaffold/templates/docs/mcp-questions-template.yaml").read_text(
            encoding="utf-8"
        )
    )
    texto = json.dumps(dados, ensure_ascii=False)
    assert '"black"' not in texto


@pytest.mark.parametrize(
    "relativo",
    [
        "scaffold/templates/base-configs/common/CONTRIBUTING.md",
        "scaffold/templates/skills/devops-infrastructure/SKILL.md",
        "scaffold/templates/speckit/agents/objetivo-init.agent.md",
    ],
)
def test_docs_distribuidos_sem_black(relativo: str) -> None:
    texto = (_ROOT / relativo).read_text(encoding="utf-8")
    assert "black" not in texto.lower()


def test_skill_programming_sem_isort_profile_black() -> None:
    texto = (_ROOT / "scaffold/templates/skills/devops-programming/SKILL.md").read_text(
        encoding="utf-8"
    )
    assert "isort profile" not in texto
    assert "black default" not in texto
