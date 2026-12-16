# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_project_falhas_io.py
TITULO: project.py — falhas de E/S, symlinks, drift e patch do objetivo.yaml
DATA: 16/12/2026 16:05
MODIFICADO: 16/12/2026 15:57
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Fase 2, passo 4, do plano de conclusão. Cobre os ramos que gravam no projeto
e que os testes não exercitavam: escrita/leitura/backup falhando (OSError),
destino symlink preservado, drift sem ``--force``, backup com ``--force``,
state ilegível ou não gravável e o patch do ``docstyle`` no ``objetivo.yaml``.

Bugs de 16/12/2026 reproduzidos aqui:
- ``_copy_file`` com ``--force``: falha no backup levantava ``OSError`` e
  derrubava o upgrade inteiro (os demais caminhos devolvem status ``error``).
- ``_patch_objetivo_yaml``: com ``success_statement`` em bloco (``|``), o
  ``docstyle`` entrava no meio do bloco e o YAML ficava inválido.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml

from scripts.lib import project
from scripts.lib.config import ProjectConfig


def _falha(*_a: object, **_k: object) -> None:
    raise OSError("disco indisponível (simulado)")


# ---------------------------------------------------------------------------
# _write_file
# ---------------------------------------------------------------------------


def test_write_file_existente_nao_sobrescreve(tmp_path: Path) -> None:
    alvo = tmp_path / "a.md"
    alvo.write_text("meu", encoding="utf-8")
    item = project._write_file(alvo, "novo")
    assert item.status == "skipped"
    assert alvo.read_text(encoding="utf-8") == "meu"


def test_write_file_erro_de_escrita_vira_status_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Path, "write_text", _falha)
    item = project._write_file(tmp_path / "sub" / "a.md", "x")
    assert item.status == "error"
    assert "simulado" in (item.message or "")


# ---------------------------------------------------------------------------
# _write_managed_file
# ---------------------------------------------------------------------------


def test_managed_preserva_symlink(tmp_path: Path) -> None:
    real = tmp_path / "real.md"
    real.write_text("original", encoding="utf-8")
    link = tmp_path / "link.md"
    link.symlink_to(real)
    item = project._write_managed_file(link, "novo", force=True)
    assert item.status == "skipped" and item.kind == "symlink"
    assert real.read_text(encoding="utf-8") == "original"


def test_managed_identico_pula(tmp_path: Path) -> None:
    alvo = tmp_path / "a.md"
    alvo.write_text("igual", encoding="utf-8")
    assert project._write_managed_file(alvo, "igual").status == "skipped"


def test_managed_drift_sem_force_nao_grava(tmp_path: Path) -> None:
    alvo = tmp_path / "a.md"
    alvo.write_text("editado pelo usuário", encoding="utf-8")
    item = project._write_managed_file(alvo, "upstream")
    assert item.status == "drift"
    assert alvo.read_text(encoding="utf-8") == "editado pelo usuário"


def test_managed_force_faz_backup_e_sobrescreve(tmp_path: Path) -> None:
    alvo = tmp_path / "a.md"
    alvo.write_text("editado", encoding="utf-8")
    item = project._write_managed_file(alvo, "upstream", force=True)
    assert item.status == "created"
    assert alvo.read_text(encoding="utf-8") == "upstream"
    assert (tmp_path / "a.md.backup").read_text(encoding="utf-8") == "editado"


