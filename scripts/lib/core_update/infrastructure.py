# -*- coding: utf-8 -*-
"""
NOME: infrastructure.py
TITULO: Adaptadores do update-core — git, gh, uv, arquivos e caminhos
DATA: 15/12/2026 11:15
MODIFICADO: 17/12/2026 12:40
VERSÃO: 0.2.0
DEPEND: git, gh (clone), uv (instalação)

Regras do incidente de 08–09/12/2026:

- o git é sempre chamado com ``git -C <clone>``, nunca com ``cd``;
- o clone é dedicado ao core e fica numa tag (``checkout --detach``);
- ``uv run --frozen`` não reescreve o ``uv.lock`` do clone, que a trava do
  ``ocs-instalar`` recusaria como árvore suja.

Caminhos (variáveis vazias ou relativas são ignoradas):

- clone: ``$OCS_CORE_CLONE_DIR`` → ``$XDG_DATA_HOME/obsidian-claude-system/src``
  → ``~/.local/share/obsidian-claude-system/src``;
- registro: ``$XDG_STATE_HOME/obsidian-claude-system/instalacao.json``
  → ``~/.local/state/obsidian-claude-system/instalacao.json``;
- origem do clone: ``$OCS_CORE_REPO`` → ``yvesmarinho/obsidian-claude-system``.

HISTÓRICO:
    15/12/2026 11:15 - 0.1.0 - Criação (issue #98).

STATUS: DEV
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
from collections.abc import Mapping
from pathlib import Path

from .domain import (
    CloneError,
    FerramentaAusenteError,
    InstaladorFalhouError,
    RegistroInvalidoError,
    VersaoCore,
    VersaoInvalidaError,
    commit_valido,
)

log = logging.getLogger(__name__)

NOME_APP = "obsidian-claude-system"
REPO_PADRAO = "yvesmarinho/obsidian-claude-system"
_TIMEOUT_GIT = 300
_TIMEOUT_INSTALADOR = 900.0


# ---------------------------------------------------------------------------
# Caminhos
# ---------------------------------------------------------------------------


def _absoluta(env: Mapping[str, str], nome: str) -> Path | None:
    valor = env.get(nome, "").strip()
    if not valor:
        return None
    caminho = Path(valor)
    return caminho if caminho.is_absolute() else None


def pasta_clone(env: Mapping[str, str], home: Path) -> Path:
    """
    Pasta do clone dedicado do core.

    :Example:

    >>> pasta_clone({}, Path("/home/u"))
    PosixPath('/home/u/.local/share/obsidian-claude-system/src')
    """
    proprio = _absoluta(env, "OCS_CORE_CLONE_DIR")
    if proprio is not None:
        return proprio
    base = _absoluta(env, "XDG_DATA_HOME") or home / ".local" / "share"
    return base / NOME_APP / "src"


def arquivo_registro(env: Mapping[str, str], home: Path) -> Path:
    """
    Registro da instalação gravado pelo ``ocs-instalar``.

    :Example:

    >>> arquivo_registro({}, Path("/home/u"))
    PosixPath('/home/u/.local/state/obsidian-claude-system/instalacao.json')
    """
    base = _absoluta(env, "XDG_STATE_HOME") or home / ".local" / "state"
    return base / NOME_APP / "instalacao.json"


def origem_core(env: Mapping[str, str]) -> str:
    """
    Repositório de onde clonar (``gh repo clone``).

    :Example:

    >>> origem_core({})
    'yvesmarinho/obsidian-claude-system'
    """
    return env.get("OCS_CORE_REPO", "").strip() or REPO_PADRAO


def ler_versao(arquivo: Path) -> VersaoCore:
    """Lê ``scaffold/core-version``."""
    try:
        texto = arquivo.read_text(encoding="utf-8")
    except FileNotFoundError as erro:
        raise VersaoInvalidaError(f"{arquivo} não encontrado") from erro
    except (OSError, UnicodeDecodeError) as erro:
        raise VersaoInvalidaError(f"{arquivo} ilegível: {erro}") from erro
    return VersaoCore.de_texto(texto)


def _executavel(nome: str) -> str:
    caminho = shutil.which(nome)
    if caminho is None:
        raise FerramentaAusenteError(f"{nome} não encontrado no PATH")
    return caminho


# ---------------------------------------------------------------------------
# Registro
# ---------------------------------------------------------------------------


class RegistroJson:
    """Lê ``origem.commit`` do ``instalacao.json`` do core."""

    def __init__(self, arquivo: Path) -> None:
        self._arquivo = arquivo

    def commit_instalado(self) -> str | None:
        try:
            dados = json.loads(self._arquivo.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as erro:
            raise RegistroInvalidoError(f"{self._arquivo} ilegível: {erro}") from erro
        origem = dados.get("origem") if isinstance(dados, dict) else None
        commit = origem.get("commit") if isinstance(origem, dict) else None
        if not commit_valido(commit):
            raise RegistroInvalidoError(
                f"{self._arquivo} sem origem.commit válido (formato desconhecido)"
            )
        assert isinstance(commit, str)  # garantido por commit_valido
        return commit


# ---------------------------------------------------------------------------
# Clone dedicado
# ---------------------------------------------------------------------------


class GitRepositorioCore:
    """Clone dedicado do core, operado só com ``git -C``."""

    def __init__(self, caminho: Path, origem: str) -> None:
        self._caminho = caminho
        self._origem = origem
        self._git = _executavel("git")

    @property
    def caminho(self) -> Path:
        return self._caminho

    def _rodar(
        self, *args: str, erro: str, aceitar: tuple[int, ...] = (0,)
    ) -> subprocess.CompletedProcess[str]:
        cmd = [self._git, "-C", str(self._caminho), *args]
        try:
            proc = subprocess.run(
                cmd, capture_output=True, text=True, timeout=_TIMEOUT_GIT, check=False
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise CloneError(f"{erro}: {exc}") from exc
        if proc.returncode not in aceitar:
            raise CloneError(f"{erro}: {proc.stderr.strip() or proc.returncode}")
        return proc

    def existe(self) -> bool:
        return (self._caminho / ".git").exists()

    def clonar(self) -> None:
        gh = _executavel("gh")
        self._caminho.parent.mkdir(parents=True, exist_ok=True)
        cmd = [gh, "repo", "clone", self._origem, str(self._caminho)]
        try:
            proc = subprocess.run(
                cmd, capture_output=True, text=True, timeout=_TIMEOUT_GIT, check=False
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise CloneError(f"falha ao clonar {self._origem}: {exc}") from exc
        if proc.returncode != 0:
            raise CloneError(
                f"falha ao clonar {self._origem}: "
                f"{proc.stderr.strip() or proc.returncode}"
            )

    def buscar_tags(self) -> None:
        self._rodar(
            "fetch", "--quiet", "--tags", "--force", "origin",
            erro="falha ao buscar as tags do core",
        )  # fmt: skip

    def commit_da_tag(self, tag: str) -> str | None:
        proc = self._rodar(
            "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}^{{commit}}",
            erro=f"falha ao resolver a tag {tag}", aceitar=(0, 1),
        )  # fmt: skip
        commit = proc.stdout.strip()
        return commit if proc.returncode == 0 and commit_valido(commit) else None

    def tem_segredo(self) -> bool:
        return (self._caminho / ".secrets" / "obsidian.json").is_file()

    def trocar_para(self, tag: str) -> None:
        self._rodar(
            "checkout", "--quiet", "--detach", f"refs/tags/{tag}",
            erro=f"falha ao trocar o clone para {tag} (alterações locais no clone?)",
        )  # fmt: skip

    def e_ancestral(self, a: str, b: str) -> bool | None:
        try:
            proc = self._rodar(
                "merge-base", "--is-ancestor", a, b,
                erro="falha ao comparar commits", aceitar=(0, 1),
            )  # fmt: skip
        except CloneError:
            return None  # commit desconhecido no clone
        return proc.returncode == 0


# ---------------------------------------------------------------------------
# Instalador
# ---------------------------------------------------------------------------


class UvInstalador:
    """
    Prepara o ambiente do core e roda o ``ocs-instalar`` nele, em dois passos.

    1. ``uv sync --frozen --no-dev --project <clone>``: sem o grupo ``dev``,
       que no core depende da pasta vizinha ``../portfolio-generator``
       (17/12/2026: a validação real falhava com "Distribution not found").
    2. ``uv run --no-sync --project <clone> ocs-instalar --tudo --repo <clone>``.

    Separados porque o ``uv`` também sai com 2 em erro de ambiente, e o 2 do
    instalador significa "trava" (``SAIDA_RECUSA``): falha no passo 1 vira
    ``InstaladorFalhouError``, e o código devolvido é sempre o do instalador.
    """

    def __init__(self, timeout: float = _TIMEOUT_INSTALADOR) -> None:
        self._timeout = timeout

    def _rodar(self, cmd: list[str], etapa: str) -> int:
        log.info("%s: %s", etapa, " ".join(cmd[1:]))
        try:
            # Saída vai direto ao terminal (progresso visível).
            return subprocess.run(cmd, timeout=self._timeout, check=False).returncode
        except subprocess.TimeoutExpired as exc:
            raise InstaladorFalhouError(
                f"{etapa} excedeu o tempo limite ({self._timeout:g} s)"
            ) from exc
        except OSError as exc:
            raise InstaladorFalhouError(f"falha ao executar o uv: {exc}") from exc

    def instalar(self, clone: Path, force: bool = False) -> int:
        uv = _executavel("uv")
        sync = [uv, "sync", "--frozen", "--no-dev", "--project", str(clone)]
        codigo = self._rodar(sync, "Preparando o ambiente do core")
        if codigo != 0:
            raise InstaladorFalhouError(
                f"o uv não preparou o ambiente do core (saída {codigo}); "
                "veja a mensagem acima"
            )
        cmd = [
            uv, "run", "--no-sync", "--project", str(clone),
            "ocs-instalar", "--tudo", "--repo", str(clone),
        ]  # fmt: skip
        if force:
            cmd.append("--force")
        return self._rodar(cmd, "ocs-instalar")
