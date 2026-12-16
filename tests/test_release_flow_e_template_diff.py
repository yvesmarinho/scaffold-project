# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_release_flow_e_template_diff.py
TITULO: flows/release.py e template_diff.py — saídas, falhas e diffs de borda
DATA: 16/12/2026 17:07
MODIFICADO: 16/12/2026 17:07
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Fase 2, passo 4, do plano de conclusão.

flows/release: saídas de texto e JSON, sucesso e falha, sem VERSION; o
``run_release`` é trocado por um stub (o fluxo real está em
``test_composer_release_falhas.py``).

template_diff: bugs de 16/12/2026 reproduzidos aqui:
- o diff unificado saía com os cabeçalhos ``---``/``+++``/``@@`` colados na
  primeira linha de mudança, que sumia das estatísticas;
- última linha sem ``\\n`` ficava colada na seguinte (``-b+c``);
- linha de conteúdo que começa com ``--``/``++`` (ex.: o ``---`` do
  frontmatter) era tratada como cabeçalho e não contava — um frontmatter
  removido dava ``total_changes == 0`` e o ``diff-template`` dizia que os
  arquivos eram idênticos.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pytest

from scripts.lib import template_diff as td
from scripts.lib.flows import release as flow_mod
from scripts.lib.release import ReleaseResult

# ===========================================================================
# flows/release.py
# ===========================================================================


def _args(**kw: object) -> argparse.Namespace:
    base: dict[str, object] = {
        "json_output": False,
        "release_version": "1.1.0",
        "dry_run": False,
        "output_dir": None,
    }
    base.update(kw)
    return argparse.Namespace(**base)


@pytest.fixture
def chamadas(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, object]]:
    """Troca o run_release por um stub que devolve ``chamadas.resultado``."""
    registro: list[dict[str, object]] = []

    def _stub(**kw: object) -> ReleaseResult:
        registro.append(kw)
        return _stub.resultado  # type: ignore[attr-defined, no-any-return]

    _stub.resultado = ReleaseResult(version="1.1.0", success=True)  # type: ignore[attr-defined]
    monkeypatch.setattr(flow_mod, "_run_release", _stub)
    monkeypatch.setattr(flow_mod, "_stub", _stub, raising=False)
    return registro


def _resultado(**kw: object) -> None:
    flow_mod._stub.resultado = ReleaseResult(**kw)  # type: ignore[attr-defined]


@pytest.mark.parametrize("use_json", [False, True])
@pytest.mark.parametrize("versao", [None, ""])
def test_sem_versao_sai_1(
    chamadas: list,
    versao: str | None,
    use_json: bool,
    capsys: pytest.CaptureFixture[str],
) -> None:
    rc = flow_mod.flow_release(_args(release_version=versao, json_output=use_json))
    assert rc == 1 and chamadas == []
    out = capsys.readouterr().out
    if use_json:
        assert json.loads(out) == {"error": "VERSION obrigatório para --release"}
    else:
        assert "--release requer VERSION" in out


