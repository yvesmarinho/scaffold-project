# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_kit_claude_carregavel.py
TITULO: O kit .claude/ deste repositório está no formato que o Claude Code carrega
DATA: 27/12/2026 13:56
MODIFICADO: 27/12/2026 13:56
VERSÃO: 1.0.0
DEPEND: pytest, pyyaml
STATUS: DEV

O Claude Code ignora sem erro visível skills soltas, agentes sem cabeçalho e
regras de permissão malformadas (docs/bugs/BUG-kit-claude-nao-carrega.md).

HISTÓRICO:
    27/12/2026 13:56 - 1.0.0 - Criação (fase vermelha).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

_CLAUDE = Path(__file__).resolve().parent.parent / ".claude"
_SKILLS_DO_FLUXO = (
    "grill-with-docs",
    "to-prd",
    "to-issues",
    "tdd",
    "diagnose",
    "handoff",
)
_REGRA_VALIDA = re.compile(r"[^()\s]+(\(.+\))?", re.DOTALL)


def _partes(texto: str) -> tuple[dict[str, object], str]:
    """
    Separa o cabeçalho YAML do corpo.

    :param texto: Conteúdo do arquivo Markdown.
    :type texto: str
    :return: Cabeçalho (vazio se ausente) e corpo.
    :rtype: tuple[dict[str, object], str]
    """
    achado = re.match(r"---\n(.*?)\n---\n?(.*)", texto, re.DOTALL)
    if achado is None:
        return {}, texto
    return yaml.safe_load(achado.group(1)) or {}, achado.group(2)


def _problemas(texto: str, nome: str) -> list[str]:
    """
    Lista o que impede o arquivo de ser carregado ou de ser útil.

    :param texto: Conteúdo do arquivo Markdown.
    :type texto: str
    :param nome: Valor esperado em ``name``.
    :type nome: str
    :return: Problemas encontrados.
    :rtype: list[str]
    """
    cabecalho, corpo = _partes(texto)
    problemas = []
    if cabecalho.get("name") != nome:
        problemas.append("name")
    if not str(cabecalho.get("description") or "").strip():
        problemas.append("description")
    if not corpo.strip():
        problemas.append("corpo")
    return problemas


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("", ["name", "description", "corpo"]),
        ("# Sem cabeçalho\n", ["name", "description"]),
        ("---\nname: x\n---\ncorpo\n", ["description"]),
        ("---\nname: y\ndescription: d\n---\ncorpo\n", ["name"]),
        ("---\nname: x\ndescription: d\n---\n", ["corpo"]),
        ("---\nname: x\ndescription: d\n---\ncorpo\n", []),
    ],
)
def test_validador_detecta_cada_problema(texto: str, esperado: list[str]) -> None:
    assert _problemas(texto, "x") == esperado


@pytest.mark.parametrize("nome", _SKILLS_DO_FLUXO)
def test_skill_do_fluxo_existe_no_formato_de_pasta(nome: str) -> None:
    assert (_CLAUDE / "skills" / nome / "SKILL.md").is_file()


def test_nao_ha_skill_solta() -> None:
    assert [f.name for f in (_CLAUDE / "skills").glob("*.md")] == []


def test_skills_tem_cabecalho_e_corpo() -> None:
    ruins = {
        f.parent.name: p
        for f in (_CLAUDE / "skills").glob("*/SKILL.md")
        if (p := _problemas(f.read_text(encoding="utf-8"), f.parent.name))
    }
    assert ruins == {}


def test_agentes_tem_cabecalho_e_corpo() -> None:
    agentes = list((_CLAUDE / "agents").glob("*.md"))
    ruins = {
        f.name: p
        for f in agentes
        if (p := _problemas(f.read_text(encoding="utf-8"), f.stem))
    }
    assert agentes
    assert ruins == {}


def test_nao_ha_comando_sem_instrucoes() -> None:
    vazios = [
        f.name
        for f in (_CLAUDE / "commands").glob("**/*.md")
        if not _partes(f.read_text(encoding="utf-8"))[1].strip()
    ]
    assert vazios == []


@pytest.mark.parametrize(
    ("regra", "valida"),
    [
        ("Bash(gh api -X POST:*", False),
        ("Bash(ls) x", False),
        ("", False),
        ("Bash(git push:*)", True),
        ("Read", True),
    ],
)
def test_formato_da_regra(regra: str, valida: bool) -> None:
    assert bool(_REGRA_VALIDA.fullmatch(regra)) is valida


def test_permissoes_versionadas_sao_bem_formadas() -> None:
    dados = json.loads((_CLAUDE / "settings.json").read_text(encoding="utf-8"))
    regras = [
        r
        for tipo in ("allow", "ask", "deny")
        for r in dados["permissions"].get(tipo, [])
    ]
    assert [r for r in regras if not _REGRA_VALIDA.fullmatch(r)] == []
