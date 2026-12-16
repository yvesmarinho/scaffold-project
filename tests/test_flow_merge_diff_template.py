# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_flow_merge_diff_template.py
TITULO: Flows merge-template e diff-template — falhas, bordas e caminhos felizes
DATA: 16/12/2026 15:38
MODIFICADO: 16/12/2026 15:39
VERSÃO: 1.0.0
DEPEND: pytest, git (merge-file)
STATUS: DEV

Fase 2, passo 4, do plano de conclusão: os dois flows tinham 3,7% e 9% de
cobertura. Os testes chamam os flows direto, com uma raiz de scaffold falsa
(o upstream é calculado a partir do ``__file__`` do módulo) e um projeto em
``tmp_path``; o three-way merge roda o ``git merge-file`` de verdade.

Regra central: nada é gravado no projeto sem ``--auto``, ``--force`` ou
resolução interativa aceita.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pytest
import yaml

from scripts.lib import interactive_merge, template_merge, template_version
from scripts.lib.flows import diff_template as diff_mod
from scripts.lib.flows import merge_template as merge_mod

_REL = ".github/agents/demo.agent.md"


def _tpl(version: str | None, corpo: str, breaking: bool = False) -> str:
    if version is None:
        return corpo
    return (
        "---\n"
        f'template_version: "{version}"\n'
        'last_updated: "2026-12-16"\n'
        f"breaking_changes: {str(breaking).lower()}\n"
        "---\n"
        f"{corpo}"
    )


_BASE = _tpl("1.0.0", "Linha A\nLinha B\nLinha C\nLinha D\n")
_LOCAL = _tpl("1.0.0", "Linha A do projeto\nLinha B\nLinha C\nLinha D\n")
_UPSTREAM = _tpl("1.1.0", "Linha A\nLinha B\nLinha C\nLinha D do upstream\n")
_LOCAL_CONFLITO = _tpl("1.0.0", "Linha A\nLinha B\nLinha C\nLinha D do projeto\n")


@pytest.fixture
def raizes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """Raiz falsa do scaffold (upstream) e projeto alvo."""
    scaffold = tmp_path / "scaffold"
    projeto = tmp_path / "projeto"
    (scaffold / "scripts" / "lib" / "flows").mkdir(parents=True)
    projeto.mkdir()
    for mod in (merge_mod, diff_mod):
        falso = scaffold / "scripts" / "lib" / "flows" / Path(mod.__file__).name
        monkeypatch.setattr(mod, "__file__", str(falso))
    return scaffold, projeto


def _grava(raiz: Path, rel: str, conteudo: str) -> Path:
    caminho = raiz / rel
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(conteudo, encoding="utf-8")
    return caminho


def _merge_args(
    projeto: Path, nome: str | None = _REL, **flags: bool
) -> argparse.Namespace:
    return argparse.Namespace(
        template_name=nome,
        target_dir=str(projeto),
        interactive=flags.get("interactive", False),
        auto=flags.get("auto", False),
        dry_run=flags.get("dry_run", False),
        force=flags.get("force", False),
    )


def _cenario(
    raizes: tuple[Path, Path],
    local: str = _LOCAL,
    upstream: str = _UPSTREAM,
    base: str | None = _BASE,
) -> Path:
    scaffold, projeto = raizes
    _grava(scaffold, _REL, upstream)
    alvo = _grava(projeto, _REL, local)
    if base is not None:
        # o flow procura a base pelo nome passado (caminho relativo)
        template_version.save_template_base(projeto, _REL, "1.0.0", base)
    return alvo


def _backups(alvo: Path) -> list[Path]:
    return sorted(alvo.parent.glob("*.backup-*"))


def _base_salva(projeto: Path) -> str | None:
    dados = template_version.load_template_base(projeto, _REL)
    return dados[0] if dados else None


# ---------------------------------------------------------------------------
# merge-template — entradas inválidas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("nome", [None, ""])
def test_merge_sem_nome_de_template_falha_com_erro_claro(
    raizes: tuple[Path, Path], nome: str | None, capsys: pytest.CaptureFixture[str]
) -> None:
    _, projeto = raizes
    assert merge_mod.flow_merge_template(_merge_args(projeto, nome)) == 2
    assert "Template name required" in capsys.readouterr().out


def test_merge_upstream_ausente(raizes: tuple[Path, Path]) -> None:
    _, projeto = raizes
    _grava(projeto, _REL, _LOCAL)
    assert merge_mod.flow_merge_template(_merge_args(projeto)) == 2


def test_merge_local_ausente(raizes: tuple[Path, Path]) -> None:
    scaffold, projeto = raizes
    _grava(scaffold, _REL, _UPSTREAM)
    assert merge_mod.flow_merge_template(_merge_args(projeto)) == 2


