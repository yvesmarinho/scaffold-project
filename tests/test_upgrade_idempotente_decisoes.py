# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_upgrade_idempotente_decisoes.py
TITULO: Fase 3, parte 2 — upgrade idempotente conforme as decisões D1–D5
DATA: 17/12/2026 09:02
MODIFICADO: 17/12/2026 09:03
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Decisões de 17/12/2026 em
docs/planning/QUESTIONARIO-FASE3-UPGRADE-IDEMPOTENTE-2026-12-16.md:

- D1: dois arquivos (``.copilot-rules.md`` genérico e
  ``.copilot-rules-<projeto>.md``). A consolidação ignora o arquivo oficial do
  projeto; projetos já consolidados voltam ao template, com backup.
- D2: ``updated_at`` só muda quando o upgrade mudou algo, em
  America/Sao_Paulo com offset.
- D3: manifesto do SpecKit que só difere no ``installed_at`` é restaurado e
  o item vira ``skipped``.
- D4: sem ``*secret*``/``*password*``/``*token*`` no merger do
  ``.gitignore``; variantes do vault do Ansible na criação e no upgrade; a
  migração tira os padrões amplos do bloco "Auto-Added by Scaffold".
- D5: ``docs/PROFILE-GUIDE-*.md`` também na criação.

Critério de pronto: o 2º upgrade não muda nenhum arquivo.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
import yaml

from scripts.lib import copilot_rules_consolidate as cons
from scripts.lib import legacy_migrations, project
from scripts.lib.base_templates import load_base_template
from scripts.lib.config import CreatedItem, ProjectConfig
from scripts.lib.file_merge import GitignoreMerger
from scripts.lib.flows import upgrade as upgrade_mod

_ROOT = Path(__file__).resolve().parent.parent
_NOME = "proj-decisoes"
_TPL_RULES = _ROOT / "scaffold" / "templates" / "copilot" / "copilot-rules.md"
_SP = ZoneInfo("America/Sao_Paulo")


def _cfg(tmp_path: Path, nome: str = "proj", ai: str = "copilot") -> ProjectConfig:
    (tmp_path / nome).mkdir(exist_ok=True)
    return ProjectConfig(
        project_name=nome,
        project_title="Proj",
        description="d",
        domain="programming",
        language="python",
        github_repo=None,
        target_dir=tmp_path,
        created_at="2026-12-17T09:00:00-03:00",
        ai_assistant=ai,  # type: ignore[arg-type]
    )


# ===========================================================================
# D1.a — a consolidação ignora o .copilot-rules-<projeto>.md oficial
# ===========================================================================


def _regras(raiz: Path, nome: str, corpo: str) -> Path:
    arq = raiz / nome
    arq.write_text(f"# {nome}\n\n## {corpo}\n\ntexto {corpo}\n", encoding="utf-8")
    return arq


def test_consolidacao_ignora_arquivo_oficial_do_projeto(tmp_path: Path) -> None:
    geral = _regras(tmp_path, ".copilot-rules.md", "Geral")
    do_proj = _regras(tmp_path, ".copilot-rules-proj.md", "Projeto")
    antes = (geral.read_bytes(), do_proj.read_bytes())

    precisa, arquivos = cons.validate_consolidation_needed(
        tmp_path, project_name="proj"
    )
    cons.consolidate_copilot_rules(tmp_path, project_name="proj")

    assert precisa is False
    assert arquivos == [geral]
    assert (geral.read_bytes(), do_proj.read_bytes()) == antes
    assert not (tmp_path / ".backups").exists()


def test_consolidacao_ainda_junta_variantes_legadas(tmp_path: Path) -> None:
    geral = _regras(tmp_path, ".copilot-rules.md", "Geral")
    _regras(tmp_path, ".copilot-strict-rules.md", "Estrita")
    do_proj = _regras(tmp_path, ".copilot-rules-proj.md", "Projeto")

    assert cons.consolidate_copilot_rules(tmp_path, project_name="proj") == geral

    texto = geral.read_text(encoding="utf-8")
    assert "## Estrita" in texto
    assert "## Projeto" not in texto
    assert not (tmp_path / ".copilot-strict-rules.md").exists()
    assert do_proj.exists()


