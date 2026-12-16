# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_sem_copilot_shared.py
TITULO: O gerador não conhece mais o .copilot-shared (ADR-003, decisão 6, fatia B)
DATA: 16/12/2026 10:40
MODIFICADO: 16/12/2026 10:20
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Fatia A (PR #107): ``.copilot-rules.md`` é sempre a cópia do template. Esta
fatia remove o resto: ``ProjectConfig.shared_dir``, ``links.py``, a pergunta
interativa, o menu "Verificar Links", os alvos do Makefile e os scripts de
``scaffold/setup/``.

Contrato público preservado por compatibilidade (decisão de 16/12/2026):
``--shared-dir``, ``shared_dir`` no ``--config`` e o comando ``check`` ainda
são aceitos, sem efeito, com aviso de obsoleto no stderr (o stdout do
``dry-run --json`` continua JSON puro). Estados antigos com ``paths.shared_dir``
continuam legíveis.
"""

from __future__ import annotations

import dataclasses
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.lib import config as config_mod
from scripts.lib import project
from scripts.lib.config import ProjectConfig

_ROOT = Path(__file__).parent.parent
_SCAFFOLD = [sys.executable, str(_ROOT / "scripts" / "scaffold.py")]


def _run(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.setdefault("GIT_AUTHOR_NAME", "Test User")
    env.setdefault("GIT_AUTHOR_EMAIL", "test@example.com")
    env.setdefault("GIT_COMMITTER_NAME", "Test User")
    env.setdefault("GIT_COMMITTER_EMAIL", "test@example.com")
    return subprocess.run(
        [*_SCAFFOLD, *args], capture_output=True, text=True, env=env, cwd=cwd
    )


def _new_args(tmp_path: Path, name: str) -> list[str]:
    return [
        "--new",
        "--ci",
        "--name",
        name,
        "--domain",
        "programming",
        "--language",
        "python",
        "--target-dir",
        str(tmp_path),
        "--no-github-setup",
    ]


# ---------------------------------------------------------------------------
# Modelo e módulos
# ---------------------------------------------------------------------------


def test_project_config_sem_shared_dir():
    nomes = {f.name for f in dataclasses.fields(ProjectConfig)}
    assert "shared_dir" not in nomes


@pytest.mark.parametrize(
    "nome", ["DEFAULT_SHARED_DIR", "get_default_shared_dir", "SHARED_COPILOT_FILES"]
)
def test_config_sem_simbolos_do_shared(nome):
    assert not hasattr(config_mod, nome)


def test_modulo_links_removido():
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("scripts.lib.links")


# ---------------------------------------------------------------------------
# .scaffold-state.yaml
# ---------------------------------------------------------------------------


def test_estado_gravado_sem_shared_dir(make_project_config):
    cfg = make_project_config("programming", "python")
    cfg.project_path.mkdir(parents=True, exist_ok=True)

    item = project.write_scaffold_state(cfg)

    texto = Path(item.path).read_text(encoding="utf-8")
    assert "shared_dir" not in texto


def test_estado_antigo_com_shared_dir_continua_legivel(tmp_path):
    estado = {
        "project": {"name": "antigo", "domain": "programming", "language": "python"},
        "paths": {
            "target_dir": str(tmp_path),
            "shared_dir": "/qualquer/.copilot-shared",
        },
    }

    cfg = project.config_from_state(estado)

    assert cfg.project_name == "antigo"


# ---------------------------------------------------------------------------
# Interativo
# ---------------------------------------------------------------------------


def test_menu_nao_oferece_verificar_links(monkeypatch):
    from scripts.lib import ui

    capturado: dict = {}

    def _ask(*_args, **kwargs):
        capturado["choices"] = kwargs.get("choices")
        return "4"

    monkeypatch.setattr(ui.Prompt, "ask", _ask)
    ui.show_menu()

    assert "2" not in capturado["choices"]


def test_plugins_sem_ganchos_de_configuracao():
    """Os ganchos só existiam para perguntar o diretório compartilhado."""
    from scripts.lib.ai.base import AIPlugin
    from scripts.lib.ai.plugins.claude import ClaudePlugin
    from scripts.lib.ai.plugins.copilot import CopilotPlugin

    for classe in (AIPlugin, ClaudePlugin, CopilotPlugin):
        assert not hasattr(classe, "collect_config")
        assert not hasattr(classe, "get_config_defaults")


# ---------------------------------------------------------------------------
# CLI: aceita o legado com aviso, sem efeito
# ---------------------------------------------------------------------------


def test_cli_shared_dir_aceito_com_aviso(tmp_path):
    resultado = _run([*_new_args(tmp_path, "com-shared"), "--shared-dir", "/x/y"])

    assert resultado.returncode == 0, resultado.stderr
    assert "--shared-dir" in resultado.stderr
    assert "obsolet" in resultado.stderr.lower()
    regras = tmp_path / "com-shared" / ".copilot-rules.md"
    assert regras.is_file() and not regras.is_symlink()


def test_cli_dry_run_json_com_shared_dir_continua_json_puro(tmp_path):
    resultado = _run(
        [
            "dry-run",
            "--ci",
            "--name",
            "dry-shared",
            "--domain",
            "programming",
            "--language",
            "python",
            "--target-dir",
            str(tmp_path),
            "--shared-dir",
            "/x/y",
            "--json",
        ]
    )

    assert resultado.returncode == 0, resultado.stderr
    dados = json.loads(resultado.stdout)
    assert ".copilot-shared" not in resultado.stdout
    assert dados.get("dry_run") is True
    assert "--shared-dir" in resultado.stderr


def test_cli_check_obsoleto_sai_zero(tmp_path):
    resultado = _run(["check"], cwd=tmp_path)

    assert resultado.returncode == 0
    assert "obsolet" in (resultado.stdout + resultado.stderr).lower()


def test_cli_config_com_shared_dir_ignorado_com_aviso(tmp_path):
    arquivo = tmp_path / "projeto.yaml"
    arquivo.write_text(
        "name: via-config\ndomain: programming\nlanguage: python\n"
        f"target_dir: {tmp_path}\nshared_dir: /x/y\n",
        encoding="utf-8",
    )

    resultado = _run(["--new", "--config", str(arquivo), "--no-github-setup"])

    assert resultado.returncode == 0, resultado.stderr
    aviso = [linha for linha in resultado.stderr.splitlines() if "shared_dir" in linha]
    assert aviso and "obsolet" in aviso[0].lower()


# ---------------------------------------------------------------------------
# Makefile e scaffold/setup
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "alvo",
    [
        "setup-shared-configs:",
        "setup-project-links:",
        "check-project-links:",
        "init-new-project:",
    ],
)
def test_makefile_sem_alvos_do_shared(alvo):
    linhas = (_ROOT / "Makefile").read_text(encoding="utf-8").splitlines()
    assert not [linha for linha in linhas if linha.startswith(alvo)]


def test_makefile_nao_cita_copilot_shared():
    assert ".copilot-shared" not in (_ROOT / "Makefile").read_text(encoding="utf-8")


def test_scaffold_setup_sem_scripts_de_symlink():
    assert not list((_ROOT / "scaffold" / "setup").glob("*.sh"))
