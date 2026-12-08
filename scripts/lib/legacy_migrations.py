# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: legacy_migrations.py
TITULO: Migrações de projetos gerados por versões antigas do scaffold
DATA: 26/11/2026 13:55
MODIFICADO: 08/12/2026 15:58
VERSÃO: 1.1.0
DEPEND: (stdlib)
STATUS: DEV

Usado pelo ``--upgrade``. Hoje cobre o ADR-005: os prompt files
(``.github/prompts/``) deixaram de ser gerados e viraram skills. Projetos
antigos ainda têm a pasta; ela vai inteira para backup
(``.github/prompts.bak-<AAAAMMDD-HHMMSS>``), decisão do dono do projeto em
26/11/2026. O conteúdo não é comparado, e nada é apagado.

ADR-007: o gerenciamento de sessão passou a ser global (obsidian-claude-system).
``remove_legacy_session_files`` apaga o mecanismo antigo (comandos, scripts,
libs, skills, prompts e agente de sessão), mas preserva ``docs/SESSIONS/`` e
``.session-time/history.csv``, que são registro do projeto.

Histórico:
    1.0.0 (26/11/2026): archive_legacy_prompts.
    1.1.0 (08/12/2026): remove_legacy_session_files (ADR-007).
"""

from __future__ import annotations

import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from .config import CreatedItem, ProjectConfig

log = logging.getLogger(__name__)

_SP = ZoneInfo("America/Sao_Paulo")
LEGACY_PROMPTS_DIR = Path(".github") / "prompts"


def _destino_livre(origem: Path, carimbo: str) -> Path:
    """Primeiro ``prompts.bak-<carimbo>[-N]`` que ainda não existe."""
    base = origem.with_name(f"{origem.name}.bak-{carimbo}")
    destino, n = base, 0
    while destino.exists() or destino.is_symlink():
        n += 1
        destino = base.with_name(f"{base.name}-{n}")
    return destino


def archive_legacy_prompts(
    config: ProjectConfig, now: datetime | None = None
) -> CreatedItem:
    """
    Move ``.github/prompts/`` para ``.github/prompts.bak-<AAAAMMDD-HHMMSS>``.

    :param config: Configuração do projeto (usa ``project_path``).
    :type config: ProjectConfig
    :param now: Instante usado no nome do backup; default: agora em
        America/Sao_Paulo.
    :type now: datetime | None
    :return: ``updated`` (movido), ``skipped`` (sem a pasta) ou ``error``
        (falha de I/O; a pasta original fica onde estava).
    :rtype: CreatedItem

    :Example:

    >>> from pathlib import Path
    >>> LEGACY_PROMPTS_DIR.as_posix()
    '.github/prompts'
    """
    origem = config.project_path / LEGACY_PROMPTS_DIR
    if not origem.exists() and not origem.is_symlink():
        return CreatedItem(
            path=origem,
            kind="dir",
            status="skipped",
            message="sem .github/prompts/ legado (ADR-005)",
        )

    instante = now or datetime.now(_SP)
    destino = _destino_livre(origem, instante.strftime("%Y%m%d-%H%M%S"))
    try:
        shutil.move(str(origem), str(destino))
    except OSError as error:
        log.error("Falha ao mover %s para %s: %s", origem, destino, error)
        return CreatedItem(
            path=origem,
            kind="dir",
            status="error",
            message=f"não foi possível mover .github/prompts/: {error}",
        )
    log.info("Prompts legados movidos para %s", destino)
    return CreatedItem(
        path=destino,
        kind="dir",
        status="updated",
        message=(
            f"prompt files obsoletos (ADR-005) movidos para .github/{destino.name}/; "
            "as skills em .github/skills/ substituem. Apague o backup quando "
            "não precisar mais dele."
        ),
    )


# ---------------------------------------------------------------------------
# ADR-007 — sessão é global
# ---------------------------------------------------------------------------

# Padrões glob relativos à raiz do projeto. Só arquivos de sessão: o resto da
# pasta (outros comandos, libs, prompts, skills) fica.
LEGACY_SESSION_FILES: tuple[str, ...] = (
    ".claude/commands/session-start*.md",
    ".claude/commands/session-end*.md",
    ".claude/commands/session-manager*.md",
    "scripts/session-manager.py",
    "scripts/session-time-tracker.py",
    "scripts/lib/session_context.py",
    "scripts/lib/session_security.py",
    "scripts/lib/git_session.py",
    "scripts/lib/session_workflow.py",
    # versões antigas do scaffold
    "scripts/session-validate.py",
    "scripts/session-search.py",
    "scripts/session-index.py",
    "scripts/session-chat.py",
    "scripts/lib/session_docs.py",
    ".session-time/README.md",
    ".session-time/current.json",
    ".github/prompts/session-*.prompt.md",
    ".github/agents/session-manager.agent.md",
)
# Pastas que saem inteiras (só existem por causa da sessão).
LEGACY_SESSION_DIRS: tuple[str, ...] = (
    ".github/skills/session-start",
    ".github/skills/session-end",
    ".github/skills/session-start-first",
    ".claude/commands-removed-backup",
)


def _candidatos(raiz: Path) -> list[Path]:
    """Caminhos legados presentes (symlinks contam, mesmo quebrados)."""
    achados: set[Path] = set()
    for padrao in LEGACY_SESSION_FILES:
        achados.update(p for p in raiz.glob(padrao) if p.is_symlink() or p.is_file())
    for rel in LEGACY_SESSION_DIRS:
        pasta = raiz / rel
        if pasta.is_symlink() or pasta.exists():
            achados.add(pasta)
    return sorted(achados)


def _remover(caminho: Path) -> None:
    """Apaga sem seguir symlink: o link sai, o alvo fica."""
    if caminho.is_symlink() or not caminho.is_dir():
        caminho.unlink()
    else:
        shutil.rmtree(caminho)


def remove_legacy_session_files(config: ProjectConfig) -> list[CreatedItem]:
    """
    Remove o gerenciamento de sessão local de um projeto antigo (ADR-007).

    Idempotente; não sai da raiz do projeto; um symlink é removido sem tocar
    no alvo. ``docs/SESSIONS/`` e ``.session-time/history.csv`` ficam. A falha
    em um caminho vira item ``error`` e o lote continua.

    :param config: Configuração do projeto (usa ``project_path``).
    :type config: ProjectConfig
    :return: Um item ``removed`` ou ``error`` por caminho legado encontrado;
        lista vazia se não havia nada.
    :rtype: list[CreatedItem]

    :Example:

    >>> ".session-time/history.csv" in LEGACY_SESSION_FILES
    False
    """
    raiz = config.project_path
    raiz_real = raiz.resolve()
    itens: list[CreatedItem] = []
    for caminho in _candidatos(raiz):
        tipo: Literal["dir", "file"] = (
            "dir" if caminho.is_dir() and not caminho.is_symlink() else "file"
        )
        rel = caminho.relative_to(raiz).as_posix()
        if not caminho.parent.resolve().is_relative_to(raiz_real):
            log.warning("Ignorado (pasta aponta para fora do projeto): %s", rel)
            itens.append(
                CreatedItem(
                    path=caminho,
                    kind=tipo,
                    status="skipped",
                    message=f"{rel}: a pasta aponta para fora do projeto; remova à mão",
                )
            )
            continue
        try:
            _remover(caminho)
        except OSError as error:
            log.error("Falha ao remover %s: %s", rel, error)
            itens.append(
                CreatedItem(
                    path=caminho,
                    kind=tipo,
                    status="error",
                    message=f"não foi possível remover {rel}: {type(error).__name__}",
                )
            )
            continue
        log.info("Sessão local removida: %s", rel)
        itens.append(
            CreatedItem(
                path=caminho,
                kind=tipo,
                status="removed",
                message=f"{rel}: sessão agora é global (ADR-007)",
            )
        )
    return itens
