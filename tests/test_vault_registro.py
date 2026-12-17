# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_vault_registro.py
TITULO: Projeto criado entra na lista de projetos do vault (Fase 4, item 5)
DATA: 17/12/2026 15:16
MODIFICADO: 17/12/2026 15:16
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Decisões D3–D5 de 17/12/2026 (QUESTIONARIO-FASE4-REGISTRO-OBSIDIAN-2026-12-17.md):

- criação interativa: ``ocs projeto cadastrar`` com status ``ativo``, a
  prioridade e o contexto da criação, a descrição cortada em 200 caracteres
  e o slug padrão; ``--ci`` não cadastra; ``ocs`` ausente ou vault fora do ar
  só geram aviso;
- um cadastro bem-sucedido grava a marca ``vault`` no ``.scaffold-state.yaml``;
- ``--upgrade`` sem a marca mostra uma linha de aviso; ``--registrar-vault``
  cadastra (idempotente no core) e grava a marca.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts.lib import project
from scripts.lib import vault_registro as vr
from scripts.lib.config import ProjectConfig
from scripts.lib.flows import upgrade as upgrade_mod

_AGORA = "2026-12-17T15:30:00-03:00"


def _cfg(tmp_path: Path, **kw: object) -> ProjectConfig:
    base = ProjectConfig(
        project_name="proj",
        project_title="Proj",
        description="Um projeto de teste",
        domain="programming",
        language="python",
        github_repo=None,
        target_dir=tmp_path,
        created_at=_AGORA,
        ai_assistant="none",
        prioridade="alta",
        contexto="cliente:vya",
    )
    base.project_path.mkdir(exist_ok=True)
    return replace(base, **kw)  # type: ignore[arg-type]