def test_consolidacao_junta_regras_de_outro_nome_de_projeto(tmp_path: Path) -> None:
    """Um ``.copilot-rules-<nome-antigo>.md`` (projeto renomeado) é legado."""
    geral = _regras(tmp_path, ".copilot-rules.md", "Geral")
    _regras(tmp_path, ".copilot-rules-nome-antigo.md", "Antigo")
    _regras(tmp_path, ".copilot-rules-proj.md", "Projeto")

    cons.consolidate_copilot_rules(tmp_path, project_name="proj")

    assert "## Antigo" in geral.read_text(encoding="utf-8")
    assert not (tmp_path / ".copilot-rules-nome-antigo.md").exists()
    assert (tmp_path / ".copilot-rules-proj.md").exists()


def test_consolidacao_sem_nome_de_projeto_mantem_comportamento(tmp_path: Path) -> None:
    geral = _regras(tmp_path, ".copilot-rules.md", "Geral")
    _regras(tmp_path, ".copilot-rules-proj.md", "Projeto")

    cons.consolidate_copilot_rules(tmp_path)

    assert "## Projeto" in geral.read_text(encoding="utf-8")


# ===========================================================================
# D1.b — migração: .copilot-rules.md já consolidado volta ao template
# ===========================================================================

_CONSOLIDADO = (
    "# Regras\n\n"
    "<!-- Consolidado de 2 arquivos: .copilot-rules.md, .copilot-rules-proj.md -->\n"
    "<!-- Consolidado de 2 arquivos: .copilot-rules.md, .copilot-rules-proj.md -->\n\n"
    "## Projeto\n\nregra do projeto\n"
)


