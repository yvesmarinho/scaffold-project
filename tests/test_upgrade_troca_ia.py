# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_upgrade_troca_ia.py
TITULO: --upgrade --ai-assistant troca a IA do projeto
DATA: 17/12/2026 09:33
MODIFICADO: 17/12/2026 09:34
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Antes de 17/12/2026, o ``--upgrade`` lia a IA só do ``.scaffold-state.yaml`` e
ignorava ``--ai-assistant`` sem aviso (o default ``both`` nem deixava saber se
a opção tinha sido passada). Agora:

- ``--ai-assistant`` tem default ``None``; a criação continua com ``both``;
- no upgrade, uma IA diferente da do state é aplicada e gravada no state;
- os arquivos da IA que saiu são listados, nunca apagados.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from scripts.lib import project
from scripts.lib.ai import switch
from scripts.lib.ai.registry import resolve_plugins
from scripts.lib.config import ProjectConfig
from scripts.lib.flows import upgrade as upgrade_mod

_ROOT = Path(__file__).resolve().parent.parent
_NOME = "proj-troca-ia"
sys.path.insert(0, str(_ROOT / "scripts"))
import scaffold as scaffold_cli  # noqa: E402


def _cfg(tmp_path: Path, ai: str) -> ProjectConfig:
    (tmp_path / "proj").mkdir(exist_ok=True)
    return ProjectConfig(
        project_name="proj",
        project_title="Proj",
        description="d",
        domain="programming",
        language="python",
        github_repo=None,
        target_dir=tmp_path,
        created_at="2026-12-17T09:00:00-03:00",
        ai_assistant=ai,  # type: ignore[arg-type]
    )


def _arquivo(raiz: Path, rel: str, texto: str = "x") -> Path:
    arq = raiz / rel
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(texto, encoding="utf-8")
    return arq


def _manifesto(raiz: Path, integracao: str, arquivos: list[str]) -> Path:
    for rel in arquivos:
        _arquivo(raiz, rel)
    return _arquivo(
        raiz,
        f".specify/integrations/{integracao}.manifest.json",
        json.dumps(
            {
                "integration": integracao,
                "version": "1.0",
                "files": dict.fromkeys(arquivos, "abc"),
            }
        ),
    )


def _rels(raiz: Path, caminhos: list[Path]) -> list[str]:
    return [str(p.relative_to(raiz)) for p in caminhos]


# ===========================================================================
# Domínio: arquivos que cada IA deixa no projeto
# ===========================================================================


def test_owned_paths_do_copilot() -> None:
    (copilot,) = resolve_plugins("copilot")
    cfg_nome = "meu-proj"
    caminhos = copilot.owned_paths(cfg_nome)
    assert ".copilot-rules.md" in caminhos
    assert f".copilot-rules-{cfg_nome}.md" in caminhos
    assert ".github/copilot-instructions.md" in caminhos


def test_owned_paths_do_claude() -> None:
    (claude,) = resolve_plugins("claude")
    caminhos = claude.owned_paths("meu-proj")
    assert {"CLAUDE.md", ".claude/settings.json"} <= set(caminhos)


def test_copilot_para_claude_lista_arquivos_do_copilot(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, "claude")
    raiz = cfg.project_path
    for rel in (
        ".copilot-rules.md",
        ".copilot-rules-proj.md",
        ".github/copilot-instructions.md",
    ):
        _arquivo(raiz, rel)
    _manifesto(raiz, "copilot", [".github/agents/speckit.plan.agent.md"])
    _manifesto(raiz, "claude", [".claude/skills/speckit-plan/SKILL.md"])
    _manifesto(raiz, "speckit", [".specify/scripts/bash/common.sh"])
    _arquivo(raiz, "CLAUDE.md")

    sobras = _rels(raiz, switch.arquivos_da_ia_anterior(cfg, "copilot"))

    assert sobras == sorted(
        [
            ".copilot-rules-proj.md",
            ".copilot-rules.md",
            ".github/agents/speckit.plan.agent.md",
            ".github/copilot-instructions.md",
            ".specify/integrations/copilot.manifest.json",
        ]
    )