def _estado(cfg: ProjectConfig) -> dict:
    texto = (cfg.project_path / ".scaffold-state.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(texto)


class OcsFalso:
    """Substitui ``subprocess.run`` para o ``ocs``; registra as chamadas."""

    def __init__(
        self,
        codigo: int = 0,
        criada: bool = True,
        erro: BaseException | None = None,
        stdout: str | None = None,
        stderr: str = "",
    ) -> None:
        self.codigo, self.criada, self.erro = codigo, criada, erro
        self.stdout, self.stderr = stdout, stderr
        self.chamadas: list[tuple[list[str], dict[str, Any]]] = []

    def __call__(
        self, cmd: Sequence[str], **kw: Any
    ) -> subprocess.CompletedProcess[str]:
        self.chamadas.append((list(cmd), kw))
        if self.erro is not None:
            raise self.erro
        saida = self.stdout
        if saida is None:
            saida = json.dumps(
                {
                    "slug": "proj",
                    "nota": "projects/proj.md",
                    "criada": self.criada,
                    "indice_atualizado": self.criada,
                }
            )
        return subprocess.CompletedProcess(cmd, self.codigo, saida, self.stderr)


def _com_ocs(_nome: str) -> str:
    return "/usr/bin/ocs"


def _sem_ocs(_nome: str) -> None:
    return None


# ===========================================================================
# Descrição e comando
# ===========================================================================


def test_descricao_curta_fica_igual() -> None:
    assert vr.cortar_descricao("  Uma frase.  ") == "Uma frase."


def test_descricao_vazia_vira_none() -> None:
    assert vr.cortar_descricao("") is None
    assert vr.cortar_descricao("   ") is None


def test_descricao_longa_corta_no_limite_de_palavra() -> None:
    texto = ("palavra " * 40).strip()  # 319 caracteres

    cortada = vr.cortar_descricao(texto)

    assert cortada is not None
    assert len(cortada) <= 200
    assert cortada.endswith("…")
    assert "palavr…" not in cortada  # não corta no meio da palavra


def test_descricao_sem_espaco_corta_seco() -> None:
    cortada = vr.cortar_descricao("x" * 500)
    assert cortada is not None and len(cortada) == 200


def test_comando_de_cadastro(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)

    cmd = vr.comando_cadastro(cfg, "ocs")

    assert cmd[:3] == ["ocs", "projeto", "cadastrar"]
    pares = dict(zip(cmd[3::2], cmd[4::2], strict=False))
    assert pares["--caminho"] == str(cfg.project_path)
    assert pares["--status"] == "ativo"
    assert pares["--prioridade"] == "alta"
    assert pares["--contexto"] == "cliente:vya"
    assert pares["--descricao"] == "Um projeto de teste"
    assert "--slug" not in cmd  # slug padrão do core: nome da pasta
    assert cmd[-1] == "--json"


def test_comando_sem_descricao_e_sem_valores_usa_padroes(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path, description="", prioridade=None, contexto=None)

    cmd = vr.comando_cadastro(cfg, "ocs")

    assert "--descricao" not in cmd
    pares = dict(zip(cmd[3::2], cmd[4::2], strict=False))
    assert (pares["--prioridade"], pares["--contexto"]) == ("media", "pessoal")


# ===========================================================================
# Cadastro
# ===========================================================================


def test_cadastro_novo_grava_a_marca(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    project.write_scaffold_state(cfg, profiles_applied=[])
    ocs = OcsFalso()

    item = vr.cadastrar_no_vault(cfg, executar=ocs, localizar=_com_ocs, agora=_AGORA)

    assert item.status == "created"
    assert "projects/proj.md" in str(item.path)
    ((cmd, kw),) = ocs.chamadas
    assert cmd[0] == "/usr/bin/ocs"
    assert kw["timeout"] > 0 and kw.get("check", False) is False
    assert _estado(cfg)["vault"] == {"slug": "proj", "cadastrado_em": _AGORA}
    assert vr.tem_marca(cfg)


def test_nota_existente_nao_duplica_e_grava_a_marca(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    project.write_scaffold_state(cfg, profiles_applied=[])

    item = vr.cadastrar_no_vault(
        cfg, executar=OcsFalso(criada=False), localizar=_com_ocs, agora=_AGORA
    )

    assert item.status == "skipped"
    assert vr.tem_marca(cfg)


def test_ocs_ausente_so_avisa(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    project.write_scaffold_state(cfg, profiles_applied=[])
    ocs = OcsFalso()

    item = vr.cadastrar_no_vault(cfg, executar=ocs, localizar=_sem_ocs)

    assert item.status == "warning"
    assert "--registrar-vault" in item.message
    assert ocs.chamadas == []
    assert not vr.tem_marca(cfg)


@pytest.mark.parametrize(
    "ocs",
    [
        OcsFalso(codigo=1, stderr="ocs: vault indisponível: conexão recusada\n"),
        OcsFalso(codigo=2, stderr="ocs: contexto inválido\n"),
        OcsFalso(erro=subprocess.TimeoutExpired("ocs", 60)),
        OcsFalso(erro=OSError("exec format error")),
        OcsFalso(stdout="isto não é json"),
    ],
    ids=["vault-fora", "recusa", "timeout", "oserror", "json-invalido"],
)
def test_falha_do_cadastro_so_avisa_sem_marca(tmp_path: Path, ocs: OcsFalso) -> None:
    cfg = _cfg(tmp_path)
    project.write_scaffold_state(cfg, profiles_applied=[])

    item = vr.cadastrar_no_vault(cfg, executar=ocs, localizar=_com_ocs)

    assert item.status == "warning"
    assert "--registrar-vault" in item.message
    assert not vr.tem_marca(cfg)


def test_mensagem_do_ocs_aparece_no_aviso(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    project.write_scaffold_state(cfg, profiles_applied=[])
    ocs = OcsFalso(codigo=1, stderr="ocs: vault indisponível: conexão recusada\n")

    item = vr.cadastrar_no_vault(cfg, executar=ocs, localizar=_com_ocs)

    assert "vault indisponível" in item.message


def test_sem_state_o_cadastro_vira_aviso(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)  # sem .scaffold-state.yaml para gravar a marca

    item = vr.cadastrar_no_vault(
        cfg, executar=OcsFalso(), localizar=_com_ocs, agora=_AGORA
    )

    assert item.status == "warning"


# ===========================================================================
# A marca sobrevive às regravações do state
# ===========================================================================


def test_write_scaffold_state_preserva_a_marca(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    project.write_scaffold_state(cfg, profiles_applied=[])
    vr.cadastrar_no_vault(cfg, executar=OcsFalso(), localizar=_com_ocs, agora=_AGORA)

    item = project.write_scaffold_state(cfg, profiles_applied=[], touch=False)

    assert item.status == "skipped"
    assert vr.tem_marca(cfg)
    project.write_scaffold_state(cfg, profiles_applied=["x"])  # muda o state
    assert vr.tem_marca(cfg)


@pytest.mark.parametrize(
    "vault",
    [None, "texto", {"slug": "proj"}, {"cadastrado_em": ""}],
    ids=["ausente", "nao-mapa", "sem-data", "data-vazia"],
)
def test_marca_ausente_ou_invalida(tmp_path: Path, vault: object) -> None:
    cfg = _cfg(tmp_path)
    project.write_scaffold_state(cfg, profiles_applied=[])
    if vault is not None:
        estado = _estado(cfg)
        estado["vault"] = vault
        (cfg.project_path / ".scaffold-state.yaml").write_text(
            yaml.dump(estado, allow_unicode=True), encoding="utf-8"
        )

    assert not vr.tem_marca(cfg)
    assert vr.aviso_registro_upgrade(cfg) is not None


def test_aviso_do_upgrade_traz_o_comando(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    project.write_scaffold_state(cfg, profiles_applied=[])

    aviso = vr.aviso_registro_upgrade(cfg)

    assert aviso is not None and "\n" not in aviso
    assert "--upgrade --registrar-vault" in aviso


def test_com_marca_o_upgrade_nao_avisa(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    project.write_scaffold_state(cfg, profiles_applied=[])
    vr.cadastrar_no_vault(cfg, executar=OcsFalso(), localizar=_com_ocs, agora=_AGORA)

    assert vr.aviso_registro_upgrade(cfg) is None


# ===========================================================================
# Integração com o --upgrade
# ===========================================================================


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
        "registrar_vault": False,
        "prioridade": None,
        "contexto": None,
    }
    base.update(kw)
    return argparse.Namespace(**base)


@pytest.fixture
def proj(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ProjectConfig:
    cfg = _cfg(tmp_path, prioridade=None, contexto=None)
    project.write_scaffold_state(cfg, profiles_applied=[])
    monkeypatch.setattr(project, "run_speckit_init", lambda _cfg: [])
    monkeypatch.setattr(upgrade_mod, "aviso_core_da_maquina", lambda *_a: None)
    return cfg


def test_upgrade_sem_marca_mostra_o_aviso(
    proj: ProjectConfig, capsys: pytest.CaptureFixture[str]
) -> None:
    upgrade_mod.flow_upgrade(_args(proj.project_path))
    assert "--registrar-vault" in capsys.readouterr().out


def test_upgrade_json_leva_o_aviso(
    proj: ProjectConfig, capsys: pytest.CaptureFixture[str]
) -> None:
    upgrade_mod.flow_upgrade(_args(proj.project_path, json_output=True))
    saida = json.loads(capsys.readouterr().out)
    assert "--registrar-vault" in saida["aviso_vault"]


def test_upgrade_registrar_vault_cadastra_e_marca(
    proj: ProjectConfig,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    chamadas: list[ProjectConfig] = []
    original = vr.cadastrar_no_vault

    def _cadastrar(cfg: ProjectConfig) -> object:
        chamadas.append(cfg)
        return original(cfg, executar=OcsFalso(), localizar=_com_ocs, agora=_AGORA)

    monkeypatch.setattr(upgrade_mod.vault_registro, "cadastrar_no_vault", _cadastrar)

    upgrade_mod.flow_upgrade(
        _args(
            proj.project_path,
            registrar_vault=True,
            prioridade="baixa",
            contexto="pessoal",
        )
    )

    (cfg,) = chamadas
    assert (cfg.prioridade, cfg.contexto) == ("baixa", "pessoal")
    estado = _estado(proj)
    assert estado["vault"]["cadastrado_em"] == _AGORA
    assert estado["project"]["prioridade"] == "baixa"
    assert "--registrar-vault" not in capsys.readouterr().out  # sem aviso


def test_upgrade_sem_registrar_nunca_chama_o_ocs(
    proj: ProjectConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _proibido(*_a: object, **_k: object) -> object:
        raise AssertionError("o --upgrade sem --registrar-vault não cadastra")

    monkeypatch.setattr(upgrade_mod.vault_registro, "cadastrar_no_vault", _proibido)
    upgrade_mod.flow_upgrade(_args(proj.project_path))


def test_upgrade_com_prioridade_invalida_falha_cedo(
    proj: ProjectConfig, capsys: pytest.CaptureFixture[str]
) -> None:
    codigo = upgrade_mod.flow_upgrade(_args(proj.project_path, contexto="Empresa X"))

    assert codigo == 1
    assert "contexto" in capsys.readouterr().out


def test_cli_tem_a_flag_registrar_vault() -> None:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import scaffold as scaffold_cli

    assert scaffold_cli.build_parser().parse_args(["--registrar-vault"]).registrar_vault
    assert not scaffold_cli.build_parser().parse_args([]).registrar_vault


# ===========================================================================
# Criação: interativa cadastra, --ci não
# ===========================================================================


def test_criacao_cadastra_so_fora_do_ci() -> None:
    fonte = (
        Path(__file__).resolve().parent.parent / "scripts/lib/flows/new_project.py"
    ).read_text(encoding="utf-8")
    trecho = fonte[fonte.index("vault_registro.cadastrar_no_vault") - 200 :]
    assert "if not ci_mode" in trecho[:200]
    # antes do commit inicial, para a marca entrar no commit
    assert fonte.index("vault_registro.cadastrar_no_vault") < fonte.index(
        "git.create_initial_commit"
    )