def test_migracao_restaura_template_com_backup(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    regras = cfg.project_path / ".copilot-rules.md"
    regras.write_text(_CONSOLIDADO, encoding="utf-8")

    itens = legacy_migrations.restore_consolidated_copilot_rules(cfg, _TPL_RULES)

    assert [i.status for i in itens] == ["updated"]
    assert regras.read_bytes() == _TPL_RULES.read_bytes()
    backups = list(cfg.project_path.glob(".copilot-rules.md*.backup"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == _CONSOLIDADO
    assert backups[0].name in itens[0].message


def test_migracao_ignora_arquivo_sem_marcador(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    regras = cfg.project_path / ".copilot-rules.md"
    regras.write_text("# Regras editadas\n\n## Minha\n\nx\n", encoding="utf-8")

    assert legacy_migrations.restore_consolidated_copilot_rules(cfg, _TPL_RULES) == []
    assert regras.read_text(encoding="utf-8").startswith("# Regras editadas")


def test_migracao_sem_arquivo_nao_faz_nada(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    assert legacy_migrations.restore_consolidated_copilot_rules(cfg, _TPL_RULES) == []


def test_migracao_nao_grava_atraves_de_symlink(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    externo = tmp_path / "shared.md"
    externo.write_text(_CONSOLIDADO, encoding="utf-8")
    (cfg.project_path / ".copilot-rules.md").symlink_to(externo)

    assert legacy_migrations.restore_consolidated_copilot_rules(cfg, _TPL_RULES) == []
    assert externo.read_text(encoding="utf-8") == _CONSOLIDADO


def test_migracao_sem_template_vira_erro_e_preserva_arquivo(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    regras = cfg.project_path / ".copilot-rules.md"
    regras.write_text(_CONSOLIDADO, encoding="utf-8")

    itens = legacy_migrations.restore_consolidated_copilot_rules(
        cfg, tmp_path / "nao-existe.md"
    )

    assert [i.status for i in itens] == ["error"]
    assert regras.read_text(encoding="utf-8") == _CONSOLIDADO


def test_migracao_falha_de_escrita_vira_erro_e_preserva_arquivo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg(tmp_path)
    regras = cfg.project_path / ".copilot-rules.md"
    regras.write_text(_CONSOLIDADO, encoding="utf-8")

    def _falha(*_a: object, **_k: object) -> None:
        raise OSError("disco cheio")

    monkeypatch.setattr(legacy_migrations.shutil, "copyfile", _falha)

    itens = legacy_migrations.restore_consolidated_copilot_rules(cfg, _TPL_RULES)

    assert [i.status for i in itens] == ["error"]
    assert "disco cheio" in itens[0].message
    assert regras.read_text(encoding="utf-8") == _CONSOLIDADO


# ===========================================================================
# D2 — updated_at só com mudança, em America/Sao_Paulo
# ===========================================================================


def test_state_novo_grava_updated_at_com_offset_de_sao_paulo(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)

    project.write_scaffold_state(cfg, profiles_applied=["a"])

    estado = yaml.safe_load(
        (cfg.project_path / ".scaffold-state.yaml").read_text(encoding="utf-8")
    )
    valor = estado["updated_at"]
    quando = valor if isinstance(valor, datetime) else datetime.fromisoformat(valor)
    agora = datetime.now(_SP)
    assert quando.utcoffset() == agora.utcoffset()
    assert not str(valor).endswith("Z")


def test_state_sem_mudanca_nao_e_regravado(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    project.write_scaffold_state(cfg, profiles_applied=["a"])
    arq = cfg.project_path / ".scaffold-state.yaml"
    antes = arq.read_bytes()

    item = project.write_scaffold_state(cfg, profiles_applied=["a"], touch=False)

    assert item.status == "skipped"
    assert arq.read_bytes() == antes


def test_state_sem_touch_mas_com_perfil_novo_mantem_updated_at(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    project.write_scaffold_state(cfg, profiles_applied=["a"])
    arq = cfg.project_path / ".scaffold-state.yaml"
    updated_antes = yaml.safe_load(arq.read_text(encoding="utf-8"))["updated_at"]

    item = project.write_scaffold_state(cfg, profiles_applied=["b"], touch=False)

    estado = yaml.safe_load(arq.read_text(encoding="utf-8"))
    assert item.status == "updated"
    assert estado["profiles_applied"] == ["a", "b"]
    assert estado["updated_at"] == updated_antes


def test_state_com_touch_atualiza_updated_at(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg(tmp_path)
    arq = cfg.project_path / ".scaffold-state.yaml"
    project.write_scaffold_state(cfg, profiles_applied=["a"])
    estado = yaml.safe_load(arq.read_text(encoding="utf-8"))
    estado["updated_at"] = "2020-01-01T00:00:00-03:00"
    arq.write_text(yaml.dump(estado, allow_unicode=True), encoding="utf-8")

    project.write_scaffold_state(cfg, profiles_applied=["a"], touch=True)

    depois = yaml.safe_load(arq.read_text(encoding="utf-8"))["updated_at"]
    assert str(depois) != "2020-01-01T00:00:00-03:00"
    assert not str(depois).startswith("2020-01-01")


def test_state_mantem_target_dir_salvo_que_aponta_para_o_mesmo_projeto(
    tmp_path: Path,
) -> None:
    """A criação grava a pasta-pai e o upgrade, a do projeto: mesmo projeto."""
    cfg = _cfg(tmp_path)
    project.write_scaffold_state(cfg, profiles_applied=["a"])
    arq = cfg.project_path / ".scaffold-state.yaml"
    antes = arq.read_bytes()
    no_projeto = replace(cfg, target_dir=cfg.project_path)

    item = project.write_scaffold_state(no_projeto, profiles_applied=["a"], touch=False)

    assert item.status == "skipped"
    assert arq.read_bytes() == antes


def test_state_troca_target_dir_de_outro_lugar(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    project.write_scaffold_state(cfg, profiles_applied=["a"])
    arq = cfg.project_path / ".scaffold-state.yaml"
    estado = yaml.safe_load(arq.read_text(encoding="utf-8"))
    estado["paths"]["target_dir"] = "/outro/lugar"
    arq.write_text(yaml.dump(estado, allow_unicode=True), encoding="utf-8")

    project.write_scaffold_state(cfg, profiles_applied=["a"], touch=False)

    novo = yaml.safe_load(arq.read_text(encoding="utf-8"))["paths"]["target_dir"]
    assert novo == str(cfg.target_dir)


def test_state_ilegivel_sem_touch_e_regravado(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    arq = cfg.project_path / ".scaffold-state.yaml"
    arq.write_text("{: isto não é yaml", encoding="utf-8")

    item = project.write_scaffold_state(cfg, profiles_applied=["a"], touch=False)

    assert item.status in {"created", "updated"}
    assert yaml.safe_load(arq.read_text(encoding="utf-8"))["profiles_applied"] == ["a"]


def test_state_falha_de_escrita_vira_erro(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg(tmp_path)

    def _falha(*_a: object, **_k: object) -> int:
        raise OSError("somente leitura")

    monkeypatch.setattr(Path, "write_text", _falha)

    item = project.write_scaffold_state(cfg, profiles_applied=["a"])

    assert item.status == "error"
    assert "somente leitura" in item.message


# ===========================================================================
# D3 — manifesto do SpecKit que só muda o installed_at
# ===========================================================================


def _manifesto(
    versao: str = "1.5.2.dev0", quando: str = "2026-12-16T10:00:00+00:00"
) -> str:
    return json.dumps(
        {
            "integration": "copilot",
            "version": versao,
            "installed_at": quando,
            "files": {".github/agents/a.md": "abc"},
        },
        indent=2,
    )


def _specify_fake(raiz: Path, conteudo: str | None, codigo: int = 0) -> Any:
    def _run(cmd: list[str], **_k: object) -> subprocess.CompletedProcess[str]:
        if conteudo is not None:
            pasta = raiz / ".specify" / "integrations"
            pasta.mkdir(parents=True, exist_ok=True)
            (pasta / "copilot.manifest.json").write_text(conteudo, encoding="utf-8")
        return subprocess.CompletedProcess(cmd, codigo, stdout="", stderr="falhou")

    return _run


def _com_manifesto(cfg: ProjectConfig, conteudo: str) -> Path:
    pasta = cfg.project_path / ".specify" / "integrations"
    pasta.mkdir(parents=True, exist_ok=True)
    arq = pasta / "copilot.manifest.json"
    arq.write_text(conteudo, encoding="utf-8")
    return arq


def test_specify_so_com_installed_at_novo_restaura_e_e_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg(tmp_path)
    arq = _com_manifesto(cfg, _manifesto())
    antes = arq.read_bytes()
    novo = _manifesto(quando="2026-12-17T12:00:00+00:00")
    monkeypatch.setattr(
        project.subprocess, "run", _specify_fake(cfg.project_path, novo)
    )

    itens = project.run_speckit_init(cfg)

    assert [i.status for i in itens] == ["skipped"]
    assert arq.read_bytes() == antes


def test_specify_com_versao_nova_mantem_manifesto_novo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg(tmp_path)
    arq = _com_manifesto(cfg, _manifesto())
    novo = _manifesto(versao="1.6.0", quando="2026-12-17T12:00:00+00:00")
    monkeypatch.setattr(
        project.subprocess, "run", _specify_fake(cfg.project_path, novo)
    )

    itens = project.run_speckit_init(cfg)

    assert [i.status for i in itens] == ["created"]
    assert arq.read_text(encoding="utf-8") == novo


def test_specify_sem_manifesto_anterior_e_created(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg(tmp_path)
    monkeypatch.setattr(
        project.subprocess, "run", _specify_fake(cfg.project_path, _manifesto())
    )

    itens = project.run_speckit_init(cfg)

    assert [i.status for i in itens] == ["created"]


def test_specify_com_manifesto_anterior_invalido_e_created(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg(tmp_path)
    arq = _com_manifesto(cfg, "{não é json")
    novo = _manifesto()
    monkeypatch.setattr(
        project.subprocess, "run", _specify_fake(cfg.project_path, novo)
    )

    itens = project.run_speckit_init(cfg)

    assert [i.status for i in itens] == ["created"]
    assert arq.read_text(encoding="utf-8") == novo


def test_specify_que_falha_nao_restaura_e_e_erro(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg(tmp_path)
    _com_manifesto(cfg, _manifesto())
    novo = _manifesto(quando="2026-12-17T12:00:00+00:00")
    monkeypatch.setattr(
        project.subprocess, "run", _specify_fake(cfg.project_path, novo, codigo=1)
    )

    itens = project.run_speckit_init(cfg)

    assert [i.status for i in itens] == ["error"]


def test_specify_com_manifesto_novo_ilegivel_e_created(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg(tmp_path)
    _com_manifesto(cfg, _manifesto())
    monkeypatch.setattr(
        project.subprocess, "run", _specify_fake(cfg.project_path, "{quebrado")
    )

    itens = project.run_speckit_init(cfg)

    assert [i.status for i in itens] == ["created"]


# ===========================================================================
# D4 — .gitignore: sem padrões amplos, com as variantes do vault
# ===========================================================================

_AMPLOS = ("*secret*", "*password*", "*token*")
_VAULT = (
    ".vault_pass",
    ".vault_pass*",
    ".vault_password*",
    "vault_pass.txt",
    "*.vault_pass",
)


def _linhas(texto: str) -> set[str]:
    return {ln.strip() for ln in texto.splitlines() if ln.strip()}


def test_merger_nao_tem_padroes_amplos() -> None:
    assert not set(_AMPLOS) & set(GitignoreMerger.CRITICAL_PATTERNS)


def test_merger_tem_variantes_do_vault() -> None:
    assert set(_VAULT) <= set(GitignoreMerger.CRITICAL_PATTERNS)


def test_gitignore_da_criacao_tem_todos_os_padroes_do_merger() -> None:
    criacao = _linhas(load_base_template("gitignore.tmpl"))
    faltando = [
        p
        for p in GitignoreMerger.CRITICAL_PATTERNS + GitignoreMerger.TRAILING_PATTERNS
        if p not in criacao
    ]
    assert faltando == []


def test_merger_sobre_gitignore_da_criacao_e_skipped(tmp_path: Path) -> None:
    arq = tmp_path / ".gitignore"
    arq.write_text(load_base_template("gitignore.tmpl"), encoding="utf-8")
    antes = arq.read_bytes()

    item = GitignoreMerger().merge(arq, "", interactive=False)

    assert item.status == "skipped"
    assert arq.read_bytes() == antes


_BLOCO_ANTIGO = (
    "# === Enterprise Template Security (Auto-Added by Scaffold) ===\n"
    "# CRITICAL: Never commit credentials, tokens, or keys\n"
    "# Added: 2026-12-10 10:00:00\n"
    ".vault_pass\n"
    "*secret*\n"
    "*password*\n"
    "*token*\n"
    "\n"
    "# === Original Content Below ===\n"
)


def test_migracao_tira_padroes_amplos_so_do_bloco_auto_added(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    arq = cfg.project_path / ".gitignore"
    original = "# Meus\n*token*\nnode_modules/\n"
    arq.write_text(_BLOCO_ANTIGO + original, encoding="utf-8")

    itens = legacy_migrations.remove_broad_gitignore_patterns(cfg)

    texto = arq.read_text(encoding="utf-8")
    assert [i.status for i in itens] == ["updated"]
    bloco, _, resto = texto.partition("# === Original Content Below ===\n")
    assert not set(_AMPLOS) & _linhas(bloco)
    assert ".vault_pass" in _linhas(bloco)
    assert resto == original  # padrão escrito pelo usuário fica


def test_migracao_trata_varios_blocos_auto_added(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    arq = cfg.project_path / ".gitignore"
    arq.write_text(_BLOCO_ANTIGO + _BLOCO_ANTIGO + "dist/\n", encoding="utf-8")

    legacy_migrations.remove_broad_gitignore_patterns(cfg)

    assert not set(_AMPLOS) & _linhas(arq.read_text(encoding="utf-8"))


def test_migracao_sem_bloco_nao_mexe(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    arq = cfg.project_path / ".gitignore"
    arq.write_text("*token*\n", encoding="utf-8")

    assert legacy_migrations.remove_broad_gitignore_patterns(cfg) == []
    assert arq.read_text(encoding="utf-8") == "*token*\n"


def test_migracao_bloco_ja_limpo_nao_mexe(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    arq = cfg.project_path / ".gitignore"
    limpo = _BLOCO_ANTIGO.replace("*secret*\n*password*\n*token*\n", "")
    arq.write_text(limpo, encoding="utf-8")

    assert legacy_migrations.remove_broad_gitignore_patterns(cfg) == []
    assert arq.read_text(encoding="utf-8") == limpo


def test_migracao_sem_gitignore_nao_faz_nada(tmp_path: Path) -> None:
    assert legacy_migrations.remove_broad_gitignore_patterns(_cfg(tmp_path)) == []


def test_migracao_gitignore_ilegivel_vira_erro(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg(tmp_path)
    (cfg.project_path / ".gitignore").write_text(_BLOCO_ANTIGO, encoding="utf-8")

    def _falha(*_a: object, **_k: object) -> str:
        raise OSError("sem permissão")

    monkeypatch.setattr(Path, "read_text", _falha)

    itens = legacy_migrations.remove_broad_gitignore_patterns(cfg)

    assert [i.status for i in itens] == ["error"]
    assert "sem permissão" in itens[0].message


# ===========================================================================
# Integração: criação = upgrade, e o 2º upgrade não muda nenhum arquivo
# ===========================================================================


def _gerar(base: Path) -> Path:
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


@pytest.fixture(scope="module")
def projeto_base(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _gerar(tmp_path_factory.mktemp("upgrade-decisoes"))


def _hashes(raiz: Path) -> dict[str, str]:
    return {
        str(p.relative_to(raiz)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(raiz.rglob("*"))
        if p.is_file()
        and not p.is_symlink()
        and ".git" not in p.relative_to(raiz).parts
    }


def _diff(antes: dict[str, str], depois: dict[str, str]) -> list[str]:
    return sorted(
        k for k in antes.keys() | depois.keys() if antes.get(k) != depois.get(k)
    )


def _upgrade(alvo: Path, monkeypatch: pytest.MonkeyPatch) -> list[CreatedItem]:
    capturado: list[CreatedItem] = []

    def _resumo(results: list[CreatedItem], **_k: object) -> None:
        capturado.extend(results)

    monkeypatch.setattr(upgrade_mod, "print_final_summary", _resumo)
    args = argparse.Namespace(
        target_dir=str(alvo),
        force=False,
        ci=True,
        json_output=False,
        dry_run=False,
        no_log=True,
        log_dir=None,
    )
    assert upgrade_mod.flow_upgrade(args) == 0
    return capturado


def test_criacao_gera_o_guia_de_perfis(projeto_base: Path) -> None:
    assert list((projeto_base / "docs").glob("PROFILE-GUIDE-*.md"))


def test_criacao_mantem_os_dois_arquivos_de_regras(projeto_base: Path) -> None:
    assert (projeto_base / ".copilot-rules.md").is_file()
    assert (projeto_base / f".copilot-rules-{_NOME}.md").is_file()


@pytest.mark.skipif(shutil.which("specify") is None, reason="specify fora do PATH")
def test_primeiro_e_segundo_upgrade_nao_mudam_nenhum_arquivo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Gerado no lugar: copiado para outra pasta, o 1º upgrade corrige com
    # razão o paths.target_dir do state.
    alvo = _gerar(tmp_path)

    h0 = _hashes(alvo)
    _upgrade(alvo, monkeypatch)
    h1 = _hashes(alvo)
    segundo = _upgrade(alvo, monkeypatch)
    h2 = _hashes(alvo)

    assert _diff(h0, h1) == [], "1º upgrade: " + ", ".join(_diff(h0, h1))
    assert _diff(h1, h2) == [], "2º upgrade: " + ", ".join(_diff(h1, h2))
    assert upgrade_mod._alterados(segundo) == []
    assert (alvo / f".copilot-rules-{_NOME}.md").is_file()


def test_upgrade_de_projeto_ja_consolidado_volta_aos_dois_arquivos(
    projeto_base: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    alvo = tmp_path / _NOME
    shutil.copytree(projeto_base, alvo, symlinks=True)
    monkeypatch.setattr(project, "run_speckit_init", lambda _cfg: [])
    (alvo / f".copilot-rules-{_NOME}.md").unlink()
    (alvo / ".copilot-rules.md").write_text(_CONSOLIDADO, encoding="utf-8")

    itens = _upgrade(alvo, monkeypatch)

    assert (alvo / ".copilot-rules.md").read_bytes() == _TPL_RULES.read_bytes()
    assert (alvo / f".copilot-rules-{_NOME}.md").is_file()
    assert list(alvo.glob(".copilot-rules.md*.backup"))
    assert not [
        i for i in itens if i.status == "merged" and i.path.name == ".copilot-rules.md"
    ]