def test_claude_para_copilot_lista_arquivos_do_claude(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, "copilot")
    raiz = cfg.project_path
    _arquivo(raiz, "CLAUDE.md")
    _arquivo(raiz, ".claude/settings.json")
    _manifesto(raiz, "claude", [".claude/skills/speckit-plan/SKILL.md"])
    _arquivo(raiz, ".copilot-rules.md")

    sobras = _rels(raiz, switch.arquivos_da_ia_anterior(cfg, "claude"))

    assert sobras == [
        ".claude/settings.json",
        ".claude/skills/speckit-plan/SKILL.md",
        ".specify/integrations/claude.manifest.json",
        "CLAUDE.md",
    ]


def test_both_para_claude_lista_so_o_copilot(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, "claude")
    raiz = cfg.project_path
    _arquivo(raiz, "CLAUDE.md")
    _arquivo(raiz, ".github/copilot-instructions.md")

    sobras = _rels(raiz, switch.arquivos_da_ia_anterior(cfg, "both"))

    assert sobras == [".github/copilot-instructions.md"]


@pytest.mark.parametrize(
    ("anterior", "nova"), [("copilot", "copilot"), ("copilot", "both")]
)
def test_ia_que_nao_sai_nao_tem_sobras(
    tmp_path: Path, anterior: str, nova: str
) -> None:
    cfg = _cfg(tmp_path, nova)
    _arquivo(cfg.project_path, ".github/copilot-instructions.md")
    _manifesto(cfg.project_path, "copilot", [".github/agents/a.agent.md"])

    assert switch.arquivos_da_ia_anterior(cfg, anterior) == []


def test_none_para_claude_lista_integracao_generica(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, "claude")
    raiz = cfg.project_path
    _manifesto(raiz, "generic", [".specify/commands/speckit.plan.md"])

    sobras = _rels(raiz, switch.arquivos_da_ia_anterior(cfg, "none"))

    assert sobras == [
        ".specify/commands/speckit.plan.md",
        ".specify/integrations/generic.manifest.json",
    ]


def test_so_lista_arquivos_que_existem(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, "claude")
    manifesto = _manifesto(cfg.project_path, "copilot", [])
    manifesto.write_text(
        json.dumps({"files": {".github/agents/sumiu.agent.md": "abc"}}),
        encoding="utf-8",
    )

    sobras = _rels(cfg.project_path, switch.arquivos_da_ia_anterior(cfg, "copilot"))

    assert sobras == [".specify/integrations/copilot.manifest.json"]


@pytest.mark.parametrize("conteudo", ["{quebrado", "[1, 2]", '{"files": ["a"]}'])
def test_manifesto_invalido_lista_so_o_manifesto(tmp_path: Path, conteudo: str) -> None:
    cfg = _cfg(tmp_path, "claude")
    _arquivo(cfg.project_path, ".specify/integrations/copilot.manifest.json", conteudo)

    sobras = _rels(cfg.project_path, switch.arquivos_da_ia_anterior(cfg, "copilot"))

    assert sobras == [".specify/integrations/copilot.manifest.json"]


def test_manifesto_com_caminho_fora_do_projeto_e_ignorado(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, "claude")
    _arquivo(tmp_path, "fora.md")
    _arquivo(
        cfg.project_path,
        ".specify/integrations/copilot.manifest.json",
        json.dumps({"files": {"../fora.md": "abc", "/etc/passwd": "abc"}}),
    )

    sobras = switch.arquivos_da_ia_anterior(cfg, "copilot")

    assert all(p.resolve().is_relative_to(cfg.project_path.resolve()) for p in sobras)
    assert _rels(cfg.project_path, sobras) == [
        ".specify/integrations/copilot.manifest.json"
    ]


def test_ia_anterior_desconhecida_nao_tem_sobras(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, "claude")
    assert switch.arquivos_da_ia_anterior(cfg, "inexistente") == []


# ===========================================================================
# CLI: --ai-assistant sem default fixo
# ===========================================================================


def test_upgrade_sem_ai_assistant_fica_none() -> None:
    args = scaffold_cli.build_parser().parse_args(["--upgrade"])
    assert args.ai_assistant is None


