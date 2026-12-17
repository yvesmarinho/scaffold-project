# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_upgrade_aviso_core.py
TITULO: --upgrade avisa quando o core da sessão está atrasado (sem instalar)
DATA: 17/12/2026 12:46
MODIFICADO: 17/12/2026 12:44
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Fase 4, item 4, do plano de conclusão (decisão D5): o ``--upgrade`` mostra uma
linha de aviso quando o core instalado está atrasado ou divergente em relação
a ``scaffold/core-version``. Nunca instala, nunca clona e não usa a rede (só
as tags do clone local). Em máquina sem o core (CI), fica em silêncio.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from scripts.lib import project
from scripts.lib.core_update.application import DiagnosticarCore
from scripts.lib.core_update.aviso import aviso_core, aviso_core_da_maquina
from scripts.lib.core_update.domain import RegistroInvalidoError, VersaoCore
from scripts.lib.flows import upgrade as upgrade_mod

C_ANTIGO = "a" * 40
C_NOVO = "b" * 40
C_OUTRO = "c" * 40
V = VersaoCore("v0.5.0")


@dataclass
class RepoFalso:
    caminho: Path = Path("/tmp/clone")
    presente: bool = True
    tags: dict[str, str] = field(default_factory=lambda: {"v0.5.0": C_NOVO})
    ancestrais: set[tuple[str, str]] = field(default_factory=set)
    chamadas: list[str] = field(default_factory=list)

    def existe(self) -> bool:
        return self.presente

    def clonar(self) -> None:
        self.chamadas.append("clonar")

    def buscar_tags(self) -> None:
        self.chamadas.append("buscar_tags")

    def commit_da_tag(self, tag: str) -> str | None:
        return self.tags.get(tag)

    def tem_segredo(self) -> bool:
        return True

    def trocar_para(self, tag: str) -> None:
        self.chamadas.append(f"trocar_para:{tag}")

    def e_ancestral(self, a: str, b: str) -> bool | None:
        return (a, b) in self.ancestrais


@dataclass
class RegistroFalso:
    commit: str | None = C_NOVO
    invalido: bool = False

    def commit_instalado(self) -> str | None:
        if self.invalido:
            raise RegistroInvalidoError("instalacao.json ilegível")
        return self.commit


# ===========================================================================
# Diagnóstico sem rede
# ===========================================================================


def test_diagnostico_sem_busca_nao_chama_fetch() -> None:
    repo = RepoFalso()
    DiagnosticarCore(repo, RegistroFalso()).executar(V, buscar=False)
    assert "buscar_tags" not in repo.chamadas


def test_diagnostico_padrao_continua_buscando() -> None:
    repo = RepoFalso()
    DiagnosticarCore(repo, RegistroFalso()).executar(V)
    assert "buscar_tags" in repo.chamadas


# ===========================================================================
# aviso_core
# ===========================================================================


def test_em_dia_nao_avisa() -> None:
    repo = RepoFalso()
    assert aviso_core(V, repo, RegistroFalso(C_NOVO)) is None
    assert repo.chamadas == []


def test_atrasado_avisa_em_uma_linha() -> None:
    repo = RepoFalso(ancestrais={(C_ANTIGO, C_NOVO)})

    aviso = aviso_core(V, repo, RegistroFalso(C_ANTIGO))

    assert aviso is not None
    assert "\n" not in aviso
    assert "atrasado" in aviso
    assert "v0.5.0" in aviso
    assert "make update-core" in aviso
    assert repo.chamadas == []  # nada instalado, clonado nem buscado


def test_divergente_avisa() -> None:
    aviso = aviso_core(V, RepoFalso(), RegistroFalso(C_OUTRO))
    assert aviso is not None and "divergente" in aviso


def test_tag_fixada_fora_do_clone_local_avisa() -> None:
    """O pin foi atualizado e o clone ainda não tem a tag: está atrasado."""
    repo = RepoFalso(tags={})

    aviso = aviso_core(V, repo, RegistroFalso(C_ANTIGO))

    assert aviso is not None
    assert "v0.5.0" in aviso and "make update-core" in aviso