def test_sucesso_em_texto_mostra_passos_tarball_e_tag(
    chamadas: list, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _resultado(
        version="1.1.0",
        success=True,
        steps_done=["passo A", "passo B"],
        tarball=tmp_path / "t.tar.gz",
        tag_created=True,
    )
    rc = flow_mod.flow_release(_args(output_dir=str(tmp_path / "saida")))
    out = capsys.readouterr().out
    assert rc == 0
    assert "Release concluída" in out and "passo B" in out
    assert "t.tar.gz" in out and "Tag git:" in out and "v1.1.0" in out
    assert chamadas[0]["output_dir"] == tmp_path / "saida"
    assert chamadas[0]["dry_run"] is False


def test_dry_run_sem_output_dir_usa_dist_e_mostra_rotulo(
    chamadas: list, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = flow_mod.flow_release(_args(dry_run=True))
    assert rc == 0
    assert "DRY-RUN" in capsys.readouterr().out
    assert chamadas[0]["output_dir"] == flow_mod._PROJECT_ROOT / "dist"
    assert chamadas[0]["dry_run"] is True


def test_versao_com_prefixo_v_nao_duplica_o_v(
    chamadas: list, capsys: pytest.CaptureFixture[str]
) -> None:
    flow_mod.flow_release(_args(release_version="v1.1.0"))
    out = capsys.readouterr().out
    assert "release v1.1.0" in out
    assert "vv1.1.0" not in out


def test_falha_em_texto_lista_erros_e_passos_concluidos(
    chamadas: list, capsys: pytest.CaptureFixture[str]
) -> None:
    _resultado(
        version="1.1.0",
        success=False,
        steps_done=["semver válido: 1.1.0"],
        errors=["git tag falhou: x"],
    )
    rc = flow_mod.flow_release(_args())
    out = capsys.readouterr().out
    assert rc == 1
    assert "Release falhou" in out and "git tag falhou: x" in out
    assert "Passos concluídos antes do erro" in out


def test_falha_sem_passos_nao_mostra_bloco_de_passos(
    chamadas: list, capsys: pytest.CaptureFixture[str]
) -> None:
    _resultado(version="x", success=False, errors=["Versão inválida"])
    assert flow_mod.flow_release(_args(release_version="x")) == 1
    assert "Passos concluídos" not in capsys.readouterr().out


@pytest.mark.parametrize("sucesso", [True, False])
def test_json_reflete_o_resultado(
    chamadas: list, sucesso: bool, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _resultado(
        version="1.1.0",
        success=sucesso,
        steps_done=["a"],
        errors=[] if sucesso else ["e"],
        tarball=tmp_path / "t.tar.gz" if sucesso else None,
        tag_created=sucesso,
    )
    rc = flow_mod.flow_release(_args(json_output=True, dry_run=True))
    dados = json.loads(capsys.readouterr().out)
    assert rc == (0 if sucesso else 1)
    assert dados["success"] is sucesso and dados["dry_run"] is True
    assert dados["tarball"] == (str(tmp_path / "t.tar.gz") if sucesso else None)
    assert dados["errors"] == ([] if sucesso else ["e"])


# ===========================================================================
# template_diff.py
# ===========================================================================

_P = Path("x.md")


def _diff(local: str, upstream: str) -> str:
    return td.generate_unified_diff(local, upstream, _P, _P)


def test_cabecalhos_do_diff_ficam_em_linhas_proprias() -> None:
    linhas = _diff("a\nb\n", "A\nb\n").splitlines()
    assert linhas[0] == "--- local/x.md"
    assert linhas[1] == "+++ upstream/x.md"
    assert linhas[2].startswith("@@ ") and linhas[2].endswith(" @@")
    assert "-a" in linhas and "+A" in linhas


def test_mudanca_na_primeira_linha_conta_como_modificada() -> None:
    stats = td.calculate_diff_stats(_diff("a\nb\n", "A\nb\n"))
    assert stats == {
        "lines_added": 0,
        "lines_removed": 0,
        "lines_changed": 1,
        "total_changes": 2,
    }


def test_ultima_linha_sem_quebra_nao_cola_na_seguinte() -> None:
    diff = _diff("a\nb", "a\nc")
    linhas = diff.splitlines()
    assert "-b" in linhas and "+c" in linhas
    assert td.calculate_diff_stats(diff)["lines_changed"] == 1


def test_so_a_quebra_final_diferente_ainda_e_diferenca() -> None:
    diff = _diff("a\n", "a")
    assert "\\ No newline at end of file" in diff
    assert td.calculate_diff_stats(diff)["total_changes"] == 2


def test_frontmatter_removido_conta_como_diferenca(tmp_path: Path) -> None:
    local = tmp_path / "local" / "x.md"
    upstream = tmp_path / "upstream" / "x.md"
    for p in (local, upstream):
        p.parent.mkdir()
    local.write_text("---\nx: 1\n---\ncorpo\n", encoding="utf-8")
    upstream.write_text("x: 1\ncorpo\n", encoding="utf-8")
    res = td.diff_templates(local, upstream)
    assert res.has_differences
    assert res.stats["lines_removed"] == 2


def test_linhas_de_conteudo_com_sinais_duplos_contam() -> None:
    stats = td.calculate_diff_stats(_diff("-- sql\nx\n", "++ novo\nx\n"))
    assert stats["lines_changed"] == 1 and stats["total_changes"] == 2


def test_diff_vazio_quando_identicos() -> None:
    assert _diff("a\n", "a\n") == ""
    assert td.calculate_diff_stats("")["total_changes"] == 0


def _resultado_diff(tmp_path: Path, local: str, upstream: str) -> td.TemplateDiffResult:
    lp = tmp_path / "l.md"
    up = tmp_path / "u.md"
    lp.write_text(local, encoding="utf-8")
    up.write_text(upstream, encoding="utf-8")
    return td.diff_templates(lp, up, "1.0.0", None)


def test_format_colorido_colore_cada_tipo_de_linha(tmp_path: Path) -> None:
    res = _resultado_diff(tmp_path, "a\nb\nc\n", "a\nB\nc\nd\n")
    saida = td.format_diff_colored(res)
    assert "\033[1m--- local/l.md\033[0m" in saida
    assert "\033[31m-b\033[0m" in saida
    assert "\033[32m+B\033[0m" in saida
    assert "\033[36m@@" in saida
    assert "Customizations detected" in saida
    assert "unknown" in saida  # upstream sem versão


def test_format_colorido_remocao_de_frontmatter_fica_vermelha(tmp_path: Path) -> None:
    res = _resultado_diff(tmp_path, "---\nx\n---\nc\n", "x\nc\n")
    assert "\033[31m----\033[0m" in td.format_diff_colored(res)


def test_format_colorido_sem_customizacao(tmp_path: Path) -> None:
    res = _resultado_diff(tmp_path, "a\n", "a\nb\n")
    saida = td.format_diff_colored(res)
    assert "No customizations detected" in saida
    assert "No Customizations Detected" in res.impact_report


def test_impact_report_com_customizacao_recomenda_backup() -> None:
    stats = td.calculate_diff_stats("")
    rel = td.generate_impact_report("t.md", None, "2.0.0", stats, True)
    assert "Local Version:    unknown" in rel
    assert "Create backup" in rel


def test_diff_templates_arquivo_ausente_levanta(tmp_path: Path) -> None:
    (tmp_path / "u.md").write_text("a\n", encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        td.diff_templates(tmp_path / "nao-existe.md", tmp_path / "u.md")
