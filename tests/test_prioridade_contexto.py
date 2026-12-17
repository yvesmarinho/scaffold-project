# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_prioridade_contexto.py
TITULO: Prioridade e contexto do projeto (Fase 4, item 7; questionário D1–D3)
DATA: 17/12/2026 14:59
MODIFICADO: 17/12/2026 14:59
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Decisões de 17/12/2026 (QUESTIONARIO-FASE4-REGISTRO-OBSIDIAN-2026-12-17.md):

- D1: a criação pergunta a prioridade (``alta``/``media``/``baixa``, padrão
  ``media``); ``--prioridade`` no modo não interativo; gravada no
  ``.scaffold-state.yaml``. O ``objetivo-init`` também pergunta e grava o
  campo no YAML, só como informação.
- D2: a criação pergunta o contexto (``pessoal`` ou ``cliente:<nome>``,
  padrão ``pessoal``), validado como no core ``ocs``; ``--contexto``.
- Projetos antigos sem os campos no state não ganham valores inventados.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from scripts.lib import project, ui
from scripts.lib.config import (
    PADRAO_CONTEXTO,
    PADRAO_PRIORIDADE,
    VALID_PRIORIDADES,
    ProjectConfig,
    validar_contexto,
    validar_prioridade,
)
from scripts.lib.objetivo_validator import ObjetivoValidator
from scripts.lib.objetivo_wizard import ObjetivoWizard, WizardAnswers

_BASE = {"name": "proj-x", "domain": "programming", "language": "python"}


def _fila(monkeypatch: pytest.MonkeyPatch, respostas: list[str]) -> list[str]:
    it: Iterator[str] = iter(respostas)
    perguntas: list[str] = []

    def _ask(prompt: str = "", *_a: object, **_k: object) -> str:
        perguntas.append(str(prompt))
        return next(it)

    monkeypatch.setattr(ui.Prompt, "ask", _ask)
    return perguntas


# ===========================================================================
# Contrato (domínio)
# ===========================================================================


def test_valores_validos_e_padroes() -> None:
    assert VALID_PRIORIDADES == ("alta", "media", "baixa")
    assert PADRAO_PRIORIDADE == "media"
    assert PADRAO_CONTEXTO == "pessoal"


@pytest.mark.parametrize("valor", ["alta", "media", "baixa"])
def test_prioridade_valida(valor: str) -> None:
    assert validar_prioridade(valor) == valor


@pytest.mark.parametrize("valor", ["", "média", "Alta", "urgente", None, 1])
def test_prioridade_invalida(valor: object) -> None:
    with pytest.raises(ValueError, match="prioridade"):
        validar_prioridade(valor)


@pytest.mark.parametrize(
    "valor", ["pessoal", "cliente:vya", "cliente:acme-corp", "cliente:x1"]
)
def test_contexto_valido(valor: str) -> None:
    assert validar_contexto(valor) == valor


@pytest.mark.parametrize(
    "valor",
    [
        "",
        "Pessoal",
        "empresa",
        "cliente:",
        "cliente:Vya",
        "cliente:acme_corp",
        "cliente:-x",
        "cliente:x-",
        " pessoal",
        None,
    ],
)
def test_contexto_invalido(valor: object) -> None:
    with pytest.raises(ValueError, match="contexto"):
        validar_contexto(valor)


# ===========================================================================
# Coleta no modo --ci
# ===========================================================================


def test_ci_usa_os_padroes(tmp_path: Path) -> None:
    cfg = ui._collect_ci({**_BASE, "target_dir": str(tmp_path)})
    assert (cfg.prioridade, cfg.contexto) == ("media", "pessoal")


def test_ci_aceita_as_flags(tmp_path: Path) -> None:
    cfg = ui._collect_ci(
        {
            **_BASE,
            "target_dir": str(tmp_path),
            "prioridade": "alta",
            "contexto": "cliente:vya",
        }
    )
    assert (cfg.prioridade, cfg.contexto) == ("alta", "cliente:vya")


