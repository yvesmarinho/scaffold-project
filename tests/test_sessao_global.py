# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_sessao_global.py
TITULO: Sessão é global: o scaffold não instala mais nada de sessão e limpa no upgrade
DATA: 08/12/2026 15:52
MODIFICADO: 08/12/2026 15:53
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Fase vermelha (ADR-007). O gerenciamento de sessão passou para o nível global
do Claude Code (obsidian-claude-system: ``ocs hook``, ``ocs sessao contexto``,
``/close-session``). Decisões do dono do projeto em 08/12/2026:

- o scaffold deixa de instalar comandos, scripts, libs, skills e agente de
  sessão, e o ``--upgrade`` remove os que existirem;
- ``docs/SESSIONS/`` e ``.session-time/history.csv`` ficam (só sai o mecanismo);
- o lado Copilot (prompts, skills e agente de sessão) também sai.

HISTÓRICO:
    08/12/2026 15:52 - 1.0.0 - Criação (fase vermelha).
    08/12/2026 16:20 - 1.1.0 - Scripts de versões antigas do scaffold (session-validate,
        -search, -index, -chat e lib session_docs), vistos nos projetos reais.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from scripts.lib import legacy_migrations, project

_ROOT = Path(__file__).resolve().parent.parent
_TEMPLATES = _ROOT / "scaffold" / "templates"

# Tudo que um projeto antigo pode ter de sessão (nomes reais vistos nos projetos)
_LEGADO = (
    ".claude/commands/session-start..md",
    ".claude/commands/session-start.md",
    ".claude/commands/session-end..md",
    ".claude/commands/session-end.md",
    ".claude/commands/session-start-first..md",
    ".claude/commands/session-manager..md",
    "scripts/session-manager.py",
    "scripts/session-time-tracker.py",
    "scripts/lib/session_context.py",
    "scripts/lib/session_security.py",
    "scripts/lib/git_session.py",
    "scripts/lib/session_workflow.py",
    # versões antigas do scaffold (17 projetos ainda têm)
    "scripts/session-validate.py",
    "scripts/session-search.py",
    "scripts/session-index.py",
    "scripts/session-chat.py",
    "scripts/lib/session_docs.py",
    ".session-time/README.md",
    ".session-time/current.json",
    ".github/prompts/session-start.prompt.md",
    ".github/prompts/session-end.prompt.md",
    ".github/agents/session-manager.agent.md",
    ".github/skills/session-start/SKILL.md",
    ".github/skills/session-end/SKILL.md",
    ".github/skills/session-start-first/SKILL.md",
    ".claude/commands-removed-backup/session-start.md",
)

# O que fica: histórico, outros comandos, libs que não são de sessão
_FICA = (
    ".session-time/history.csv",
    "docs/SESSIONS/2026-11-01/DAILY_ACTIVITIES_2026-11-01.md",
    ".claude/commands/speckit.plan..md",
    ".claude/commands/meu-comando.md",
    "scripts/lib/git_validators.py",
    "scripts/lib/memory.py",
    "scripts/mem_save.py",
    ".github/prompts/speckit.plan.prompt.md",
    ".github/agents/debug.agent.md",
    ".github/skills/devops-security/SKILL.md",
)


def _criar(raiz: Path, caminhos: tuple[str, ...]) -> None:
    for rel in caminhos:
        alvo = raiz / rel
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(f"conteúdo de {rel}\n", encoding="utf-8")


@pytest.fixture
def projeto_antigo(make_project_config):
    cfg = make_project_config("programming", "python")
    _criar(cfg.project_path, _LEGADO + _FICA)
    return cfg


# ---------------------------------------------------------------------------
# Remoção no upgrade
# ---------------------------------------------------------------------------


def test_projeto_sem_legado_nada_muda(make_project_config):
    cfg = make_project_config("programming", "python")
    _criar(cfg.project_path, _FICA)

    assert legacy_migrations.remove_legacy_session_files(cfg) == []
    for rel in _FICA:
        assert (cfg.project_path / rel).is_file(), rel