def test_managed_erro_de_leitura(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    alvo = tmp_path / "a.md"
    alvo.write_text("x", encoding="utf-8")
    monkeypatch.setattr(Path, "read_text", _falha)
    assert project._write_managed_file(alvo, "y").status == "error"


def test_managed_erro_no_backup_nao_sobrescreve(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    alvo = tmp_path / "a.md"
    alvo.write_text("editado", encoding="utf-8")
    monkeypatch.setattr(shutil, "copy2", _falha)
    item = project._write_managed_file(alvo, "upstream", force=True)
    assert item.status == "error"
    assert alvo.read_text(encoding="utf-8") == "editado"


def test_managed_erro_de_escrita(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Path, "write_text", _falha)
    assert project._write_managed_file(tmp_path / "novo.md", "x").status == "error"


# ---------------------------------------------------------------------------
# _copy_file
# ---------------------------------------------------------------------------


@pytest.fixture
def origem(tmp_path: Path) -> Path:
    src = tmp_path / "upstream" / "guia.txt"
    src.parent.mkdir()
    src.write_text("versão do template\n", encoding="utf-8")
    return src


def test_copy_origem_ausente(tmp_path: Path) -> None:
    item = project._copy_file(tmp_path / "nao-existe.txt", tmp_path / "d.txt")
    assert item.status == "error"
    assert not (tmp_path / "d.txt").exists()


def test_copy_preserva_symlink_no_destino(origem: Path, tmp_path: Path) -> None:
    real = tmp_path / "compartilhado.txt"
    real.write_text("de outro lugar", encoding="utf-8")
    link = tmp_path / "proj" / "guia.txt"
    link.parent.mkdir()
    link.symlink_to(real)
    item = project._copy_file(origem, link, force=True)
    assert item.status == "skipped" and item.kind == "symlink"
    assert real.read_text(encoding="utf-8") == "de outro lugar"


def test_copy_origem_ilegivel(
    origem: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Path, "read_text", _falha)
    assert project._copy_file(origem, tmp_path / "d.txt").status == "error"


def test_copy_identico_pula(origem: Path, tmp_path: Path) -> None:
    dst = tmp_path / "d.txt"
    dst.write_text(origem.read_text(encoding="utf-8"), encoding="utf-8")
    assert project._copy_file(origem, dst).status == "skipped"


def test_copy_drift_sem_force_nao_grava(origem: Path, tmp_path: Path) -> None:
    dst = tmp_path / "d.txt"
    dst.write_text("editado pelo usuário\n", encoding="utf-8")
    assert project._copy_file(origem, dst).status == "drift"
    assert dst.read_text(encoding="utf-8") == "editado pelo usuário\n"


def test_copy_force_faz_backup_e_sobrescreve(origem: Path, tmp_path: Path) -> None:
    dst = tmp_path / "d.txt"
    dst.write_text("editado\n", encoding="utf-8")
    assert project._copy_file(origem, dst, force=True).status == "created"
    assert dst.read_text(encoding="utf-8") == "versão do template\n"
    assert (tmp_path / "d.txt.backup").read_text(encoding="utf-8") == "editado\n"


def test_copy_force_com_backup_falhando_devolve_erro_sem_sobrescrever(
    origem: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dst = tmp_path / "d.txt"
    dst.write_text("editado\n", encoding="utf-8")
    monkeypatch.setattr(shutil, "copy2", _falha)
    item = project._copy_file(origem, dst, force=True)
    assert item.status == "error"
    assert dst.read_text(encoding="utf-8") == "editado\n"


def test_copy_erro_de_escrita(
    origem: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Path, "write_text", _falha)
    assert project._copy_file(origem, tmp_path / "novo.txt").status == "error"


# ---------------------------------------------------------------------------
# _copy_file_with_vars
# ---------------------------------------------------------------------------


def test_vars_origem_ausente(tmp_path: Path) -> None:
    item = project._copy_file_with_vars(tmp_path / "x", tmp_path / "y", {})
    assert item.status == "error"


def test_vars_destino_existente_sem_force(tmp_path: Path) -> None:
    src = tmp_path / "s.md"
    src.write_text("{{NOME}}", encoding="utf-8")
    dst = tmp_path / "d.md"
    dst.write_text("meu", encoding="utf-8")
    assert project._copy_file_with_vars(src, dst, {"{{NOME}}": "x"}).status == "skipped"
    assert dst.read_text(encoding="utf-8") == "meu"


def test_vars_substitui_e_aceita_force(tmp_path: Path) -> None:
    src = tmp_path / "s.md"
    src.write_text("Projeto {{NOME}}", encoding="utf-8")
    dst = tmp_path / "d.md"
    dst.write_text("antigo", encoding="utf-8")
    item = project._copy_file_with_vars(src, dst, {"{{NOME}}": "demo"}, force=True)
    assert item.status == "created"
    assert dst.read_text(encoding="utf-8") == "Projeto demo"


def test_vars_origem_binaria_invalida(tmp_path: Path) -> None:
    src = tmp_path / "s.md"
    src.write_bytes(b"\xff\xfe\x00 inv\xe1lido")
    item = project._copy_file_with_vars(src, tmp_path / "d.md", {})
    assert item.status == "error"


# ---------------------------------------------------------------------------
# write_scaffold_state
# ---------------------------------------------------------------------------


def test_state_ilegivel_recomeca_sem_quebrar(make_project_config) -> None:  # type: ignore[no-untyped-def]
    cfg: ProjectConfig = make_project_config("programming", "python")
    estado = cfg.project_path / ".scaffold-state.yaml"
    estado.write_text("{ isto não é: yaml válido", encoding="utf-8")
    item = project.write_scaffold_state(cfg, profiles_applied=["p1"])
    assert item.status == "created"
    assert yaml.safe_load(estado.read_text("utf-8"))["profiles_applied"] == ["p1"]


def test_state_preserva_perfis_e_created_at(make_project_config) -> None:  # type: ignore[no-untyped-def]
    cfg: ProjectConfig = make_project_config("programming", "python")
    project.write_scaffold_state(cfg, profiles_applied=["p1"])
    estado = cfg.project_path / ".scaffold-state.yaml"
    dados = yaml.safe_load(estado.read_text("utf-8"))
    dados["created_at"] = "2020-01-01T00:00:00"
    estado.write_text(yaml.dump(dados), encoding="utf-8")
    project.write_scaffold_state(cfg, profiles_applied=["p1", "p2"])
    final = yaml.safe_load(estado.read_text("utf-8"))
    assert final["profiles_applied"] == ["p1", "p2"]
    assert final["created_at"] == "2020-01-01T00:00:00"


def test_state_erro_de_escrita(
    make_project_config, monkeypatch: pytest.MonkeyPatch
) -> None:  # type: ignore[no-untyped-def]
    cfg: ProjectConfig = make_project_config("programming", "python")
    monkeypatch.setattr(Path, "write_text", _falha)
    assert project.write_scaffold_state(cfg).status == "error"


def test_state_template_ilegivel_nao_impede_gravar(
    make_project_config,  # type: ignore[no-untyped-def]
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cfg: ProjectConfig = make_project_config("programming", "python")
    tpl = cfg.project_path / ".specify" / "templates"
    tpl.mkdir(parents=True)
    (tpl / "spec-template.md").write_text(
        '---\ntemplate_version: "1.0.0"\n---\ncorpo\n', encoding="utf-8"
    )
    from scripts.lib import template_version

    def _quebra(_d: Path) -> dict:
        raise ValueError("scan falhou (simulado)")

    monkeypatch.setattr(template_version, "scan_templates", _quebra)
    item = project.write_scaffold_state(cfg)
    assert item.status == "created"
    dados = yaml.safe_load(item.path.read_text("utf-8"))
    assert dados["template_versions"] == {}


# ---------------------------------------------------------------------------
# setup_secrets_security
# ---------------------------------------------------------------------------


def test_secrets_ausente_nao_faz_nada(make_project_config) -> None:  # type: ignore[no-untyped-def]
    cfg: ProjectConfig = make_project_config("programming", "python")
    assert project.setup_secrets_security(cfg) == []


def test_secrets_chmod_e_gitignore_sem_secrets(make_project_config) -> None:  # type: ignore[no-untyped-def]
    cfg: ProjectConfig = make_project_config("programming", "python")
    secrets = cfg.project_path / ".secrets"
    secrets.mkdir(mode=0o755)
    secrets.chmod(0o755)
    (cfg.project_path / ".gitignore").write_text("*.pyc\n", encoding="utf-8")
    itens = {i.status for i in project.setup_secrets_security(cfg)}
    assert secrets.stat().st_mode & 0o777 == 0o700
    assert {"secured", "warning"} <= itens


def test_secrets_ja_protegido(make_project_config) -> None:  # type: ignore[no-untyped-def]
    cfg: ProjectConfig = make_project_config("programming", "python")
    secrets = cfg.project_path / ".secrets"
    secrets.mkdir()
    secrets.chmod(0o700)
    (cfg.project_path / ".gitignore").write_text(".secrets/\n", encoding="utf-8")
    itens = {i.status for i in project.setup_secrets_security(cfg)}
    assert {"skipped", "ok"} <= itens


def test_secrets_chmod_falhando(
    make_project_config, monkeypatch: pytest.MonkeyPatch
) -> None:  # type: ignore[no-untyped-def]
    cfg: ProjectConfig = make_project_config("programming", "python")
    secrets = cfg.project_path / ".secrets"
    secrets.mkdir()
    secrets.chmod(0o755)
    monkeypatch.setattr(Path, "chmod", _falha)
    itens = project.setup_secrets_security(cfg)
    assert any(i.status == "error" and "chmod" in (i.message or "") for i in itens)


# ---------------------------------------------------------------------------
# generate_project_creation_summary
# ---------------------------------------------------------------------------


def test_summary_existente_nao_sobrescreve(make_project_config) -> None:  # type: ignore[no-untyped-def]
    cfg: ProjectConfig = make_project_config("programming", "python")
    resumo = cfg.project_path / "docs" / "PROJECT_CREATION_SUMMARY.md"
    resumo.parent.mkdir(parents=True)
    resumo.write_text("meu resumo", encoding="utf-8")
    assert project.generate_project_creation_summary(cfg).status == "skipped"
    assert resumo.read_text(encoding="utf-8") == "meu resumo"


def test_summary_aceita_perfis_extras_como_string_legada(make_project_config) -> None:  # type: ignore[no-untyped-def]
    cfg: ProjectConfig = make_project_config("programming", "python")
    cfg.extra_profiles = "perfil-a, perfil-b,,"  # type: ignore[assignment]
    item = project.generate_project_creation_summary(cfg)
    texto = item.path.read_text(encoding="utf-8")
    assert "`perfil-a`" in texto and "`perfil-b`" in texto


# ---------------------------------------------------------------------------
# _patch_objetivo_yaml (docstyle em objetivo.yaml legado)
# ---------------------------------------------------------------------------

_TEMPLATE_OBJ = (
    'project:\n  success_statement: "CHANGE_ME"\n  docstyle: "Google Style Guide"\n'
)


@pytest.fixture
def tpl_obj(tmp_path: Path) -> Path:
    t = tmp_path / "template.yaml"
    t.write_text(_TEMPLATE_OBJ, encoding="utf-8")
    return t


def _obj(tmp_path: Path, conteudo: str) -> Path:
    p = tmp_path / "objetivo.yaml"
    p.write_text(conteudo, encoding="utf-8")
    return p


def test_patch_ja_tem_docstyle(tmp_path: Path, tpl_obj: Path) -> None:
    obj = _obj(tmp_path, 'project:\n  docstyle: "outro"\n')
    assert project._patch_objetivo_yaml(obj, tpl_obj).status == "skipped"
    assert not (tmp_path / "objetivo.yaml.backup").exists()


def test_patch_template_sem_docstyle(tmp_path: Path) -> None:
    tpl = tmp_path / "t.yaml"
    tpl.write_text("project:\n  name: x\n", encoding="utf-8")
    obj = _obj(tmp_path, 'project:\n  success_statement: "ok"\n')
    assert project._patch_objetivo_yaml(obj, tpl).status == "skipped"


def test_patch_sem_ponto_de_insercao(tmp_path: Path, tpl_obj: Path) -> None:
    original = "project:\n  name: x\n"
    obj = _obj(tmp_path, original)
    assert project._patch_objetivo_yaml(obj, tpl_obj).status == "skipped"
    assert obj.read_text(encoding="utf-8") == original


def test_patch_insere_antes_de_stakeholders(tmp_path: Path, tpl_obj: Path) -> None:
    obj = _obj(
        tmp_path,
        'project:\n  success_statement: "ok"\n\n  # quem\n  stakeholders:\n    - eu\n',
    )
    assert project._patch_objetivo_yaml(obj, tpl_obj).status == "updated"
    dados = yaml.safe_load(obj.read_text(encoding="utf-8"))
    assert dados["project"]["docstyle"] == "Google Style Guide"
    assert dados["project"]["stakeholders"] == ["eu"]
    assert (tmp_path / "objetivo.yaml.backup").exists()


def test_patch_insere_depois_de_success_statement(
    tmp_path: Path, tpl_obj: Path
) -> None:
    obj = _obj(tmp_path, 'project:\n  success_statement: "ok"\n  name: x\n')
    assert project._patch_objetivo_yaml(obj, tpl_obj).status == "updated"
    dados = yaml.safe_load(obj.read_text(encoding="utf-8"))
    assert dados["project"] == {
        "success_statement": "ok",
        "docstyle": "Google Style Guide",
        "name": "x",
    }


def test_patch_success_statement_em_bloco_continua_yaml_valido(
    tmp_path: Path, tpl_obj: Path
) -> None:
    obj = _obj(
        tmp_path,
        "project:\n"
        "  success_statement: |\n"
        "    Primeira linha do critério.\n"
        "    Segunda linha do critério.\n"
        "  name: x\n",
    )
    assert project._patch_objetivo_yaml(obj, tpl_obj).status == "updated"
    dados = yaml.safe_load(obj.read_text(encoding="utf-8"))
    assert dados["project"]["success_statement"] == (
        "Primeira linha do critério.\nSegunda linha do critério.\n"
    )
    assert dados["project"]["docstyle"] == "Google Style Guide"
    assert dados["project"]["name"] == "x"


def test_patch_objetivo_ilegivel_vira_erro(tmp_path: Path, tpl_obj: Path) -> None:
    item = project._patch_objetivo_yaml(tmp_path / "nao-existe.yaml", tpl_obj)
    assert item.status == "error"
