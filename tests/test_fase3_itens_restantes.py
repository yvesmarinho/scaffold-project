# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_fase3_itens_restantes.py
TITULO: Fase 3 — itens restantes do --upgrade confiável
DATA: 17/12/2026 10:20
MODIFICADO: 17/12/2026 12:09
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Itens de docs/planning/PLANO-ACAO-CONCLUSAO-2026-12-16.md (Fase 3) e de
docs/bugs/VALIDACAO-upgrade-projetos-antigos-2026-12-15.md:

- achado 4: SpecKit do Copilot em modo legado (``invoke_separator: "."``);
  cada upgrade recriava ``.github/prompts/`` e mais um ``prompts.bak-*``.
  O ``specify`` passa a receber ``--skills``, e os
  ``.github/agents/speckit.*.agent.md`` órfãos vão para
  ``.github/agents.bak-<carimbo>/`` (decisão de 17/12/2026);
- item 5 (D4 do plano): ``.backups/``, ``.github/prompts.bak-*`` e
  ``.github/agents.bak-*`` no ``.gitignore``;
- item 6: ``scaffold_version`` do state é o ``SCAFFOLD_VERSION``;
- achado 7: o validador reprovava projetos TypeScript.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
from datetime import datetime
from pathlib import Path
from types import ModuleType
from zoneinfo import ZoneInfo

import pytest
import yaml

from scripts.lib import legacy_migrations, project
from scripts.lib.base_templates import load_base_template
from scripts.lib.config import SCAFFOLD_VERSION, ProjectConfig
from scripts.lib.file_merge import GitignoreMerger

_ROOT = Path(__file__).resolve().parent.parent
_SP = ZoneInfo("America/Sao_Paulo")
_INSTANTE = datetime(2026, 12, 17, 10, 20, 0, tzinfo=_SP)


def _cfg(tmp_path: Path, ai: str = "copilot", lang: str = "python") -> ProjectConfig:
    (tmp_path / "proj").mkdir(exist_ok=True)
    return ProjectConfig(
        project_name="proj",
        project_title="Proj",
        description="d",
        domain="programming",
        language=lang,  # type: ignore[arg-type]
        github_repo=None,
        target_dir=tmp_path,
        created_at="2026-12-17T10:00:00-03:00",
        ai_assistant=ai,  # type: ignore[arg-type]
    )


def _arquivo(raiz: Path, rel: str, texto: str = "x") -> Path:
    arq = raiz / rel
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(texto, encoding="utf-8")
    return arq


def _manifesto_bytes(arquivos: list[str]) -> bytes:
    return json.dumps(
        {
            "integration": "copilot",
            "version": "1.5.2",
            "files": dict.fromkeys(arquivos, "abc"),
        }
    ).encode("utf-8")


_LEGADO = [
    ".github/agents/speckit.plan.agent.md",
    ".github/agents/speckit.tasks.agent.md",
    ".github/prompts/speckit.plan.prompt.md",
]
_SKILLS = [
    ".github/skills/speckit-plan/SKILL.md",
    ".github/skills/speckit-tasks/SKILL.md",
]


def _cenario_legado(cfg: ProjectConfig) -> dict[Path, bytes]:
    """Projeto com o manifesto antigo (agents + prompts) e o novo (skills)."""
    raiz = cfg.project_path
    for rel in _LEGADO + _SKILLS:
        _arquivo(raiz, rel)
    _arquivo(raiz, ".github/agents/meu-agent.agent.md", "customizado")
    manifesto = raiz / ".specify" / "integrations" / "copilot.manifest.json"
    manifesto.parent.mkdir(parents=True, exist_ok=True)
    manifesto.write_bytes(_manifesto_bytes(_SKILLS))
    return {manifesto: _manifesto_bytes(_LEGADO)}


# ===========================================================================
# Achado 4 — specify com --skills e agents órfãos arquivados
# ===========================================================================