def test_remove_todo_o_legado_de_sessao(projeto_antigo):
    itens = legacy_migrations.remove_legacy_session_files(projeto_antigo)

    raiz = projeto_antigo.project_path
    for rel in _LEGADO:
        assert not (raiz / rel).exists(), f"ainda existe: {rel}"
    assert all(item.status == "removed" for item in itens)
    assert {item.path for item in itens} >= {
        raiz / ".claude/commands/session-start..md"
    }


def test_pastas_de_sessao_vazias_saem(projeto_antigo):
    legacy_migrations.remove_legacy_session_files(projeto_antigo)

    raiz = projeto_antigo.project_path
    for pasta in (
        ".github/skills/session-start",
        ".github/skills/session-end",
        ".github/skills/session-start-first",
        ".claude/commands-removed-backup",
    ):
        assert not (raiz / pasta).exists(), pasta


def test_historico_e_docs_sessions_ficam(projeto_antigo):
    legacy_migrations.remove_legacy_session_files(projeto_antigo)

    raiz = projeto_antigo.project_path
    for rel in _FICA:
        assert (raiz / rel).is_file(), f"removido indevidamente: {rel}"
    assert (raiz / ".session-time").is_dir()


def test_idempotente(projeto_antigo):
    legacy_migrations.remove_legacy_session_files(projeto_antigo)
    assert legacy_migrations.remove_legacy_session_files(projeto_antigo) == []


def test_symlink_sai_sem_apagar_o_alvo(make_project_config, tmp_path):
    cfg = make_project_config("programming", "python")
    alvo = tmp_path / "fora" / "session-manager.py"
    alvo.parent.mkdir()
    alvo.write_text("original\n", encoding="utf-8")
    link = cfg.project_path / "scripts" / "session-manager.py"
    link.parent.mkdir(parents=True)
    link.symlink_to(alvo)

    itens = legacy_migrations.remove_legacy_session_files(cfg)

    assert not link.is_symlink()
    assert alvo.read_text(encoding="utf-8") == "original\n"
    assert [item.status for item in itens] == ["removed"]


def test_symlink_quebrado_tambem_sai(make_project_config, tmp_path):
    cfg = make_project_config("programming", "python")
    link = cfg.project_path / "scripts" / "session-time-tracker.py"
    link.parent.mkdir(parents=True)
    link.symlink_to(tmp_path / "nao-existe.py")

    legacy_migrations.remove_legacy_session_files(cfg)

    assert not link.is_symlink()


def test_pasta_de_skill_de_sessao_nao_segue_symlink(make_project_config, tmp_path):
    cfg = make_project_config("programming", "python")
    fora = tmp_path / "skills-compartilhadas"
    (fora / "SKILL.md").parent.mkdir(parents=True)
    (fora / "SKILL.md").write_text("compartilhada\n", encoding="utf-8")
    link = cfg.project_path / ".github" / "skills" / "session-start"
    link.parent.mkdir(parents=True)
    link.symlink_to(fora, target_is_directory=True)

    legacy_migrations.remove_legacy_session_files(cfg)

    assert not link.is_symlink()
    assert (fora / "SKILL.md").read_text(encoding="utf-8") == "compartilhada\n"


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignora permissões")
def test_sem_permissao_registra_erro_e_continua(projeto_antigo):
    raiz = projeto_antigo.project_path
    bloqueada = raiz / "scripts"
    bloqueada.chmod(0o555)
    try:
        itens = legacy_migrations.remove_legacy_session_files(projeto_antigo)
    finally:
        bloqueada.chmod(0o755)

    erros = [item for item in itens if item.status == "error"]
    assert {item.path.name for item in erros} == {
        "session-manager.py",
        "session-time-tracker.py",
        "session-validate.py",
        "session-search.py",
        "session-index.py",
        "session-chat.py",
    }
    assert all("PermissionError" in item.message for item in erros)
    # o resto do lote seguiu
    assert not (raiz / ".claude/commands/session-start..md").exists()
    assert not (raiz / "scripts/lib/session_workflow.py").exists()


