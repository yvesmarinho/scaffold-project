# -*- coding: utf-8 -*-
"""
NOME: test_core_update_infrastructure.py
TITULO: Adaptadores do update-core — git real em pasta temporária, gh/uv falsos
DATA: 15/12/2026 11:15
MODIFICADO: 17/12/2026 12:40
VERSÃO: 0.1.0
DEPEND: lib.core_update.infrastructure, git

O "repositório do core" é um repositório git local com tags anotadas. O ``gh``
falso traduz ``gh repo clone <origem> <destino>`` em ``git clone``; o ``uv``
falso registra os argumentos e sai com ``$FAKE_UV_EXIT``.

STATUS: DEV
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest
from lib.core_update.domain import (
    CloneError,
    FerramentaAusenteError,
    InstaladorFalhouError,
    RegistroInvalidoError,
    VersaoInvalidaError,
)
from lib.core_update.infrastructure import (
    GitRepositorioCore,
    RegistroJson,
    UvInstalador,
    arquivo_registro,
    ler_versao,
    pasta_clone,
)

GIT = shutil.which("git") or "git"
SLEEP = shutil.which("sleep") or "/bin/sleep"
pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git ausente")


def _git(*args: str, cwd: Path) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@t",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
    }
    return subprocess.run(
        [GIT, *args], cwd=cwd, env=env, check=True, capture_output=True, text=True
    ).stdout.strip()


def _executavel(caminho: Path, conteudo: str) -> Path:
    caminho.write_text(conteudo, encoding="utf-8")
    caminho.chmod(caminho.stat().st_mode | stat.S_IXUSR)
    return caminho


@pytest.fixture
def origem(tmp_path: Path) -> dict[str, object]:
    """Repositório do core com v0.1.0 < v0.2.0 e um commit fora das tags."""
    repo = tmp_path / "core-origem"
    repo.mkdir()
    _git("init", "-q", "-b", "dev", cwd=repo)
    # Como no core real: .secrets/ e .venv/ fora do git (clone segue limpo).
    (repo / ".gitignore").write_text(".secrets/\n.venv/\n", encoding="utf-8")
    commits: dict[str, str] = {}
    for nome in ("v0.1.0", "v0.2.0"):
        (repo / "VERSAO").write_text(nome, encoding="utf-8")
        _git("add", ".", cwd=repo)
        _git("commit", "-q", "-m", nome, cwd=repo)
        _git("tag", "-a", nome, "-m", nome, cwd=repo)
        commits[nome] = _git("rev-parse", "HEAD", cwd=repo)
    return {"caminho": repo, "commits": commits}


@pytest.fixture
def bin_falso(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """PATH com git real, gh e uv falsos."""
    pasta = tmp_path / "bin"
    pasta.mkdir()
    (pasta / "git").symlink_to(GIT)
    _executavel(
        pasta / "gh",
        '#!/bin/sh\n[ "$1 $2" = "repo clone" ] || exit 9\n'
        f'exec {GIT} clone -q "$3" "$4"\n',
    )
    _executavel(
        pasta / "uv",
        # registra cada chamada numa linha; o sync tem código próprio
        '#!/bin/sh\nprintf "%s " "$@" >> "$FAKE_UV_LOG"\necho >> "$FAKE_UV_LOG"\n'
        'if [ "$1" = sync ]; then exit "${FAKE_UV_SYNC_EXIT:-0}"; fi\n'
        'exit "${FAKE_UV_EXIT:-0}"\n',
    )
    monkeypatch.setenv("PATH", str(pasta))
    monkeypatch.setenv("FAKE_UV_LOG", str(tmp_path / "uv.log"))
    return pasta


# ---------------------------------------------------------------------------
# Caminhos
# ---------------------------------------------------------------------------


class TestCaminhos:
    def test_clone_padrao(self) -> None:
        assert pasta_clone({}, Path("/home/u")) == Path(
            "/home/u/.local/share/obsidian-claude-system/src"
        )

    def test_clone_respeita_xdg_data_home(self) -> None:
        env = {"XDG_DATA_HOME": "/dados"}
        assert pasta_clone(env, Path("/h")) == Path("/dados/obsidian-claude-system/src")

    def test_clone_respeita_variavel_propria(self) -> None:
        env = {"OCS_CORE_CLONE_DIR": "/x/clone", "XDG_DATA_HOME": "/dados"}
        assert pasta_clone(env, Path("/h")) == Path("/x/clone")

    @pytest.mark.parametrize("valor", ["", "  ", "relativo/clone"])
    def test_clone_ignora_valor_vazio_ou_relativo(self, valor: str) -> None:
        env = {"OCS_CORE_CLONE_DIR": valor}
        assert pasta_clone(env, Path("/h")) == Path(
            "/h/.local/share/obsidian-claude-system/src"
        )

    def test_registro_padrao_e_xdg(self) -> None:
        assert arquivo_registro({}, Path("/h")) == Path(
            "/h/.local/state/obsidian-claude-system/instalacao.json"
        )
        assert arquivo_registro({"XDG_STATE_HOME": "/s"}, Path("/h")) == Path(
            "/s/obsidian-claude-system/instalacao.json"
        )


# ---------------------------------------------------------------------------
# scaffold/core-version
# ---------------------------------------------------------------------------


class TestLerVersao:
    def test_arquivo_ausente(self, tmp_path: Path) -> None:
        with pytest.raises(VersaoInvalidaError, match="não encontrado"):
            ler_versao(tmp_path / "core-version")

    def test_arquivo_vazio(self, tmp_path: Path) -> None:
        arq = tmp_path / "core-version"
        arq.write_text("", encoding="utf-8")
        with pytest.raises(VersaoInvalidaError):
            ler_versao(arq)

    def test_arquivo_binario(self, tmp_path: Path) -> None:
        arq = tmp_path / "core-version"
        arq.write_bytes(b"\xff\xfe\x00")
        with pytest.raises(VersaoInvalidaError):
            ler_versao(arq)

    def test_versao_do_repositorio_e_valida(self) -> None:
        raiz = Path(__file__).resolve().parent.parent
        assert ler_versao(raiz / "scaffold" / "core-version").tag.startswith("v")


# ---------------------------------------------------------------------------
# Registro da instalação
# ---------------------------------------------------------------------------


class TestRegistroJson:
    def test_ausente_e_none(self, tmp_path: Path) -> None:
        assert RegistroJson(tmp_path / "nao.json").commit_instalado() is None

    @pytest.mark.parametrize(
        "conteudo",
        ["{", "[]", "{}", '{"origem": {}}', '{"origem": {"commit": "abc"}}'],
    )
    def test_invalido(self, tmp_path: Path, conteudo: str) -> None:
        arq = tmp_path / "instalacao.json"
        arq.write_text(conteudo, encoding="utf-8")
        with pytest.raises(RegistroInvalidoError):
            RegistroJson(arq).commit_instalado()

    def test_valido(self, tmp_path: Path) -> None:
        arq = tmp_path / "instalacao.json"
        arq.write_text(json.dumps({"origem": {"commit": "c" * 40}}), encoding="utf-8")
        assert RegistroJson(arq).commit_instalado() == "c" * 40


# ---------------------------------------------------------------------------
# Repositório (clone dedicado)
# ---------------------------------------------------------------------------


class TestGitRepositorioCore:
    def test_git_ausente(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PATH", str(tmp_path / "vazio"))
        with pytest.raises(FerramentaAusenteError, match="git"):
            GitRepositorioCore(tmp_path / "clone", "org/core")

    def test_gh_ausente_ao_clonar(
        self, tmp_path: Path, origem: dict[str, object], bin_falso: Path
    ) -> None:
        (bin_falso / "gh").unlink()
        repo = GitRepositorioCore(tmp_path / "clone", str(origem["caminho"]))
        with pytest.raises(FerramentaAusenteError, match="gh"):
            repo.clonar()

    def test_clone_falha_com_origem_inexistente(
        self, tmp_path: Path, bin_falso: Path
    ) -> None:
        repo = GitRepositorioCore(tmp_path / "clone", str(tmp_path / "nao-existe"))
        with pytest.raises(CloneError):
            repo.clonar()

    def test_existe_so_com_repositorio_git(
        self, tmp_path: Path, bin_falso: Path
    ) -> None:
        pasta = tmp_path / "clone"
        repo = GitRepositorioCore(pasta, "org/core")
        assert repo.existe() is False
        pasta.mkdir()
        assert repo.existe() is False  # pasta sem .git não conta

    def test_clona_busca_e_resolve_tags(
        self, tmp_path: Path, origem: dict[str, object], bin_falso: Path
    ) -> None:
        commits = origem["commits"]
        assert isinstance(commits, dict)
        repo = GitRepositorioCore(tmp_path / "share" / "clone", str(origem["caminho"]))
        repo.clonar()
        assert repo.existe() is True
        repo.buscar_tags()
        assert repo.commit_da_tag("v0.2.0") == commits["v0.2.0"]
        assert repo.commit_da_tag("v9.9.9") is None

    def test_fetch_falha_sem_remoto(self, tmp_path: Path, bin_falso: Path) -> None:
        pasta = tmp_path / "clone"
        pasta.mkdir()
        _git("init", "-q", cwd=pasta)
        with pytest.raises(CloneError):
            GitRepositorioCore(pasta, "org/core").buscar_tags()

    def test_troca_para_tag_em_detached(
        self, tmp_path: Path, origem: dict[str, object], bin_falso: Path
    ) -> None:
        commits = origem["commits"]
        assert isinstance(commits, dict)
        repo = GitRepositorioCore(tmp_path / "clone", str(origem["caminho"]))
        repo.clonar()
        repo.trocar_para("v0.1.0")
        assert _git("rev-parse", "HEAD", cwd=repo.caminho) == commits["v0.1.0"]
        assert _git("rev-parse", "--abbrev-ref", "HEAD", cwd=repo.caminho) == "HEAD"
        repo.trocar_para("v0.1.0")  # idempotente

    def test_troca_recusada_com_arvore_suja(
        self, tmp_path: Path, origem: dict[str, object], bin_falso: Path
    ) -> None:
        repo = GitRepositorioCore(tmp_path / "clone", str(origem["caminho"]))
        repo.clonar()
        (repo.caminho / "VERSAO").write_text("editado", encoding="utf-8")
        with pytest.raises(CloneError):
            repo.trocar_para("v0.1.0")

    def test_ancestralidade(
        self, tmp_path: Path, origem: dict[str, object], bin_falso: Path
    ) -> None:
        commits = origem["commits"]
        assert isinstance(commits, dict)
        repo = GitRepositorioCore(tmp_path / "clone", str(origem["caminho"]))
        repo.clonar()
        antigo, novo = commits["v0.1.0"], commits["v0.2.0"]
        assert repo.e_ancestral(antigo, novo) is True
        assert repo.e_ancestral(novo, antigo) is False
        assert repo.e_ancestral("d" * 40, novo) is None  # commit desconhecido

    def test_segredo(self, tmp_path: Path, bin_falso: Path) -> None:
        pasta = tmp_path / "clone"
        repo = GitRepositorioCore(pasta, "org/core")
        assert repo.tem_segredo() is False
        (pasta / ".secrets").mkdir(parents=True)
        (pasta / ".secrets" / "obsidian.json").symlink_to(tmp_path / "quebrado")
        assert repo.tem_segredo() is False  # link quebrado não conta
        alvo = tmp_path / "real.json"
        alvo.write_text("{}", encoding="utf-8")
        (pasta / ".secrets" / "obsidian.json").unlink()
        (pasta / ".secrets" / "obsidian.json").symlink_to(alvo)
        assert repo.tem_segredo() is True


# ---------------------------------------------------------------------------
# Instalador (uv run ocs-instalar)
# ---------------------------------------------------------------------------


def _chamadas_uv(tmp_path: Path) -> list[list[str]]:
    texto = (tmp_path / "uv.log").read_text(encoding="utf-8")
    return [linha.split() for linha in texto.splitlines() if linha.strip()]


class TestUvInstalador:
    def test_uv_ausente(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PATH", str(tmp_path / "vazio"))
        with pytest.raises(FerramentaAusenteError, match="uv"):
            UvInstalador().instalar(tmp_path)

    @pytest.mark.parametrize("codigo", [0, 1, 2])
    def test_repassa_codigo_e_argumentos(
        self,
        tmp_path: Path,
        bin_falso: Path,
        monkeypatch: pytest.MonkeyPatch,
        codigo: int,
    ) -> None:
        monkeypatch.setenv("FAKE_UV_EXIT", str(codigo))
        clone = tmp_path / "clone"
        clone.mkdir()
        assert UvInstalador().instalar(clone) == codigo
        chamadas = _chamadas_uv(tmp_path)
        # 17/12/2026: sem --no-dev, o uv instalava o grupo dev do core, que
        # depende da pasta vizinha ../portfolio-generator, e a instalação falhava
        assert chamadas == [
            ["sync", "--frozen", "--no-dev", "--project", str(clone)],
            [
                "run",
                "--no-sync",
                "--project",
                str(clone),
                "ocs-instalar",
                "--tudo",
                "--repo",
                str(clone),
            ],
        ]

    @pytest.mark.parametrize("codigo", [1, 2])
    def test_sync_que_falha_nao_roda_o_instalador(
        self,
        tmp_path: Path,
        bin_falso: Path,
        monkeypatch: pytest.MonkeyPatch,
        codigo: int,
    ) -> None:
        """O código 2 do uv não pode virar a 'trava' do ocs-instalar."""
        monkeypatch.setenv("FAKE_UV_SYNC_EXIT", str(codigo))

        with pytest.raises(InstaladorFalhouError, match="ambiente do core"):
            UvInstalador().instalar(tmp_path)

        assert [c[0] for c in _chamadas_uv(tmp_path)] == ["sync"]

    def test_force(self, tmp_path: Path, bin_falso: Path) -> None:
        UvInstalador().instalar(tmp_path, force=True)
        assert _chamadas_uv(tmp_path)[-1][-1] == "--force"

    def test_timeout_vira_falha(
        self, tmp_path: Path, bin_falso: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        _executavel(bin_falso / "uv", f"#!/bin/sh\n{SLEEP} 5\n")
        with pytest.raises(InstaladorFalhouError, match="tempo"):
            UvInstalador(timeout=0.2).instalar(tmp_path)
