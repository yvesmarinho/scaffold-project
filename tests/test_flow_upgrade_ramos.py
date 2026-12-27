# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_flow_upgrade_ramos.py
TITULO: flow_upgrade — divergência de path, --force com drift e resumo final
DATA: 16/12/2026 15:53
MODIFICADO: 27/12/2026 15:43
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Fase 2, passo 4, do plano de conclusão: ramos do ``flow_upgrade`` que os
testes existentes não exercitavam (prompt de divergência de path, ``--force``
com drift, erros e drift no resumo final, JSON com drift).

O projeto de base é gerado de verdade uma vez (``--new --ci``) e copiado para
cada teste; o instalador do SpecKit é trocado por um stub (tem testes
próprios) e drift/erro são injetados pelo ``copy_speckit``.

Bug de 16/12/2026: sem terminal interativo (stdin fechado) e sem ``--ci``, o
prompt de divergência quebrava com traceback de ``EOFError``; agora cancela
com mensagem que sugere ``--ci``.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from scripts.lib import project
from scripts.lib.config import CreatedItem
from scripts.lib.flows import upgrade as upgrade_mod

_ROOT = Path(__file__).parent.parent
_NOME = "proj-ramos"


@pytest.fixture(scope="module")
def projeto_base(tmp_path_factory: pytest.TempPathFactory) -> Path:
    base = tmp_path_factory.mktemp("upgrade-ramos")
    env = os.environ.copy()
    env.setdefault("GIT_AUTHOR_NAME", "Test User")
    env.setdefault("GIT_AUTHOR_EMAIL", "test@example.com")
    env.setdefault("GIT_COMMITTER_NAME", "Test User")
    env.setdefault("GIT_COMMITTER_EMAIL", "test@example.com")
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
        env=env,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    return base / _NOME