def test_merge_nome_sem_extensao_ganha_md(raizes: tuple[Path, Path]) -> None:
    alvo = _cenario(raizes)
    _, projeto = raizes
    args = _merge_args(projeto, _REL.removesuffix(".md"))
    assert merge_mod.flow_merge_template(args) == 0
    assert alvo.read_text(encoding="utf-8") == _LOCAL


def test_merge_nome_simples_sem_templates_upstream(raizes: tuple[Path, Path]) -> None:
    _, projeto = raizes
    assert merge_mod.flow_merge_template(_merge_args(projeto, "spec-template")) == 2


def test_merge_nome_simples_sem_templates_no_projeto(
    raizes: tuple[Path, Path],
) -> None:
    scaffold, projeto = raizes
    _grava(scaffold, ".specify/templates/spec-template.md", _UPSTREAM)
    assert merge_mod.flow_merge_template(_merge_args(projeto, "spec-template")) == 2


def test_merge_nome_simples_resolve_em_specify_templates(
    raizes: tuple[Path, Path],
) -> None:
    scaffold, projeto = raizes
    _grava(scaffold, ".specify/templates/spec-template.md", _UPSTREAM)
    _grava(projeto, ".specify/templates/spec-template.md", _UPSTREAM)
    assert merge_mod.flow_merge_template(_merge_args(projeto, "spec-template")) == 0


def test_merge_upstream_sem_versao(raizes: tuple[Path, Path]) -> None:
    alvo = _cenario(raizes, upstream=_tpl(None, "sem frontmatter\n"))
    _, projeto = raizes
    assert merge_mod.flow_merge_template(_merge_args(projeto, auto=True)) == 2
    assert alvo.read_text(encoding="utf-8") == _LOCAL


# ---------------------------------------------------------------------------
# merge-template — sem merge possível
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("versao_local", ["1.1.0", "2.0.0"])
def test_merge_ja_atualizado_nao_mexe(
    raizes: tuple[Path, Path], versao_local: str
) -> None:
    local = _tpl(versao_local, "conteúdo local\n")
    alvo = _cenario(raizes, local=local)
    _, projeto = raizes
    assert merge_mod.flow_merge_template(_merge_args(projeto, force=True)) == 0
    assert alvo.read_text(encoding="utf-8") == local
    assert _backups(alvo) == []


