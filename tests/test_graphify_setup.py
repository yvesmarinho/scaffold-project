# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_graphify_setup.py
TITULO: graphify no projeto gerado — seção no CLAUDE.md, extração e item no TODO
DATA: 17/12/2026 14:45
MODIFICADO: 17/12/2026 14:45
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Fase 4, item 6, do plano de conclusão (decisão D6):

- criação: seção ``## graphify`` no ``CLAUDE.md`` e ``graphify update .``;
  graphify ausente ou com falha só gera aviso; ``--ci`` não extrai;
- ``--upgrade``: só a seção, sem extrair;
- enquanto ``graphify-out/graph.json`` não existir, o ``docs/TODO.md`` do
  projeto ganha um item para rodar a extração (uma vez só).
"""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from scripts.lib import graphify_setup as gs
from scripts.lib.config import ProjectConfig

_TODO = """# 📝 TODO — Proj

**Last Updated**: 2026-12-17
**Status**: 🟢 Em andamento

---

## 🟠 Em Progresso

*(nenhum)*

## 🔵 Pendente

- [ ] Configurar estrutura inicial do projeto

## ✅ Concluído

- [x] Scaffold inicial gerado (2026-12-17)
"""


@pytest.fixture
def cfg(tmp_path: Path) -> ProjectConfig:
    config = ProjectConfig(
        project_name="proj",
        project_title="Proj",
        description="d",
        domain="programming",
        language="python",
        github_repo=None,
        target_dir=tmp_path,
        created_at="2026-12-17T15:00:00-03:00",
        ai_assistant="claude",
    )
    (config.project_path / "docs").mkdir(parents=True)
    (config.project_path / "CLAUDE.md").write_text(
        "# CLAUDE.md\n\nRegras do projeto.\n", encoding="utf-8"
    )
    (config.project_path / "docs" / "TODO.md").write_text(_TODO, encoding="utf-8")
    return config


def _claude(cfg: ProjectConfig) -> str:
    return (cfg.project_path / "CLAUDE.md").read_text(encoding="utf-8")


def _todo(cfg: ProjectConfig) -> str:
    return (cfg.project_path / "docs" / "TODO.md").read_text(encoding="utf-8")


def _grafo(cfg: ProjectConfig) -> None:
    out = cfg.project_path / "graphify-out"
    out.mkdir(exist_ok=True)
    (out / "graph.json").write_text("{}", encoding="utf-8")


class ExecutorFalso:
    """Substitui ``subprocess.run``; registra as chamadas."""

    def __init__(
        self, codigo: int = 0, erro: BaseException | None = None, cria: bool = True
    ) -> None:
        self.codigo = codigo
        self.erro = erro
        self.cria = cria
        self.chamadas: list[tuple[Sequence[str], dict[str, Any]]] = []

    def __call__(
        self, cmd: Sequence[str], **kw: Any
    ) -> subprocess.CompletedProcess[str]:
        self.chamadas.append((cmd, kw))
        if self.erro is not None:
            raise self.erro
        if self.cria and self.codigo == 0:
            out = Path(kw["cwd"]) / "graphify-out"
            out.mkdir(exist_ok=True)
            (out / "graph.json").write_text("{}", encoding="utf-8")
        return subprocess.CompletedProcess(cmd, self.codigo, "", "falhou")


def _com_graphify(_nome: str) -> str:
    return "/usr/bin/graphify"


def _sem_graphify(_nome: str) -> None:
    return None


# ===========================================================================
# Seção no CLAUDE.md
# ===========================================================================


def test_secao_acrescentada_preservando_o_conteudo(cfg: ProjectConfig) -> None:
    item = gs.garantir_secao_graphify(cfg)

    texto = _claude(cfg)
    assert item.status == "updated"
    assert texto.startswith("# CLAUDE.md\n\nRegras do projeto.\n")
    assert "\n## graphify\n" in texto
    assert "graphify update ." in texto


def test_secao_nao_duplica(cfg: ProjectConfig) -> None:
    gs.garantir_secao_graphify(cfg)
    antes = _claude(cfg)

    item = gs.garantir_secao_graphify(cfg)

    assert item.status == "skipped"
    assert _claude(cfg) == antes


def test_secao_existente_escrita_a_mao_e_respeitada(cfg: ProjectConfig) -> None:
    (cfg.project_path / "CLAUDE.md").write_text(
        "# CLAUDE.md\n\n## graphify\n\nMinhas regras.\n", encoding="utf-8"
    )
    assert gs.garantir_secao_graphify(cfg).status == "skipped"
    assert "Minhas regras." in _claude(cfg)


def test_sem_claude_md_nada_e_criado(cfg: ProjectConfig) -> None:
    (cfg.project_path / "CLAUDE.md").unlink()

    item = gs.garantir_secao_graphify(cfg)

    assert item.status == "skipped"
    assert not (cfg.project_path / "CLAUDE.md").exists()


def test_claude_md_ilegivel_vira_aviso(
    cfg: ProjectConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _falha(*_a: object, **_k: object) -> str:
        raise PermissionError("sem permissão")

    monkeypatch.setattr(Path, "read_text", _falha)
    assert gs.garantir_secao_graphify(cfg).status == "warning"


# ===========================================================================
# Extração
# ===========================================================================


def test_extracao_roda_graphify_update_na_pasta_do_projeto(cfg: ProjectConfig) -> None:
    executor = ExecutorFalso()

    item = gs.extrair_grafo(cfg, executar=executor, localizar=_com_graphify)

    assert item.status == "created"
    ((cmd, kw),) = executor.chamadas
    assert list(cmd)[1:] == ["update", "."]
    assert Path(kw["cwd"]) == cfg.project_path
    assert kw["timeout"] > 0
    assert kw.get("check", False) is False


def test_graphify_ausente_so_avisa(cfg: ProjectConfig) -> None:
    executor = ExecutorFalso()

    item = gs.extrair_grafo(cfg, executar=executor, localizar=_sem_graphify)

    assert item.status == "warning"
    assert "graphify" in item.message
    assert executor.chamadas == []


@pytest.mark.parametrize(
    "executor",
    [
        ExecutorFalso(codigo=1),
        ExecutorFalso(erro=subprocess.TimeoutExpired("graphify", 300)),
        ExecutorFalso(erro=OSError("exec format error")),
    ],
    ids=["saida-1", "timeout", "oserror"],
)
def test_falha_da_extracao_so_avisa(
    cfg: ProjectConfig, executor: ExecutorFalso
) -> None:
    item = gs.extrair_grafo(cfg, executar=executor, localizar=_com_graphify)
    assert item.status == "warning"


# ===========================================================================
# Item no docs/TODO.md
# ===========================================================================


def test_todo_ganha_o_item_na_secao_pendente(cfg: ProjectConfig) -> None:
    item = gs.registrar_todo_graphify(cfg)

    texto = _todo(cfg)
    assert item.status == "updated"
    pendente = texto.index("## 🔵 Pendente")
    concluido = texto.index("## ✅ Concluído")
    posicao = texto.index("graphify update .")
    assert pendente < posicao < concluido
    assert "- [ ] Configurar estrutura inicial do projeto" in texto  # preservado
    assert "- [x] Scaffold inicial gerado" in texto


def test_todo_nao_duplica_o_item(cfg: ProjectConfig) -> None:
    gs.registrar_todo_graphify(cfg)
    antes = _todo(cfg)

    assert gs.registrar_todo_graphify(cfg).status == "skipped"
    assert _todo(cfg) == antes


def test_todo_com_grafo_existente_nao_ganha_item(cfg: ProjectConfig) -> None:
    _grafo(cfg)
    assert gs.registrar_todo_graphify(cfg).status == "skipped"
    assert _todo(cfg) == _TODO


def test_todo_sem_secao_pendente_ganha_a_secao_no_fim(cfg: ProjectConfig) -> None:
    (cfg.project_path / "docs" / "TODO.md").write_text(
        "# TODO\n\n- [x] feito\n", encoding="utf-8"
    )

    gs.registrar_todo_graphify(cfg)

    texto = _todo(cfg)
    assert texto.startswith("# TODO\n\n- [x] feito\n")
    assert "## 🔵 Pendente" in texto and "graphify update ." in texto


def test_todo_ausente_vira_aviso_sem_criar_arquivo(cfg: ProjectConfig) -> None:
    (cfg.project_path / "docs" / "TODO.md").unlink()

    item = gs.registrar_todo_graphify(cfg)

    assert item.status == "warning"
    assert not (cfg.project_path / "docs" / "TODO.md").exists()


# ===========================================================================
# Orquestração: criação e upgrade
# ===========================================================================


def test_criacao_extrai_e_nao_precisa_do_item_no_todo(cfg: ProjectConfig) -> None:
    executor = ExecutorFalso()

    itens = gs.preparar_graphify(
        cfg, extrair=True, executar=executor, localizar=_com_graphify
    )

    assert [i.status for i in itens] == ["updated", "created", "skipped"]
    assert "## graphify" in _claude(cfg)
    assert _todo(cfg) == _TODO


def test_criacao_sem_graphify_deixa_o_item_no_todo(cfg: ProjectConfig) -> None:
    itens = gs.preparar_graphify(
        cfg, extrair=True, executar=ExecutorFalso(), localizar=_sem_graphify
    )

    assert [i.status for i in itens] == ["updated", "warning", "updated"]
    assert "graphify update ." in _todo(cfg)


def test_ci_e_upgrade_nao_extraem(cfg: ProjectConfig) -> None:
    executor = ExecutorFalso()

    itens = gs.preparar_graphify(
        cfg, extrair=False, executar=executor, localizar=_com_graphify
    )

    assert executor.chamadas == []
    assert [i.status for i in itens] == ["updated", "updated"]
    assert "graphify update ." in _todo(cfg)


def test_segunda_passada_nao_muda_nada(cfg: ProjectConfig) -> None:
    gs.preparar_graphify(cfg, extrair=False)
    claude, todo = _claude(cfg), _todo(cfg)

    itens = gs.preparar_graphify(cfg, extrair=False)

    assert {i.status for i in itens} == {"skipped"}
    assert (_claude(cfg), _todo(cfg)) == (claude, todo)