def test_nao_sai_da_raiz_do_projeto(make_project_config, tmp_path):
    cfg = make_project_config("programming", "python")
    vizinho = tmp_path / "scripts" / "session-manager.py"
    vizinho.parent.mkdir(parents=True)
    vizinho.write_text("de outro projeto\n", encoding="utf-8")

    legacy_migrations.remove_legacy_session_files(cfg)

    assert vizinho.is_file()


def test_pasta_pai_symlink_para_fora_nao_e_tocada(make_project_config, tmp_path):
    cfg = make_project_config("programming", "python")
    compartilhada = tmp_path / "comandos-compartilhados"
    compartilhada.mkdir()
    (compartilhada / "session-start.md").write_text("de todos\n", encoding="utf-8")
    (cfg.project_path / ".claude").mkdir()
    (cfg.project_path / ".claude" / "commands").symlink_to(
        compartilhada, target_is_directory=True
    )

    itens = legacy_migrations.remove_legacy_session_files(cfg)

    assert (compartilhada / "session-start.md").is_file()
    assert [item.status for item in itens] == ["skipped"]
    assert "fora do projeto" in itens[0].message


def test_upgrade_chama_a_limpeza():
    fonte = (_ROOT / "scripts" / "lib" / "flows" / "upgrade.py").read_text(
        encoding="utf-8"
    )
    assert "legacy_migrations.remove_legacy_session_files(cfg)" in fonte


# ---------------------------------------------------------------------------
# Geração: nada de sessão
# ---------------------------------------------------------------------------


def test_project_nao_expoe_mais_copias_de_sessao():
    assert not hasattr(project, "copy_session_scripts")
    assert not hasattr(project, "copy_session_libs")
    assert not hasattr(project, "_SESSION_SKILLS")
    assert not any("session" in rel for rel in project.RUNTIME_FILES)


def test_base_sem_session_time():
    assert ".session-time" not in project.DIRS_BASE
    assert not any(rel.startswith(".session-time") for rel, _ in project.FILES_BASE)


def test_templates_sem_arquivos_de_sessao():
    sobras = sorted(
        str(caminho.relative_to(_TEMPLATES))
        for caminho in _TEMPLATES.rglob("*")
        if "session" in caminho.name.lower() and "__pycache__" not in caminho.parts
    )
    assert sobras == []


def test_copy_claude_config_nao_cria_comando_de_sessao(make_project_config):
    cfg = make_project_config("programming", "python")
    project.copy_claude_config(cfg)

    comandos = cfg.project_path / ".claude" / "commands"
    assert not list(comandos.glob("session-*")) if comandos.exists() else True


@pytest.mark.parametrize("assistente", ["claude", "copilot", "both"])
def test_copy_custom_agents_nao_cria_sessao(make_project_config, assistente):
    cfg = make_project_config("programming", "python")
    cfg.ai_assistant = assistente
    project.copy_custom_agents(cfg)

    github = cfg.project_path / ".github"
    assert not (github / "agents" / "session-manager.agent.md").exists()
    assert (
        not list((github / "skills").glob("session-*"))
        if (github / "skills").exists()
        else True
    )


def test_instrucoes_geradas_nao_citam_session_manager():
    for rel in (
        "copilot/copilot-rules.md",
        "base/docs/PROJECT_CREATION_SUMMARY.md.tmpl",
        "base/claude/CLAUDE.md.tmpl",
    ):
        texto = (_TEMPLATES / rel).read_text(encoding="utf-8")
        assert "session-manager" not in texto, rel
        assert "session-start" not in texto, rel
        assert "session-end" not in texto, rel
        assert ".session-time" not in texto, rel
    gitignore = (_TEMPLATES / "base" / "gitignore.tmpl").read_text(encoding="utf-8")
    assert "!.session-time/README.md" not in gitignore
    # history.csv local de projetos antigos continua fora do git
    assert ".session-time/" in gitignore
    fonte = (_ROOT / "scripts" / "lib" / "templates.py").read_text(encoding="utf-8")
    assert "session-manager" not in fonte