@pytest.mark.parametrize(
    ("extra", "trecho"),
    [
        ({"prioridade": "urgente"}, "--prioridade"),
        ({"contexto": "empresa"}, "--contexto"),
    ],
)
def test_ci_rejeita_valor_invalido(extra: dict, trecho: str, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=trecho):
        ui._collect_ci({**_BASE, "target_dir": str(tmp_path), **extra})


# ===========================================================================
# Perguntas do modo interativo
# ===========================================================================


def test_pergunta_prioridade_com_padrao_media(monkeypatch: pytest.MonkeyPatch) -> None:
    _fila(monkeypatch, ["media"])
    assert ui._select_prioridade(PADRAO_PRIORIDADE) == "media"


def test_pergunta_prioridade_escolhida(monkeypatch: pytest.MonkeyPatch) -> None:
    _fila(monkeypatch, ["baixa"])
    assert ui._select_prioridade("media") == "baixa"


def test_pergunta_contexto_repete_ate_ser_valido(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    perguntas = _fila(monkeypatch, ["empresa", "cliente:", "cliente:vya"])
    assert ui._ask_contexto(PADRAO_CONTEXTO) == "cliente:vya"
    assert len(perguntas) == 3


# ===========================================================================
# .scaffold-state.yaml
# ===========================================================================


def _cfg(tmp_path: Path, **kw: object) -> ProjectConfig:
    base = ProjectConfig(
        project_name="proj",
        project_title="Proj",
        description="d",
        domain="programming",
        language="python",
        github_repo=None,
        target_dir=tmp_path,
        created_at="2026-12-17T15:20:00-03:00",
        ai_assistant="claude",
    )
    base.project_path.mkdir(exist_ok=True)
    return replace(base, **kw)  # type: ignore[arg-type]


def _estado(cfg: ProjectConfig) -> dict:
    texto = (cfg.project_path / ".scaffold-state.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(texto)


def test_state_grava_e_le_prioridade_e_contexto(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, prioridade="alta", contexto="cliente:vya")
    project.write_scaffold_state(cfg, profiles_applied=[])

    estado = _estado(cfg)
    assert estado["project"]["prioridade"] == "alta"
    assert estado["project"]["contexto"] == "cliente:vya"
    lido = project.config_from_state(estado, override_target=cfg.project_path)
    assert (lido.prioridade, lido.contexto) == ("alta", "cliente:vya")


def test_state_antigo_nao_ganha_valores_inventados(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)  # prioridade/contexto None: projeto anterior ao item 7
    project.write_scaffold_state(cfg, profiles_applied=[])

    estado = _estado(cfg)
    assert "prioridade" not in estado["project"]
    assert "contexto" not in estado["project"]
    lido = project.config_from_state(estado, override_target=cfg.project_path)
    assert (lido.prioridade, lido.contexto) == (None, None)


def test_regravar_o_mesmo_state_nao_muda_nada(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, prioridade="baixa", contexto="pessoal")
    project.write_scaffold_state(cfg, profiles_applied=[])
    lido = project.config_from_state(_estado(cfg), override_target=cfg.project_path)

    item = project.write_scaffold_state(lido, profiles_applied=[], touch=False)

    assert item.status == "skipped"


def test_state_com_valor_invalido_e_ignorado(tmp_path: Path) -> None:
    """Editado à mão com valor fora do contrato: lê como ausente, não quebra."""
    cfg = _cfg(tmp_path, prioridade="alta", contexto="pessoal")
    project.write_scaffold_state(cfg, profiles_applied=[])
    estado = _estado(cfg)
    estado["project"]["prioridade"] = "urgente"
    estado["project"]["contexto"] = "Empresa X"

    lido = project.config_from_state(estado, override_target=cfg.project_path)

    assert (lido.prioridade, lido.contexto) == (None, None)


# ===========================================================================
# CLI
# ===========================================================================


def test_cli_tem_as_flags() -> None:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import scaffold as scaffold_cli

    args = scaffold_cli.build_parser().parse_args(
        ["--prioridade", "alta", "--contexto", "cliente:vya"]
    )
    assert (args.prioridade, args.contexto) == ("alta", "cliente:vya")
    padrao = scaffold_cli.build_parser().parse_args([])
    assert (padrao.prioridade, padrao.contexto) == (None, None)
    with pytest.raises(SystemExit):
        scaffold_cli.build_parser().parse_args(["--prioridade", "urgente"])


# ===========================================================================
# objetivo-init (só informativo)
# ===========================================================================


def test_objetivo_init_grava_a_prioridade(tmp_path: Path) -> None:
    respostas = WizardAnswers.from_dict(
        {
            "project_name": "proj",
            "project_title": "Proj",
            "project_type": "backend-api",
            "project_domain": "programming",
            "project_language": "python",
            "created_by": "eu",
            "prioridade": "alta",
        }
    )
    saida = tmp_path / "objetivo-init.yaml"

    assert ObjetivoWizard().run_non_interactive(respostas, saida) == 0

    frente = yaml.safe_load(saida.read_text(encoding="utf-8").split("---")[1])
    assert frente["project"]["prioridade"] == "alta"


def test_objetivo_init_padrao_media() -> None:
    assert WizardAnswers.from_dict({}).prioridade == "media"
    assert WizardAnswers().to_dict()["prioridade"] == "media"


def test_objetivo_init_rejeita_prioridade_invalida() -> None:
    with pytest.raises(ValueError, match="prioridade"):
        WizardAnswers.from_dict({"prioridade": "urgente"})


def test_validador_aponta_prioridade_invalida() -> None:
    erros = ObjetivoValidator()._validate_frontmatter(
        {
            "version": "2.0",
            "project": {
                "name": "p",
                "type": "backend-api",
                "domain": "programming",
                "prioridade": "urgente",
            },
        }
    )
    assert any(e.field == "project.prioridade" for e in erros)


def test_validador_aceita_sem_prioridade() -> None:
    erros = ObjetivoValidator()._validate_frontmatter(
        {
            "version": "2.0",
            "project": {"name": "p", "type": "backend-api", "domain": "programming"},
        }
    )
    assert not any(e.field == "project.prioridade" for e in erros)


# ===========================================================================
# --with-code-profile / --compose não trocam a escolha pelo padrão
# ===========================================================================


def test_compose_repassa_prioridade_e_contexto(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import argparse

    from scripts.lib.flows import compose

    capturado: dict = {}

    def _coleta(ci_mode: bool = False, **overrides: object) -> ProjectConfig:
        capturado.update(overrides)
        raise ValueError("para aqui")

    monkeypatch.setattr(compose, "collect_project_info", _coleta)
    args = argparse.Namespace(
        compose="python-fastapi",
        ci=True,
        json_output=False,
        name="proj",
        title=None,
        description=None,
        domain="programming",
        language="python",
        ai_assistant=None,
        repo=None,
        target_dir=str(tmp_path),
        prioridade="alta",
        contexto="cliente:vya",
    )

    compose.flow_compose_profiles(args)

    assert (capturado["prioridade"], capturado["contexto"]) == ("alta", "cliente:vya")


def test_with_code_profile_repassa_prioridade_e_contexto() -> None:
    fonte = (
        Path(__file__).resolve().parent.parent / "scripts/lib/flows/new_project.py"
    ).read_text(encoding="utf-8")
    bloco = fonte[fonte.index("compose_args = argparse.Namespace(") :]
    bloco = bloco[: bloco.index(")\n")]
    assert "prioridade=cfg.prioridade" in bloco
    assert "contexto=cfg.contexto" in bloco