@pytest.fixture
def proj(projeto_base: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    destino = tmp_path / _NOME
    shutil.copytree(projeto_base, destino, symlinks=True)
    monkeypatch.setattr(project, "run_speckit_init", lambda _cfg: [])
    return destino


def _args(alvo: Path, **kw: object) -> argparse.Namespace:
    base = {
        "target_dir": str(alvo),
        "force": False,
        "json_output": False,
        "ci": True,
        "no_log": True,
        "log_dir": None,
        "dry_run": False,
    }
    base.update(kw)
    return argparse.Namespace(**base)


def _state(alvo: Path) -> dict:
    return yaml.safe_load((alvo / ".scaffold-state.yaml").read_text("utf-8"))


def _com_path_salvo(alvo: Path, outro: str) -> None:
    state = _state(alvo)
    state["paths"]["target_dir"] = outro
    (alvo / ".scaffold-state.yaml").write_text(
        yaml.dump(state, allow_unicode=True), encoding="utf-8"
    )


def _itens(alvo: Path, status: str, n: int) -> list[CreatedItem]:
    return [
        CreatedItem(path=alvo / f"arquivo-{i}.md", kind="file", status=status)
        for i in range(n)
    ]


# ---------------------------------------------------------------------------
# Divergência de path (prompt interativo)
# ---------------------------------------------------------------------------


def _pergunta(monkeypatch: pytest.MonkeyPatch, resposta: object) -> None:
    def _ask(*_a: object, **_k: object) -> str:
        if isinstance(resposta, BaseException):
            raise resposta
        return str(resposta)

    monkeypatch.setattr("rich.prompt.Prompt.ask", _ask)


def test_divergencia_opcao_1_atualiza_o_state(
    proj: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _com_path_salvo(proj, "/caminho/antigo")
    _pergunta(monkeypatch, "1")
    state = upgrade_mod._validate_and_fix_paths(_state(proj), proj, False, False)
    assert state is not None
    assert _state(proj)["paths"]["target_dir"] == str(proj.parent.resolve())


def test_divergencia_opcao_2_cancela_sem_gravar(
    proj: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _com_path_salvo(proj, "/caminho/antigo")
    _pergunta(monkeypatch, "2")
    assert upgrade_mod.flow_upgrade(_args(proj, ci=False)) == 1
    assert _state(proj)["paths"]["target_dir"] == "/caminho/antigo"


@pytest.mark.parametrize("erro", [EOFError(), KeyboardInterrupt()])
def test_divergencia_sem_terminal_cancela_e_sugere_ci(
    proj: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    erro: BaseException,
) -> None:
    _com_path_salvo(proj, "/caminho/antigo")
    _pergunta(monkeypatch, erro)
    assert upgrade_mod.flow_upgrade(_args(proj, ci=False)) == 1
    assert "--ci" in capsys.readouterr().out
    assert _state(proj)["paths"]["target_dir"] == "/caminho/antigo"


def _assert_so_sugere_comandos_validos(saida: str) -> None:
    """Estes comandos saem com erro desde o ADR-006 e não podem ser sugeridos."""
    for obsoleto in ("--check-templates", "--diff-template", "--merge-template"):
        assert obsoleto not in saida


# ---------------------------------------------------------------------------
# Entrada inválida
# ---------------------------------------------------------------------------


def test_sem_state_em_json_devolve_erro_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert upgrade_mod.flow_upgrade(_args(tmp_path, json_output=True)) == 1
    assert "scaffold-state.yaml" in json.loads(capsys.readouterr().out)["error"]


# ---------------------------------------------------------------------------
# --force com drift
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("n_drift", [3, 12])
def test_force_com_drift_avisa_e_espera_antes_de_sobrescrever(
    proj: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    n_drift: int,
) -> None:
    chamadas: list[bool] = []

    def _copy(_cfg: object, force: bool = False) -> list[CreatedItem]:
        chamadas.append(force)
        return _itens(proj, "drift" if not force else "updated", n_drift)

    esperas: list[float] = []
    monkeypatch.setattr(project, "copy_speckit", _copy)
    monkeypatch.setattr("time.sleep", esperas.append)

    assert upgrade_mod.flow_upgrade(_args(proj, force=True)) == 0
    saida = capsys.readouterr().out
    assert chamadas == [False, True]  # detecta sem force, depois aplica
    assert esperas == [3]
    assert "DRIFT DETECTADO EM ARQUIVOS DO TEMPLATE" in saida
    assert ("e mais 2 arquivo(s)" in saida) is (n_drift > 10)
    _assert_so_sugere_comandos_validos(saida)


def test_force_sem_drift_nao_espera(
    proj: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    esperas: list[float] = []
    monkeypatch.setattr(project, "copy_speckit", lambda _c, force=False: [])
    monkeypatch.setattr("time.sleep", esperas.append)
    assert upgrade_mod.flow_upgrade(_args(proj, force=True)) == 0
    assert esperas == []


# ---------------------------------------------------------------------------
# Resumo final
# ---------------------------------------------------------------------------


def test_erro_em_um_passo_faz_o_upgrade_sair_1(
    proj: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        project, "copy_speckit", lambda _c, force=False: _itens(proj, "error", 1)
    )
    assert upgrade_mod.flow_upgrade(_args(proj)) == 1
    assert "1 erro(s) durante o upgrade" in capsys.readouterr().out


@pytest.mark.parametrize("n_drift", [2, 17])
def test_drift_sem_force_lista_e_orienta(
    proj: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    n_drift: int,
) -> None:
    monkeypatch.setattr(
        project, "copy_speckit", lambda _c, force=False: _itens(proj, "drift", n_drift)
    )
    assert upgrade_mod.flow_upgrade(_args(proj)) == 0
    saida = capsys.readouterr().out
    assert f"DRIFT DETECTADO: {n_drift} arquivo(s)" in saida
    assert "arquivo-0.md" in saida
    assert ("e mais 2 arquivo(s)" in saida) is (n_drift > 15)
    assert "NÃO foram modificados" in saida
    assert "--upgrade --force" in saida
    _assert_so_sugere_comandos_validos(saida)


def test_json_com_drift_e_erro(
    proj: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        project,
        "copy_speckit",
        lambda _c, force=False: _itens(proj, "drift", 2) + _itens(proj, "error", 1),
    )
    assert upgrade_mod.flow_upgrade(_args(proj, json_output=True)) == 1
    saida = json.loads(capsys.readouterr().out)
    assert saida["upgrade"] is True
    assert saida["drift"] == 2 and saida["errors"] == 1
    assert len(saida["drift_files"]) == 2


def test_segundo_upgrade_diz_que_esta_atualizado(
    proj: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert upgrade_mod.flow_upgrade(_args(proj)) == 0
    capsys.readouterr()
    assert upgrade_mod.flow_upgrade(_args(proj)) == 0
    assert "já está atualizado" in capsys.readouterr().out