def test_a_frente_nao_avisa() -> None:
    repo = RepoFalso(ancestrais={(C_NOVO, C_OUTRO)})
    assert aviso_core(V, repo, RegistroFalso(C_OUTRO)) is None


@pytest.mark.parametrize(
    ("repo", "registro"),
    [
        (RepoFalso(presente=False), RegistroFalso(C_ANTIGO)),  # sem clone (CI)
        (RepoFalso(), RegistroFalso(None)),  # core não instalado
        (RepoFalso(), RegistroFalso(invalido=True)),  # registro ilegível
    ],
)
def test_maquina_sem_core_fica_em_silencio(
    repo: RepoFalso, registro: RegistroFalso
) -> None:
    assert aviso_core(V, repo, registro) is None


def test_da_maquina_com_core_version_inexistente_fica_em_silencio(
    tmp_path: Path,
) -> None:
    assert aviso_core_da_maquina(tmp_path / "nao-existe", {}, tmp_path) is None


def test_da_maquina_com_core_version_invalido_fica_em_silencio(tmp_path: Path) -> None:
    arquivo = tmp_path / "core-version"
    arquivo.write_text("isto não é tag\n", encoding="utf-8")
    assert aviso_core_da_maquina(arquivo, {}, tmp_path) is None


def test_da_maquina_sem_clone_fica_em_silencio(tmp_path: Path) -> None:
    arquivo = tmp_path / "core-version"
    arquivo.write_text("v0.5.0\n", encoding="utf-8")
    env = {
        "OCS_CORE_CLONE_DIR": str(tmp_path / "sem-clone"),
        "XDG_STATE_HOME": str(tmp_path / "state"),
    }
    assert aviso_core_da_maquina(arquivo, env, tmp_path) is None


# ===========================================================================
# Integração com o --upgrade
# ===========================================================================


def _args(alvo: Path, **kw: object) -> argparse.Namespace:
    base: dict[str, object] = {
        "target_dir": str(alvo),
        "force": False,
        "json_output": False,
        "ci": True,
        "no_log": True,
        "log_dir": None,
        "dry_run": False,
        "ai_assistant": None,
    }
    base.update(kw)
    return argparse.Namespace(**base)


@pytest.fixture
def proj(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Projeto mínimo com state; os passos do upgrade não importam aqui."""
    from scripts.lib.config import ProjectConfig

    cfg = ProjectConfig(
        project_name="proj",
        project_title="Proj",
        description="d",
        domain="programming",
        language="python",
        github_repo=None,
        target_dir=tmp_path,
        created_at="2026-12-17T12:46:00-03:00",
        ai_assistant="none",
    )
    cfg.project_path.mkdir()
    project.write_scaffold_state(cfg, profiles_applied=[])
    monkeypatch.setattr(project, "run_speckit_init", lambda _cfg: [])
    return cfg.project_path


def test_upgrade_mostra_o_aviso_do_core(
    proj: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        upgrade_mod, "aviso_core_da_maquina", lambda *_a: "⚠️ Core da sessão atrasado"
    )

    upgrade_mod.flow_upgrade(_args(proj))

    assert "⚠️ Core da sessão atrasado" in capsys.readouterr().out


def test_upgrade_sem_aviso_nao_mostra_nada_do_core(
    proj: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(upgrade_mod, "aviso_core_da_maquina", lambda *_a: None)

    upgrade_mod.flow_upgrade(_args(proj))

    assert "Core da sessão" not in capsys.readouterr().out


def test_upgrade_json_leva_o_aviso_num_campo(
    proj: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        upgrade_mod, "aviso_core_da_maquina", lambda *_a: "⚠️ Core da sessão atrasado"
    )

    upgrade_mod.flow_upgrade(_args(proj, json_output=True))

    saida = json.loads(capsys.readouterr().out)
    assert saida["aviso_core"] == "⚠️ Core da sessão atrasado"
