# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_flows_perfis_e_dry_run.py
TITULO: flows list_profiles, dry_run e new_profile — saídas, falhas e bordas
DATA: 16/12/2026 17:24
MODIFICADO: 16/12/2026 17:31
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Fase 2, passo 4, do plano de conclusão.

Bugs de 16/12/2026 reproduzidos aqui:
- ``--list-profiles --json``: aviso de descritor ilegível saía no stdout
  antes do JSON e quebrava o parse;
- ``--dry-run --json``: erro de entrada saía como texto, não JSON;
- o manifesto do ``--dry-run`` prometia ``.session-docs/`` (removido no
  ADR-007) e ``pyproject.toml``/``package.json``/``go.mod`` (nunca gerados);
- ``--new-profile``: o prompt "1 — core" gravava ``layer: 1``, que o composer
  e o validator tratam como layer2;
- ``--new-profile`` fora da raiz do scaffold quebrava com ``ValueError`` de
  ``relative_to(Path.cwd())`` depois de gravar os arquivos;
- ``--new-profile`` sem terminal (EOF) ou com Ctrl+C nos prompts saía com
  traceback;
- a data ``last_tested`` vinha do relógio do sistema, não de America/Sao_Paulo.
"""

from __future__ import annotations

import argparse
import builtins
import json
import subprocess
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml

from scripts.lib.flows import dry_run as dry_mod
from scripts.lib.flows import list_profiles as list_mod
from scripts.lib.flows import new_profile as new_mod
from scripts.lib.flows import validate as validate_mod

_ROOT = Path(__file__).resolve().parent.parent


# ===========================================================================
# list_profiles
# ===========================================================================


@pytest.fixture
def perfis(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    pasta = tmp_path / "profiles"
    pasta.mkdir()
    (pasta / "a.yaml").write_text(
        "name: a\nlayer: core\nversion: 1.0.0\nlast_tested: '2026-12-01'\n"
        "description: >\n  " + "x" * 100 + "\n",
        encoding="utf-8",
    )
    (pasta / "b.yaml").write_text(
        "name: b\nVERSION: 2.0.0\nLAST_TESTED_DATE: '2026-11-01'\ntags: [t1]\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(list_mod, "_PROFILE_DESCRIPTORS_DIR", pasta)
    return pasta


def _ns(**kw: object) -> argparse.Namespace:
    return argparse.Namespace(**kw)


def test_list_json(perfis: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert list_mod.flow_list_profiles(_ns(json_output=True)) == 0
    dados = json.loads(capsys.readouterr().out)
    assert [p["name"] for p in dados] == ["a", "b"]
    assert dados[0]["layer"] == "core" and dados[0]["last_tested"] == "2026-12-01"
    assert dados[1]["version"] == "2.0.0" and dados[1]["layer"] == "—"
    assert dados[1]["last_tested"] == "2026-11-01" and dados[1]["tags"] == ["t1"]


def test_list_tabela_trunca_descricao_longa(
    perfis: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert list_mod.flow_list_profiles(_ns(json_output=False)) == 0
    out = capsys.readouterr().out
    assert "Perfis disponíveis" in out and "2 perfil(s)" in out
    assert "x" * 73 not in out


@pytest.mark.parametrize("use_json", [False, True])
def test_list_sem_diretorio_sai_1(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    use_json: bool,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(list_mod, "_PROFILE_DESCRIPTORS_DIR", tmp_path / "nada")
    assert list_mod.flow_list_profiles(_ns(json_output=use_json)) == 1
    out = capsys.readouterr().out
    if use_json:
        assert "Diretório não encontrado" in json.loads(out)["error"]
    else:
        assert "Diretório não encontrado" in out


def test_list_descritor_ilegivel_em_texto_avisa(
    perfis: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (perfis / "c.yaml").write_text("name: [quebrado\n", encoding="utf-8")
    assert list_mod.flow_list_profiles(_ns(json_output=False)) == 0
    assert "Erro ao ler c.yaml" in capsys.readouterr().out


def test_list_descritor_ilegivel_nao_quebra_o_json(
    perfis: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (perfis / "c.yaml").write_text("name: [quebrado\n", encoding="utf-8")
    assert list_mod.flow_list_profiles(_ns(json_output=True)) == 0
    capturado = capsys.readouterr()
    assert [p["name"] for p in json.loads(capturado.out)] == ["a", "b"]
    assert "c.yaml" in capturado.err


def test_load_descriptor_sem_pyyaml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    arq = tmp_path / "p.yaml"
    arq.write_text(
        "# c\nname: 'p'\ndescription: >\n  bloco\nlayer: \"2\"\nvazio: ''\n",
        encoding="utf-8",
    )
    original = builtins.__import__

    def _sem_yaml(nome: str, *a: object, **k: object):  # type: ignore[no-untyped-def]
        if nome == "yaml":
            raise ImportError("simulado")
        return original(nome, *a, **k)

    monkeypatch.setattr(builtins, "__import__", _sem_yaml)
    assert list_mod._load_descriptor(arq) == {"name": "p", "layer": "2"}


# ===========================================================================
# dry_run
# ===========================================================================


def _dry_args(tmp_path: Path, **kw: object) -> argparse.Namespace:
    base: dict[str, object] = {
        "json_output": False,
        "ci": True,
        "name": "demo-x",
        "title": None,
        "description": None,
        "domain": "programming",
        "language": "python",
        "repo": None,
        "target_dir": str(tmp_path),
    }
    base.update(kw)
    return argparse.Namespace(**base)


def test_dry_run_texto_nao_cria_nada(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    destino = tmp_path / "destino"  # tmp_path já tem home/ e tmp/ do conftest
    destino.mkdir()
    assert dry_mod.flow_dry_run(_dry_args(destino)) == 0
    out = capsys.readouterr().out
    assert "DRY RUN" in out and "nenhum arquivo foi criado" in out
    assert list(destino.iterdir()) == []


def test_dry_run_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert dry_mod.flow_dry_run(_dry_args(tmp_path, json_output=True)) == 0
    dados = json.loads(capsys.readouterr().out)
    assert dados["dry_run"] is True and dados["project_name"] == "demo-x"
    caminhos = [e["path"] for e in dados["manifest"]]
    assert ".copilot-rules-demo-x.md" in caminhos
    assert ".github/skills/devops-programming/SKILL.md" in caminhos


@pytest.mark.parametrize("use_json", [False, True])
def test_dry_run_entrada_invalida_sai_1(
    tmp_path: Path, use_json: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    args = _dry_args(tmp_path, json_output=use_json, name="Nome Inválido!")
    assert dry_mod.flow_dry_run(args) == 1
    out = capsys.readouterr().out
    if use_json:
        assert json.loads(out)["dry_run"] is True
        assert json.loads(out)["error"]
    else:
        assert "Erro" in out


@pytest.mark.parametrize("language", ["python", "typescript", "go", "other"])
def test_manifesto_nao_promete_arquivo_que_nao_e_gerado(
    tmp_path: Path, language: str
) -> None:
    from scripts.lib.ui import collect_project_info

    cfg = collect_project_info(
        ci_mode=True,
        name="demo-x",
        domain="programming",
        language=language,
        target_dir=str(tmp_path),
    )
    caminhos = {e["path"] for e in dry_mod._build_manifest(cfg)}
    assert ".session-docs/" not in caminhos  # ADR-007: sessões no vault
    assert not caminhos & {"pyproject.toml", "package.json", "go.mod"}


@pytest.fixture(scope="module")
def projeto_gerado(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    destino = tmp_path_factory.mktemp("gerado")
    subprocess.run(
        [
            sys.executable,
            str(_ROOT / "scripts" / "scaffold.py"),
            "--new",
            "--ci",
            "--name",
            "demo-x",
            "--domain",
            "programming",
            "--language",
            "python",
            "--target-dir",
            str(destino),
        ],
        check=True,
        capture_output=True,
        text=True,
        cwd=_ROOT,
    )
    yield destino / "demo-x"


def test_tudo_que_o_manifesto_lista_existe_no_projeto_gerado(
    projeto_gerado: Path,
) -> None:
    from scripts.lib.ui import collect_project_info

    cfg = collect_project_info(
        ci_mode=True,
        name="demo-x",
        domain="programming",
        language="python",
        target_dir=str(projeto_gerado.parent),
    )
    faltando = [
        e["path"]
        for e in dry_mod._build_manifest(cfg)
        if not (projeto_gerado / e["path"]).exists()
    ]
    assert faltando == []


# ===========================================================================
# new_profile
# ===========================================================================


@pytest.fixture
def novo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Pasta de perfis falsa, CWD fora dela e validate trocado por stub."""
    pasta = tmp_path / "scaffold" / "profiles"
    pasta.mkdir(parents=True)
    monkeypatch.setattr(new_mod, "_PROFILE_DESCRIPTORS_DIR", pasta)
    outro = tmp_path / "outro-lugar"
    outro.mkdir()
    monkeypatch.chdir(outro)
    monkeypatch.setattr(validate_mod, "flow_validate", lambda _a: 0)
    return pasta