def test_specify_do_copilot_recebe_skills(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg(tmp_path, ai="copilot")
    comandos: list[list[str]] = []

    def _run(cmd: list[str], **_k: object) -> subprocess.CompletedProcess[str]:
        comandos.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(project.subprocess, "run", _run)

    project.run_speckit_init(cfg)

    assert comandos and "--integration-options=--skills" in comandos[0]


def test_agents_orfaos_vao_para_backup(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    antes = _cenario_legado(cfg)
    raiz = cfg.project_path

    itens = legacy_migrations.archive_orphan_speckit_agents(cfg, antes, now=_INSTANTE)

    backup = raiz / ".github" / "agents.bak-20261217-102000"
    assert [i.status for i in itens] == ["updated"]
    assert sorted(p.name for p in backup.iterdir()) == [
        "speckit.plan.agent.md",
        "speckit.tasks.agent.md",
    ]
    assert not (raiz / ".github/agents/speckit.plan.agent.md").exists()
    assert (raiz / ".github/agents/meu-agent.agent.md").read_text() == "customizado"
    # prompts ficam para archive_legacy_prompts; skills não são tocadas
    assert (raiz / ".github/prompts/speckit.plan.prompt.md").exists()
    assert all((raiz / rel).exists() for rel in _SKILLS)
    assert backup.name in itens[0].message


def test_agents_do_scaffold_antigo_que_duplicam_skills_vao_para_backup(
    tmp_path: Path,
) -> None:
    """Projetos da v1.7.1: agents speckit.* copiados pelo scaffold, sem manifesto."""
    cfg = _cfg(tmp_path)
    raiz = cfg.project_path
    for rel in _SKILLS:
        _arquivo(raiz, rel)
    _arquivo(raiz, ".github/agents/speckit.plan.agent.md")
    _arquivo(raiz, ".github/agents/speckit.tasks.agent.md")
    _arquivo(raiz, ".github/agents/speckit.sem-skill.agent.md")
    _arquivo(raiz, ".github/agents/meu-agent.agent.md", "customizado")
    manifesto = _arquivo(raiz, ".specify/integrations/copilot.manifest.json")
    manifesto.write_bytes(_manifesto_bytes(_SKILLS))

    itens = legacy_migrations.archive_orphan_speckit_agents(cfg, {}, now=_INSTANTE)

    backup = raiz / ".github" / "agents.bak-20261217-102000"
    assert [i.status for i in itens] == ["updated"]
    assert sorted(p.name for p in backup.iterdir()) == [
        "speckit.plan.agent.md",
        "speckit.tasks.agent.md",
    ]
    assert (raiz / ".github/agents/speckit.sem-skill.agent.md").exists()
    assert (raiz / ".github/agents/meu-agent.agent.md").exists()


def test_skill_fora_do_manifesto_nao_arquiva_agent(tmp_path: Path) -> None:
    """Skill copiada à mão (fora do manifesto) não autoriza mover o agent."""
    cfg = _cfg(tmp_path)
    raiz = cfg.project_path
    _arquivo(raiz, ".github/skills/speckit-plan/SKILL.md")
    _arquivo(raiz, ".github/agents/speckit.plan.agent.md")
    manifesto = _arquivo(raiz, ".specify/integrations/copilot.manifest.json")
    manifesto.write_bytes(_manifesto_bytes([]))

    assert legacy_migrations.archive_orphan_speckit_agents(cfg, {}, now=_INSTANTE) == []


def test_segunda_chamada_nao_arquiva_de_novo(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    antes = _cenario_legado(cfg)
    legacy_migrations.archive_orphan_speckit_agents(cfg, antes, now=_INSTANTE)
    manifesto = next(iter(antes))

    itens = legacy_migrations.archive_orphan_speckit_agents(
        cfg, {manifesto: manifesto.read_bytes()}, now=_INSTANTE
    )

    assert itens == []


def test_agent_ainda_no_manifesto_novo_fica(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    antes = _cenario_legado(cfg)
    manifesto = next(iter(antes))
    manifesto.write_bytes(
        _manifesto_bytes([*_SKILLS, ".github/agents/speckit.plan.agent.md"])
    )

    legacy_migrations.archive_orphan_speckit_agents(cfg, antes, now=_INSTANTE)

    assert (cfg.project_path / ".github/agents/speckit.plan.agent.md").exists()
    assert not (cfg.project_path / ".github/agents/speckit.tasks.agent.md").exists()


def test_sem_manifesto_nenhum_nao_faz_nada(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    _cenario_legado(cfg)
    next(iter(_cenario_legado(cfg))).unlink()
    assert legacy_migrations.archive_orphan_speckit_agents(cfg, {}, now=_INSTANTE) == []


@pytest.mark.parametrize("quebrado", ["depois"])
def test_manifesto_invalido_nao_arquiva(tmp_path: Path, quebrado: str) -> None:
    cfg = _cfg(tmp_path)
    antes = _cenario_legado(cfg)
    manifesto = next(iter(antes))
    if quebrado == "antes":
        antes = {manifesto: b"{quebrado"}
    else:
        manifesto.write_bytes(b"[1, 2]")

    assert (
        legacy_migrations.archive_orphan_speckit_agents(cfg, antes, now=_INSTANTE) == []
    )
    assert (cfg.project_path / ".github/agents/speckit.plan.agent.md").exists()


def test_manifesto_novo_removido_nao_arquiva(tmp_path: Path) -> None:
    """Sem o manifesto novo não dá para saber o que saiu: nada é movido."""
    cfg = _cfg(tmp_path)
    antes = _cenario_legado(cfg)
    next(iter(antes)).unlink()

    assert (
        legacy_migrations.archive_orphan_speckit_agents(cfg, antes, now=_INSTANTE) == []
    )


def test_caminho_fora_de_github_agents_e_ignorado(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    raiz = cfg.project_path
    _arquivo(tmp_path, "fora.agent.md")
    _arquivo(raiz, "docs/speckit.x.agent.md")
    manifesto = _arquivo(raiz, ".specify/integrations/copilot.manifest.json")
    manifesto.write_bytes(_manifesto_bytes([]))
    antes = {
        manifesto: _manifesto_bytes(
            [
                "../fora.agent.md",
                "docs/speckit.x.agent.md",
                ".github/agents/../../fora.agent.md",
            ]
        )
    }

    assert (
        legacy_migrations.archive_orphan_speckit_agents(cfg, antes, now=_INSTANTE) == []
    )
    assert (tmp_path / "fora.agent.md").exists()
    assert (raiz / "docs/speckit.x.agent.md").exists()


def test_agent_symlink_nao_e_movido(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    antes = _cenario_legado(cfg)
    alvo = cfg.project_path / ".github/agents/speckit.plan.agent.md"
    alvo.unlink()
    alvo.symlink_to(tmp_path / "externo.md")

    legacy_migrations.archive_orphan_speckit_agents(cfg, antes, now=_INSTANTE)

    assert alvo.is_symlink()


def test_falha_ao_mover_vira_erro_e_preserva(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _cfg(tmp_path)
    antes = _cenario_legado(cfg)

    def _falha(*_a: object, **_k: object) -> None:
        raise OSError("sem espaço")

    monkeypatch.setattr(legacy_migrations.shutil, "move", _falha)

    itens = legacy_migrations.archive_orphan_speckit_agents(cfg, antes, now=_INSTANTE)

    assert [i.status for i in itens] == ["error"]
    assert "sem espaço" in itens[0].message
    assert (cfg.project_path / ".github/agents/speckit.plan.agent.md").exists()


# ===========================================================================
# Item 5 — backups do upgrade no .gitignore (D4 do plano)
# ===========================================================================

_BACKUPS = (".backups/", ".github/prompts.bak-*", ".github/agents.bak-*")


def _padroes(texto: str) -> set[str]:
    return {
        ln.strip() for ln in texto.splitlines() if ln.strip() and not ln.startswith("#")
    }


def test_gitignore_da_criacao_ignora_os_backups_do_upgrade() -> None:
    assert set(_BACKUPS) <= _padroes(load_base_template("gitignore.tmpl"))


def test_merger_acrescenta_os_backups_no_fim(tmp_path: Path) -> None:
    arq = tmp_path / ".gitignore"
    seguranca = "\n".join(GitignoreMerger.CRITICAL_PATTERNS)
    arq.write_text(seguranca + "\n*.backup\n", encoding="utf-8")

    item = GitignoreMerger().merge(arq, "", interactive=False)
    texto = arq.read_text(encoding="utf-8")

    assert item.status == "created"
    assert set(_BACKUPS) <= _padroes(texto)
    assert texto.startswith(seguranca)
    assert GitignoreMerger().merge(arq, "", interactive=False).status == "skipped"


# ===========================================================================
# Item 6 — scaffold_version
# ===========================================================================


def test_state_grava_a_versao_do_scaffold(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)

    project.write_scaffold_state(cfg, profiles_applied=["a"])

    estado = yaml.safe_load(
        (cfg.project_path / ".scaffold-state.yaml").read_text(encoding="utf-8")
    )
    assert estado["scaffold_version"] == SCAFFOLD_VERSION


# ===========================================================================
# Achado 7 — validador e projetos TypeScript
# ===========================================================================


def _validador() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "validate_workspace_upgrade",
        _ROOT / "scripts" / "validate_workspace_upgrade.py",
    )
    assert spec and spec.loader
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _resultado_settings(tmp_path: Path, lang: str, settings: dict) -> bool:
    raiz = tmp_path / "ws"
    _arquivo(raiz, ".vscode/settings.json", json.dumps(settings))
    _arquivo(
        raiz,
        ".scaffold-state.yaml",
        yaml.dump({"project": {"name": "ws", "language": lang}}),
    )
    suite = _validador().validate_critical_files(raiz)
    (resultado,) = [
        r for r in suite.results if r.name == ".vscode/settings.json content"
    ]
    return bool(resultado.passed)


def test_validador_aceita_settings_de_typescript(tmp_path: Path) -> None:
    settings = {"typescript.preferences.importModuleSpecifier": "relative"}
    assert _resultado_settings(tmp_path, "typescript", settings)


def test_validador_aceita_settings_de_python(tmp_path: Path) -> None:
    assert _resultado_settings(
        tmp_path, "python", {"python.analysis.typeCheckingMode": "basic"}
    )


def test_validador_reprova_typescript_sem_chaves_da_linguagem(tmp_path: Path) -> None:
    assert not _resultado_settings(tmp_path, "typescript", {"editor.tabSize": 2})


def test_validador_aceita_linguagem_sem_chaves_proprias(tmp_path: Path) -> None:
    assert _resultado_settings(tmp_path, "other", {"editor.tabSize": 2})