def test_merge_sem_base_mostra_diff_e_nao_grava(
    raizes: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    alvo = _cenario(raizes, base=None)
    _, projeto = raizes
    assert merge_mod.flow_merge_template(_merge_args(projeto, force=True)) == 1
    assert alvo.read_text(encoding="utf-8") == _LOCAL
    assert "No base template stored" in capsys.readouterr().out


def test_merge_local_sem_versao_conta_como_000(raizes: tuple[Path, Path]) -> None:
    local = _tpl(None, "sem frontmatter\n")
    alvo = _cenario(raizes, local=local, base=None)
    _, projeto = raizes
    assert merge_mod.flow_merge_template(_merge_args(projeto)) == 1
    assert alvo.read_text(encoding="utf-8") == local


def test_merge_falha_do_git_merge_file(
    raizes: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    alvo = _cenario(raizes)
    _, projeto = raizes
    monkeypatch.setattr(
        template_merge, "three_way_merge", lambda **_: (False, "", False)
    )
    assert merge_mod.flow_merge_template(_merge_args(projeto, auto=True)) == 2
    assert alvo.read_text(encoding="utf-8") == _LOCAL


# ---------------------------------------------------------------------------
# merge-template — merge limpo
# ---------------------------------------------------------------------------


def test_merge_limpo_sem_flag_nao_grava_e_mostra_comando_com_o_nome(
    raizes: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    alvo = _cenario(raizes)
    _, projeto = raizes
    assert merge_mod.flow_merge_template(_merge_args(projeto)) == 0
    assert alvo.read_text(encoding="utf-8") == _LOCAL
    saida = capsys.readouterr().out
    assert "{template_name}" not in saida
    assert f"merge-template {_REL} --auto" in saida


def test_merge_limpo_dry_run_nao_grava(raizes: tuple[Path, Path]) -> None:
    alvo = _cenario(raizes)
    _, projeto = raizes
    assert merge_mod.flow_merge_template(_merge_args(projeto, dry_run=True)) == 0
    assert alvo.read_text(encoding="utf-8") == _LOCAL
    assert _backups(alvo) == []
    assert _base_salva(projeto) == "1.0.0"


@pytest.mark.parametrize("flag", ["auto", "force"])
def test_merge_limpo_aplica_com_backup_e_atualiza_base(
    raizes: tuple[Path, Path], flag: str
) -> None:
    alvo = _cenario(raizes)
    _, projeto = raizes
    assert merge_mod.flow_merge_template(_merge_args(projeto, **{flag: True})) == 0
    final = alvo.read_text(encoding="utf-8")
    assert "Linha A do projeto" in final  # customização preservada
    assert "Linha D do upstream" in final  # melhoria do upstream entra
    assert 'template_version: "1.1.0"' in final
    [backup] = _backups(alvo)
    assert backup.read_text(encoding="utf-8") == _LOCAL
    assert _base_salva(projeto) == "1.1.0"


def test_merge_breaking_change_bloqueia_auto(raizes: tuple[Path, Path]) -> None:
    upstream = _tpl("2.0.0", "Linha A\nLinha B\nLinha C\nLinha D do upstream\n", True)
    alvo = _cenario(raizes, upstream=upstream)
    _, projeto = raizes
    assert merge_mod.flow_merge_template(_merge_args(projeto, auto=True)) == 1
    assert alvo.read_text(encoding="utf-8") == _LOCAL
    assert _backups(alvo) == []


def test_merge_breaking_change_com_force_aplica(raizes: tuple[Path, Path]) -> None:
    upstream = _tpl("2.0.0", "Linha A\nLinha B\nLinha C\nLinha D do upstream\n", True)
    alvo = _cenario(raizes, upstream=upstream)
    _, projeto = raizes
    args = _merge_args(projeto, auto=True, force=True)
    assert merge_mod.flow_merge_template(args) == 0
    assert "Linha D do upstream" in alvo.read_text(encoding="utf-8")
    assert _base_salva(projeto) == "2.0.0"


# ---------------------------------------------------------------------------
# merge-template — conflitos
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("flags", [{}, {"auto": True}, {"dry_run": True}])
def test_merge_com_conflito_nao_grava_sem_force(
    raizes: tuple[Path, Path], flags: dict[str, bool]
) -> None:
    alvo = _cenario(raizes, local=_LOCAL_CONFLITO)
    _, projeto = raizes
    assert merge_mod.flow_merge_template(_merge_args(projeto, **flags)) == 1
    assert alvo.read_text(encoding="utf-8") == _LOCAL_CONFLITO
    assert _backups(alvo) == []
    assert _base_salva(projeto) == "1.0.0"


def test_merge_com_conflito_e_force_grava_marcadores_sem_atualizar_base(
    raizes: tuple[Path, Path],
) -> None:
    alvo = _cenario(raizes, local=_LOCAL_CONFLITO)
    _, projeto = raizes
    assert merge_mod.flow_merge_template(_merge_args(projeto, force=True)) == 1
    final = alvo.read_text(encoding="utf-8")
    assert "<<<<<<< LOCAL" in final and ">>>>>>> UPSTREAM" in final
    [backup] = _backups(alvo)
    assert backup.read_text(encoding="utf-8") == _LOCAL_CONFLITO
    assert _base_salva(projeto) == "1.0.0"


def test_merge_interativo_cancelado_nao_grava(
    raizes: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    alvo = _cenario(raizes, local=_LOCAL_CONFLITO)
    _, projeto = raizes
    monkeypatch.setattr(
        interactive_merge, "resolve_conflicts_interactively", lambda _r: ("", False)
    )
    assert merge_mod.flow_merge_template(_merge_args(projeto, interactive=True)) == 1
    assert alvo.read_text(encoding="utf-8") == _LOCAL_CONFLITO


def test_merge_interativo_com_marcadores_restantes_nao_grava(
    raizes: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    alvo = _cenario(raizes, local=_LOCAL_CONFLITO)
    _, projeto = raizes
    sobra = "<<<<<<< LOCAL\na\n=======\nb\n>>>>>>> UPSTREAM\n"
    monkeypatch.setattr(
        interactive_merge, "resolve_conflicts_interactively", lambda _r: (sobra, False)
    )
    assert merge_mod.flow_merge_template(_merge_args(projeto, interactive=True)) == 1
    assert alvo.read_text(encoding="utf-8") == _LOCAL_CONFLITO
    assert _backups(alvo) == []


@pytest.mark.parametrize(("tudo_resolvido", "codigo"), [(True, 0), (False, 1)])
def test_merge_interativo_resolvido_grava_e_atualiza_base(
    raizes: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    tudo_resolvido: bool,
    codigo: int,
) -> None:
    alvo = _cenario(raizes, local=_LOCAL_CONFLITO)
    _, projeto = raizes
    resolvido = _tpl("1.1.0", "Linha A\nLinha B\nLinha C\nLinha D resolvida\n")
    monkeypatch.setattr(
        interactive_merge,
        "resolve_conflicts_interactively",
        lambda _r: (resolvido, tudo_resolvido),
    )
    args = _merge_args(projeto, interactive=True)
    assert merge_mod.flow_merge_template(args) == codigo
    assert alvo.read_text(encoding="utf-8") == resolvido
    assert len(_backups(alvo)) == 1
    assert _base_salva(projeto) == "1.1.0"


def test_merge_state_corrompido_nao_quebra(raizes: tuple[Path, Path]) -> None:
    alvo = _cenario(raizes, base=None)
    _, projeto = raizes
    (projeto / ".scaffold-state.yaml").write_text("{ não é: yaml válido", "utf-8")
    assert merge_mod.flow_merge_template(_merge_args(projeto, auto=True)) == 1
    assert alvo.read_text(encoding="utf-8") == _LOCAL


# ---------------------------------------------------------------------------
# diff-template
# ---------------------------------------------------------------------------


def _diff_args(
    projeto: Path | None,
    nome: str | None = _REL,
    fmt: str = "colored",
    saida: Path | None = None,
) -> argparse.Namespace:
    return argparse.Namespace(
        template_name=nome,
        target_dir=str(projeto) if projeto else None,
        format=fmt,
        output=str(saida) if saida else None,
    )


@pytest.mark.parametrize("nome", [None, ""])
def test_diff_sem_nome_de_template(raizes: tuple[Path, Path], nome: str | None) -> None:
    _, projeto = raizes
    assert diff_mod.flow_diff_template(_diff_args(projeto, nome)) == 1


def test_diff_nome_simples_e_speckit_gerenciado_pelo_specify(
    raizes: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    _, projeto = raizes
    assert diff_mod.flow_diff_template(_diff_args(projeto, "spec-template")) == 2
    assert "specify" in capsys.readouterr().out.lower()


def test_diff_local_ausente_lista_os_disponiveis(
    raizes: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    scaffold, projeto = raizes
    _grava(scaffold, _REL, _UPSTREAM)
    _grava(projeto, ".github/agents/outro.agent.md", _LOCAL)
    assert diff_mod.flow_diff_template(_diff_args(projeto)) == 1
    assert "outro.agent.md" in capsys.readouterr().out


def test_diff_local_ausente_sem_pasta(raizes: tuple[Path, Path]) -> None:
    scaffold, projeto = raizes
    _grava(scaffold, _REL, _UPSTREAM)
    assert diff_mod.flow_diff_template(_diff_args(projeto)) == 1


def test_diff_upstream_ausente(raizes: tuple[Path, Path]) -> None:
    _, projeto = raizes
    _grava(projeto, _REL, _LOCAL)
    assert diff_mod.flow_diff_template(_diff_args(projeto)) == 1


def test_diff_identicos(
    raizes: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    _cenario(raizes, local=_UPSTREAM, base=None)
    _, projeto = raizes
    assert diff_mod.flow_diff_template(_diff_args(projeto)) == 0
    assert "No differences found" in capsys.readouterr().out


def test_diff_colorido_no_stdout_sem_gravar(
    raizes: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    alvo = _cenario(raizes, base=None)
    _, projeto = raizes
    assert diff_mod.flow_diff_template(_diff_args(projeto)) == 0
    assert "Linha D do upstream" in capsys.readouterr().out
    assert alvo.read_text(encoding="utf-8") == _LOCAL


@pytest.mark.parametrize(("fmt", "marca"), [("markdown", "```"), ("html", "<table")])
def test_diff_em_arquivo(
    raizes: tuple[Path, Path], tmp_path: Path, fmt: str, marca: str
) -> None:
    _cenario(raizes, base=None)
    _, projeto = raizes
    saida = tmp_path / f"diff.{fmt}"
    assert diff_mod.flow_diff_template(_diff_args(projeto, fmt=fmt, saida=saida)) == 0
    assert marca in saida.read_text(encoding="utf-8")


def test_diff_sem_target_dir_usa_o_cwd_e_nome_sem_md(
    raizes: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    _cenario(raizes, base=None)
    _, projeto = raizes
    monkeypatch.chdir(projeto)
    args = _diff_args(None, _REL.removesuffix(".md"))
    assert diff_mod.flow_diff_template(args) == 0


def test_state_continua_yaml_valido_apos_merge(raizes: tuple[Path, Path]) -> None:
    _cenario(raizes)
    _, projeto = raizes
    assert merge_mod.flow_merge_template(_merge_args(projeto, auto=True)) == 0
    state = yaml.safe_load((projeto / ".scaffold-state.yaml").read_text("utf-8"))
    assert state["template_bases"][_REL]["version"] == "1.1.0"