def _np_args(**kw: object) -> argparse.Namespace:
    base: dict[str, object] = {
        "ci": True,
        "json_output": False,
        "force": False,
        "new_profile": "meu-perfil",
        "profile_layer": None,
    }
    base.update(kw)
    return argparse.Namespace(**base)


def _respostas(monkeypatch: pytest.MonkeyPatch, *itens: object) -> None:
    fila = list(itens)

    def _input(_prompt: str = "") -> str:
        item = fila.pop(0)
        if isinstance(item, BaseException):
            raise item
        return str(item)

    monkeypatch.setattr(builtins, "input", _input)


def test_ci_cria_yaml_e_md_com_layer2_fora_da_raiz(
    novo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert new_mod.flow_new_profile(_np_args()) == 0
    dados = yaml.safe_load((novo / "meu-perfil.yaml").read_text(encoding="utf-8"))
    assert dados["name"] == "meu-perfil" and dados["layer"] == "layer2"
    assert (novo / "meu-perfil.md").exists()
    out = capsys.readouterr().out
    assert "meu-perfil.yaml" in out and "Validação OK" in out


def test_validate_com_avisos_nao_falha(
    novo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(validate_mod, "flow_validate", lambda _a: 1)
    assert new_mod.flow_new_profile(_np_args()) == 0
    assert "avisos no novo descriptor" in capsys.readouterr().out


def test_json_inclui_resultado_do_validate(
    novo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert new_mod.flow_new_profile(_np_args(json_output=True)) == 0
    dados = json.loads(capsys.readouterr().out)
    assert dados["success"] is True and dados["layer"] == "layer2"
    assert dados["validate"]["profiles_checked"] == 1


@pytest.mark.parametrize("use_json", [False, True])
@pytest.mark.parametrize(
    ("kw", "trecho"),
    [
        ({"new_profile": None}, "requer um nome"),
        ({"new_profile": "Nome_Ruim"}, "Nome inválido"),
    ],
)
def test_ci_nome_ausente_ou_invalido(
    novo: Path,
    kw: dict[str, object],
    trecho: str,
    use_json: bool,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert new_mod.flow_new_profile(_np_args(json_output=use_json, **kw)) == 1
    out = capsys.readouterr().out
    if use_json:
        dados = json.loads(out)
        assert dados["success"] is False and trecho in dados["error"]
    else:
        assert trecho in out
    assert list(novo.iterdir()) == []


def test_existente_sem_force_recusa_e_com_force_sobrescreve(
    novo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (novo / "meu-perfil.yaml").write_text("antigo\n", encoding="utf-8")
    assert new_mod.flow_new_profile(_np_args()) == 1
    assert "já existe" in capsys.readouterr().out
    assert new_mod.flow_new_profile(_np_args(force=True)) == 0
    assert "antigo" not in (novo / "meu-perfil.yaml").read_text(encoding="utf-8")


def test_erro_de_escrita_sai_1(
    novo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def _falha(*_a: object, **_k: object) -> int:
        raise OSError("disco cheio (simulado)")

    monkeypatch.setattr(Path, "write_text", _falha)
    assert new_mod.flow_new_profile(_np_args()) == 1
    assert "Erro ao escrever arquivos" in capsys.readouterr().out


def test_interativo_repete_ate_valido_e_core_vira_core(
    novo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _respostas(monkeypatch, "Nome Ruim", "perfil-core", "9", "1")
    assert new_mod.flow_new_profile(_np_args(ci=False, new_profile=None)) == 0
    dados = yaml.safe_load((novo / "perfil-core.yaml").read_text(encoding="utf-8"))
    assert dados["layer"] == "core"
    out = capsys.readouterr().out
    assert "Nome inválido" in out and "Opção inválida" in out


@pytest.mark.parametrize(
    ("escolha", "esperado"),
    [("2", "layer2"), ("3", "layer3"), ("4", "layer4"), ("T", "transversal")],
)
def test_interativo_camadas(
    novo: Path, monkeypatch: pytest.MonkeyPatch, escolha: str, esperado: str
) -> None:
    _respostas(monkeypatch, escolha)
    assert new_mod.flow_new_profile(_np_args(ci=False)) == 0
    dados = yaml.safe_load((novo / "meu-perfil.yaml").read_text(encoding="utf-8"))
    assert dados["layer"] == esperado


@pytest.mark.parametrize("erro", [EOFError(), KeyboardInterrupt()])
@pytest.mark.parametrize("onde", ["nome", "camada"])
def test_interativo_eof_ou_ctrl_c_cancela_sem_traceback(
    novo: Path,
    monkeypatch: pytest.MonkeyPatch,
    erro: BaseException,
    onde: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    if onde == "nome":
        _respostas(monkeypatch, erro)
        args = _np_args(ci=False, new_profile=None)
    else:
        _respostas(monkeypatch, erro)
        args = _np_args(ci=False)
    assert new_mod.flow_new_profile(args) == 1
    assert "--ci" in capsys.readouterr().out
    assert list(novo.iterdir()) == []


def test_data_last_tested_usa_america_sao_paulo() -> None:
    assert new_mod._hoje(datetime(2026, 12, 17, 1, 30, tzinfo=UTC)) == "2026-12-16"