def test_ai_assistant_passado_chega_ao_args() -> None:
    args = scaffold_cli.build_parser().parse_args(
        ["--upgrade", "--ai-assistant", "claude"]
    )
    assert args.ai_assistant == "claude"


def test_ai_assistant_invalido_e_recusado() -> None:
    with pytest.raises(SystemExit):
        scaffold_cli.build_parser().parse_args(["--upgrade", "--ai-assistant", "gpt"])


# ===========================================================================
# Integração: projeto Copilot vira Claude
# ===========================================================================


@pytest.fixture(scope="module")
def projeto_copilot(tmp_path_factory: pytest.TempPathFactory) -> Path:
    base = tmp_path_factory.mktemp("troca-ia")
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
            "--ai-assistant",
            "copilot",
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


@pytest.fixture
def proj(
    projeto_copilot: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    destino = tmp_path / _NOME
    shutil.copytree(projeto_copilot, destino, symlinks=True)
    monkeypatch.setattr(project, "run_speckit_init", lambda _cfg: [])
    # a cópia muda de pasta: o 1º upgrade corrigiria o paths.target_dir
    estado = yaml.safe_load((destino / ".scaffold-state.yaml").read_text("utf-8"))
    estado["paths"]["target_dir"] = str(tmp_path)
    (destino / ".scaffold-state.yaml").write_text(
        yaml.dump(estado, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return destino


def _args(alvo: Path, **kw: object) -> argparse.Namespace:
    base: dict[str, object] = {
        "target_dir": str(alvo),
        "force": False,
        "json_output": False,
        "ci": True,
        "no_log": True,
        "log_dir": None,
        "dry_run": False,
        "ai_assistant": None,
    }
    base.update(kw)
    return argparse.Namespace(**base)


def _ia_do_state(alvo: Path) -> str:
    estado = yaml.safe_load((alvo / ".scaffold-state.yaml").read_text("utf-8"))
    return str(estado["project"]["ai_assistant"])


def test_projeto_gerado_com_copilot(projeto_copilot: Path) -> None:
    assert _ia_do_state(projeto_copilot) == "copilot"
    assert not (projeto_copilot / "CLAUDE.md").exists()


def test_upgrade_troca_copilot_por_claude(
    proj: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert upgrade_mod.flow_upgrade(_args(proj, ai_assistant="claude")) == 0

    saida = capsys.readouterr().out
    assert _ia_do_state(proj) == "claude"
    assert (proj / "CLAUDE.md").is_file()
    assert (proj / ".claude" / "settings.json").is_file()
    assert "copilot → claude" in saida
    # arquivos do Copilot listados, não apagados
    assert ".github/copilot-instructions.md" in saida
    assert (proj / ".github" / "copilot-instructions.md").is_file()


def test_upgrade_seguinte_mantem_claude_e_esta_atualizado(
    proj: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert upgrade_mod.flow_upgrade(_args(proj, ai_assistant="claude")) == 0
    capsys.readouterr()

    assert upgrade_mod.flow_upgrade(_args(proj)) == 0

    saida = capsys.readouterr().out
    assert _ia_do_state(proj) == "claude"
    assert "já está atualizado" in saida
    assert "→ claude" not in saida


def test_upgrade_com_a_mesma_ia_nao_troca(
    proj: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert upgrade_mod.flow_upgrade(_args(proj, ai_assistant="copilot")) == 0

    saida = capsys.readouterr().out
    assert _ia_do_state(proj) == "copilot"
    assert "→" not in "".join(ln for ln in saida.splitlines() if "IA" in ln)
    assert not (proj / "CLAUDE.md").exists()


def test_upgrade_troca_ia_em_json(
    proj: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert (
        upgrade_mod.flow_upgrade(_args(proj, ai_assistant="claude", json_output=True))
        == 0
    )

    saida = json.loads(capsys.readouterr().out)
    assert saida["ai_assistant"]["anterior"] == "copilot"
    assert saida["ai_assistant"]["atual"] == "claude"
    assert (
        ".github/copilot-instructions.md"
        in saida["ai_assistant"]["arquivos_ia_anterior"]
    )
