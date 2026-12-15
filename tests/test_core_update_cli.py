# -*- coding: utf-8 -*-
"""
NOME: test_core_update_cli.py
TITULO: CLI do update-core ponta a ponta (git real, gh/uv falsos; issue #98)
DATA: 15/12/2026 11:15
MODIFICADO: 15/12/2026 11:18
VERSÃO: 0.1.0
DEPEND: scripts/update_core.py

Critérios de aceite da issue #98 cobertos aqui: máquina sem o core (clona e
instala), segunda rodada sem mudança, recusa da trava (saída 2), falha do
instalador (saída 1), sem segredo (para sem instalar), tag inexistente,
``--dry-run`` apontando instalação atrasada, wrapper e alvo do Makefile, e
nenhum código do core no repositório.

STATUS: DEV
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.test_core_update_infrastructure import (  # noqa: F401  (fixtures)
    _git,
    bin_falso,
    origem,
)

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import update_core  # noqa: E402


@pytest.fixture
def ambiente(
    tmp_path: Path,
    origem: dict[str, object],  # noqa: F811
    bin_falso: Path,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, Path]:
    clone = tmp_path / "share" / "src"
    estado = tmp_path / "state"
    versao = tmp_path / "core-version"
    versao.write_text("v0.2.0\n", encoding="utf-8")
    monkeypatch.setenv("OCS_CORE_CLONE_DIR", str(clone))
    monkeypatch.setenv("OCS_CORE_REPO", str(origem["caminho"]))
    monkeypatch.setenv("XDG_STATE_HOME", str(estado))
    monkeypatch.delenv("FAKE_UV_EXIT", raising=False)
    return {
        "clone": clone,
        "estado": estado,
        "versao": versao,
        "log": tmp_path / "uv.log",
    }


def _segredo(clone: Path) -> None:
    (clone / ".secrets").mkdir(parents=True, exist_ok=True)
    (clone / ".secrets" / "obsidian.json").write_text("{}", encoding="utf-8")


def _registrar(estado: Path, commit: str) -> None:
    pasta = estado / "obsidian-claude-system"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "instalacao.json").write_text(
        json.dumps({"origem": {"commit": commit, "branch": "dev"}}), encoding="utf-8"
    )


def _rodar(ambiente: dict[str, Path], *args: str) -> int:
    return update_core.main(["--core-version", str(ambiente["versao"]), *args])


# ---------------------------------------------------------------------------
# Falhas
# ---------------------------------------------------------------------------


class TestFalhas:
    def test_sem_segredo_para_com_mensagem_e_sem_instalar(
        self, ambiente: dict[str, Path], capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert _rodar(ambiente) == 1
        erro = capsys.readouterr().err
        assert ".secrets/obsidian.json" in erro
        assert str(ambiente["clone"]) in erro
        assert not ambiente["log"].exists()  # uv nunca chamado

    def test_tag_inexistente(
        self, ambiente: dict[str, Path], capsys: pytest.CaptureFixture[str]
    ) -> None:
        ambiente["versao"].write_text("v9.9.9", encoding="utf-8")
        assert _rodar(ambiente) == 1
        assert "v9.9.9" in capsys.readouterr().err
        assert not ambiente["log"].exists()

    def test_core_version_invalido_sai_com_2(
        self, ambiente: dict[str, Path], capsys: pytest.CaptureFixture[str]
    ) -> None:
        ambiente["versao"].write_text("latest", encoding="utf-8")
        assert _rodar(ambiente) == 2
        assert "vX.Y.Z" in capsys.readouterr().err

    def test_uv_ausente_sai_com_1(
        self,
        ambiente: dict[str, Path],
        bin_falso: Path,  # noqa: F811
    ) -> None:
        (bin_falso / "uv").unlink()
        assert _rodar(ambiente) == 1  # clona, mas não há segredo nem uv
        _segredo(ambiente["clone"])
        assert _rodar(ambiente) == 1

    @pytest.mark.parametrize("codigo", [1, 2])
    def test_repassa_codigo_do_instalador(
        self,
        ambiente: dict[str, Path],
        monkeypatch: pytest.MonkeyPatch,
        codigo: int,
    ) -> None:
        assert _rodar(ambiente) == 1  # primeira rodada clona e para sem segredo
        _segredo(ambiente["clone"])
        monkeypatch.setenv("FAKE_UV_EXIT", str(codigo))
        assert _rodar(ambiente) == codigo

    def test_argumento_desconhecido_sai_com_2(self, ambiente: dict[str, Path]) -> None:
        assert _rodar(ambiente, "--nao-existe") == 2


# ---------------------------------------------------------------------------
# Sucesso
# ---------------------------------------------------------------------------


class TestInstalacao:
    def test_maquina_sem_core_clona_troca_e_instala(
        self,
        ambiente: dict[str, Path],
        origem: dict[str, object],  # noqa: F811
    ) -> None:
        commits = origem["commits"]
        assert isinstance(commits, dict)
        assert _rodar(ambiente) == 1  # sem segredo
        assert (ambiente["clone"] / ".git").is_dir()
        _segredo(ambiente["clone"])
        assert _rodar(ambiente) == 0
        assert _git("rev-parse", "HEAD", cwd=ambiente["clone"]) == commits["v0.2.0"]
        assert "ocs-instalar" in ambiente["log"].read_text(encoding="utf-8")

    def test_segunda_rodada_nao_muda_o_clone(self, ambiente: dict[str, Path]) -> None:
        _rodar(ambiente)
        _segredo(ambiente["clone"])
        assert _rodar(ambiente) == 0
        antes = _git("rev-parse", "HEAD", cwd=ambiente["clone"])
        assert _rodar(ambiente) == 0
        assert _git("rev-parse", "HEAD", cwd=ambiente["clone"]) == antes
        assert _git("status", "--porcelain", cwd=ambiente["clone"]) == ""

    def test_checkout_de_desenvolvimento_nao_e_usado(
        self,
        ambiente: dict[str, Path],
        origem: dict[str, object],  # noqa: F811
    ) -> None:
        # Mudar a branch do repositório de origem não afeta o clone dedicado.
        _rodar(ambiente)
        _segredo(ambiente["clone"])
        repo = origem["caminho"]
        assert isinstance(repo, Path)
        _git("checkout", "-q", "-b", "outra", cwd=repo)
        assert _rodar(ambiente) == 0
        args = ambiente["log"].read_text(encoding="utf-8").split()
        assert str(repo) not in args


class TestDryRun:
    def test_atrasada(
        self,
        ambiente: dict[str, Path],
        origem: dict[str, object],  # noqa: F811
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        commits = origem["commits"]
        assert isinstance(commits, dict)
        _rodar(ambiente)  # clona (para sem segredo)
        _registrar(ambiente["estado"], commits["v0.1.0"])
        cabeca = _git("rev-parse", "HEAD", cwd=ambiente["clone"])
        assert _rodar(ambiente, "--dry-run") == 0
        saida = capsys.readouterr().out
        assert "atrasada" in saida
        assert "v0.2.0" in saida
        assert not ambiente["log"].exists()  # nada instalado
        assert _git("rev-parse", "HEAD", cwd=ambiente["clone"]) == cabeca

    def test_em_dia(
        self,
        ambiente: dict[str, Path],
        origem: dict[str, object],  # noqa: F811
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        commits = origem["commits"]
        assert isinstance(commits, dict)
        _rodar(ambiente)
        _registrar(ambiente["estado"], commits["v0.2.0"])
        assert _rodar(ambiente, "--dry-run") == 0
        assert "em dia" in capsys.readouterr().out

    def test_sem_clone_nao_clona(
        self, ambiente: dict[str, Path], capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert _rodar(ambiente, "--dry-run") == 0
        assert not ambiente["clone"].exists()
        assert "não instalada" in capsys.readouterr().out

    def test_registro_invalido_sai_com_1(self, ambiente: dict[str, Path]) -> None:
        pasta = ambiente["estado"] / "obsidian-claude-system"
        pasta.mkdir(parents=True)
        (pasta / "instalacao.json").write_text("{", encoding="utf-8")
        assert _rodar(ambiente, "--dry-run") == 1


# ---------------------------------------------------------------------------
# Distribuição: wrapper, Makefile e regra "quem mantém o quê"
# ---------------------------------------------------------------------------


class TestDistribuicao:
    def test_wrapper_existe_e_e_executavel(self) -> None:
        wrapper = RAIZ / "scripts" / "bin" / "update-core"
        assert wrapper.is_file()
        assert os.access(wrapper, os.X_OK)
        texto = wrapper.read_text(encoding="utf-8")
        assert "update_core.py" in texto
        assert "cd " not in texto  # o gatilho do incidente foi um cd que falhou

    def test_wrapper_help(self) -> None:
        saida = subprocess.run(
            [str(RAIZ / "scripts" / "bin" / "update-core"), "--help"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert saida.returncode == 0
        assert "--dry-run" in saida.stdout

    def test_makefile_tem_alvo(self) -> None:
        assert "\nupdate-core:" in (RAIZ / "Makefile").read_text(encoding="utf-8")

    def test_nenhum_codigo_do_core_no_repositorio(self) -> None:
        arquivos = subprocess.run(
            ["git", "ls-files"], cwd=RAIZ, capture_output=True, text=True, check=True
        ).stdout.splitlines()
        proibidos = ("ocsinstall/", "skillsync/", "src/backend/")
        assert not [a for a in arquivos if any(p in a for p in proibidos)]
