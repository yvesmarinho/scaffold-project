# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: legacy_migrations.py
TITULO: Migrações de projetos gerados por versões antigas do scaffold
DATA: 26/11/2026 13:55
MODIFICADO: 17/12/2026 10:20
VERSÃO: 1.6.0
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

Projetos gerados usam ruff (15/12/2026). ``migrate_formatter_to_ruff`` tira
black, flake8 e isort da configuração do VS Code de projetos antigos, que o
merge aditivo do ``settings.json`` não remove.

ADR-003, decisão 6 (concluída em 16/12/2026): ``.copilot-rules.md`` vem só
do template versionado. ``detach_shared_copilot_rules`` troca o symlink
antigo para o ``.copilot-shared`` externo por uma cópia do template.

Histórico:
    1.0.0 (26/11/2026): archive_legacy_prompts.
    1.1.0 (08/12/2026): remove_legacy_session_files (ADR-007).
    1.2.0 (15/12/2026): migrate_formatter_to_ruff (black/flake8/isort → ruff).
    1.3.0 (15/12/2026): remove_empty_readme_blocks (blocos vazios Auto-Added).
    1.4.0 (16/12/2026): detach_shared_copilot_rules (ADR-003, decisão 6).
    1.4.1 (16/12/2026): sem backup quando o alvo do symlink fica fora do projeto.
    1.5.0 (17/12/2026): restore_consolidated_copilot_rules (D1.b) e
        remove_broad_gitignore_patterns (D4.b), fase 3 do upgrade idempotente.
    1.6.0 (17/12/2026): archive_orphan_speckit_agents (achado 4 da validação).
"""

from __future__ import annotations

import json
import logging
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo

from .backup import caminho_backup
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


# ---------------------------------------------------------------------------
# black / flake8 / isort → ruff (15/12/2026)
# ---------------------------------------------------------------------------

FORMATTER_BLACK = "ms-python.black-formatter"
FORMATTER_RUFF = "charliermarsh.ruff"
LEGACY_SETTING_PREFIXES: tuple[str, ...] = ("python.linting.", "flake8.", "isort.")
LEGACY_EXTENSIONS: tuple[str, ...] = (
    FORMATTER_BLACK,
    "ms-python.flake8",
    "ms-python.isort",
)


def _limpar_settings(settings: dict[str, Any], python: bool) -> list[str]:
    """Aplica a migração num dict de settings; devolve o que mudou."""
    mudancas = [k for k in settings if k.startswith(LEGACY_SETTING_PREFIXES)]
    for chave in mudancas:
        del settings[chave]
    if settings.get("editor.defaultFormatter") == FORMATTER_BLACK:
        del settings["editor.defaultFormatter"]
        mudancas.append("editor.defaultFormatter (black)")
    bloco = settings.get("[python]")
    if isinstance(bloco, dict):
        if bloco.get("editor.defaultFormatter") == FORMATTER_BLACK:
            bloco["editor.defaultFormatter"] = FORMATTER_RUFF
            mudancas.append("[python] formatter black → ruff")
    elif python and mudancas:
        settings["[python]"] = {"editor.defaultFormatter": FORMATTER_RUFF}
        mudancas.append("[python] formatter ruff")
    return mudancas


def _limpar_recomendacoes(recomendacoes: list[Any], python: bool) -> list[str]:
    """Troca as extensões antigas pelo ruff, in-place; devolve o que mudou."""
    removidas = [e for e in recomendacoes if e in LEGACY_EXTENSIONS]
    if not removidas:
        return []
    recomendacoes[:] = [e for e in recomendacoes if e not in LEGACY_EXTENSIONS]
    if python and FORMATTER_RUFF not in recomendacoes:
        recomendacoes.append(FORMATTER_RUFF)
    return [f"extensão {e}" for e in removidas]


class _JsonInvalido(ValueError):
    """Arquivo que não é JSON puro (ex.: comentários) ou de forma inesperada."""


def _migrar_dados(nome: str, dados: Any, python: bool) -> list[str]:
    if not isinstance(dados, dict):
        raise _JsonInvalido("a raiz não é um objeto JSON")
    if nome == "settings.json":
        return _limpar_settings(dados, python)
    if nome == "extensions.json":
        rec = dados.get("recommendations", [])
        if not isinstance(rec, list):
            raise _JsonInvalido("recommendations não é uma lista")
        return _limpar_recomendacoes(rec, python)
    # <projeto>.code-workspace: settings + extensions.recommendations
    mudancas: list[str] = []
    settings = dados.get("settings")
    if isinstance(settings, dict):
        mudancas += _limpar_settings(settings, python)
    extensoes = dados.get("extensions")
    if isinstance(extensoes, dict):
        rec = extensoes.get("recommendations", [])
        if not isinstance(rec, list):
            raise _JsonInvalido("extensions.recommendations não é uma lista")
        mudancas += _limpar_recomendacoes(rec, python)
    return mudancas


def migrate_formatter_to_ruff(config: ProjectConfig) -> list[CreatedItem]:
    """
    Tira black, flake8 e isort da configuração do VS Code de um projeto antigo.

    Arquivos: ``.vscode/settings.json``, ``.vscode/extensions.json`` e
    ``<projeto>.code-workspace``. Remove ``python.linting.*``, ``flake8.*``,
    ``isort.*``, o ``editor.defaultFormatter`` com black e as extensões
    black-formatter, flake8 e isort; em projeto Python, o bloco ``[python]``
    passa a formatar com o ruff. O resto do arquivo é preservado.

    Idempotente. JSON com comentários (JSONC) ou de forma inesperada não é
    reescrito: vira ``warning`` pedindo ajuste à mão. ``.vscode`` que aponta
    para fora do projeto vira ``skipped``. Falha de escrita vira ``error`` e o
    lote continua.

    :param config: Configuração do projeto (usa ``project_path``,
        ``project_name`` e ``language``).
    :type config: ProjectConfig
    :return: Um item por arquivo alterado ou com problema; lista vazia se não
        havia nada a migrar.
    :rtype: list[CreatedItem]

    :Example:

    >>> s = {"isort.args": [], "minha": 1}
    >>> _limpar_settings(s, python=False)
    ['isort.args']
    >>> s
    {'minha': 1}
    """
    raiz = config.project_path
    raiz_real = raiz.resolve()
    python = config.language == "python"
    alvos = [
        raiz / ".vscode" / "settings.json",
        raiz / ".vscode" / "extensions.json",
        raiz / f"{config.project_name}.code-workspace",
    ]
    itens: list[CreatedItem] = []
    for arquivo in alvos:
        if not arquivo.is_file():
            continue
        rel = arquivo.relative_to(raiz).as_posix()
        if not arquivo.parent.resolve().is_relative_to(raiz_real):
            log.warning("Ignorado (pasta aponta para fora do projeto): %s", rel)
            itens.append(
                CreatedItem(
                    path=arquivo,
                    kind="file",
                    status="skipped",
                    message=f"{rel}: a pasta aponta para fora do projeto; ajuste à mão",
                )
            )
            continue
        try:
            dados = json.loads(arquivo.read_text(encoding="utf-8"))
            mudancas = _migrar_dados(arquivo.name, dados, python)
        except (
            OSError,
            UnicodeDecodeError,
            json.JSONDecodeError,
            _JsonInvalido,
        ) as erro:
            log.warning("Não migrado para ruff (%s): %s", rel, erro)
            itens.append(
                CreatedItem(
                    path=arquivo,
                    kind="file",
                    status="warning",
                    message=(
                        f"{rel}: não é JSON puro ({type(erro).__name__}); "
                        "troque black/flake8/isort por ruff à mão"
                    ),
                )
            )
            continue
        if not mudancas:
            continue
        try:
            arquivo.write_text(
                json.dumps(dados, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        except OSError as erro:
            log.error("Falha ao gravar %s: %s", rel, erro)
            itens.append(
                CreatedItem(
                    path=arquivo,
                    kind="file",
                    status="error",
                    message=f"não foi possível gravar {rel}: {type(erro).__name__}",
                )
            )
            continue
        log.info("Formatter migrado para ruff: %s (%s)", rel, ", ".join(mudancas))
        itens.append(
            CreatedItem(
                path=arquivo,
                kind="file",
                status="updated",
                message=f"{rel}: black/flake8/isort → ruff ({', '.join(mudancas)})",
            )
        )
    return itens


# Bloco que o ReadmeMerger gravava sem nenhuma seção dentro (corrigido em
# 15/12/2026); aceita o nome antigo (Enterprise) e o novo (Scaffold).
_BLOCO_README_VAZIO = re.compile(
    r"---\n\n<!-- (?:Enterprise|Scaffold) Template Sections \(Auto-Added\) -->\n"
    r"\s*---\n\n<!-- Original Sections Below -->\n*"
)
_PASTAS_IGNORADAS = frozenset({".git", "node_modules", ".venv"})


def remove_empty_readme_blocks(config: ProjectConfig) -> list[CreatedItem]:
    """
    Remove os blocos vazios ``Template Sections (Auto-Added)`` dos README.

    O ``ReadmeMerger`` antigo gravava o bloco em todo ``README.md`` do projeto
    mesmo sem nada a acrescentar, e mais um a cada ``--upgrade``. Só blocos
    vazios saem; um bloco com seções dentro é preservado. ``.git``,
    ``node_modules`` e ``.venv`` são ignorados. Idempotente. Falha de leitura
    ou escrita vira ``error`` e o lote continua.

    :param config: Configuração do projeto (usa ``project_path``).
    :type config: ProjectConfig
    :return: Um item por README alterado ou com erro; lista vazia se não havia
        bloco vazio.
    :rtype: list[CreatedItem]

    :Example:

    >>> bloco = (
    ...     "---\\n\\n<!-- Enterprise Template Sections (Auto-Added) -->\\n\\n\\n\\n"
    ...     "---\\n\\n<!-- Original Sections Below -->\\n\\n"
    ... )
    >>> _BLOCO_README_VAZIO.sub("", "# P\\n\\n" + bloco + "## A\\n")
    '# P\\n\\n## A\\n'
    """
    raiz = config.project_path
    itens: list[CreatedItem] = []
    for readme in sorted(raiz.rglob("README.md")):
        rel_partes = readme.relative_to(raiz).parts
        if _PASTAS_IGNORADAS.intersection(rel_partes) or not readme.is_file():
            continue
        rel = Path(*rel_partes).as_posix()
        try:
            texto = readme.read_text(encoding="utf-8")
            limpo, n = _BLOCO_README_VAZIO.subn("", texto)
            if not n:
                continue
            readme.write_text(limpo.rstrip("\n") + "\n", encoding="utf-8")
        except (OSError, UnicodeDecodeError) as erro:
            log.error("Falha ao limpar %s: %s", rel, erro)
            itens.append(
                CreatedItem(
                    path=readme,
                    kind="file",
                    status="error",
                    message=f"não foi possível limpar {rel}: {type(erro).__name__}",
                )
            )
            continue
        log.info("README sem bloco vazio: %s (%d bloco(s))", rel, n)
        itens.append(
            CreatedItem(
                path=readme,
                kind="file",
                status="updated",
                message=f"{rel}: {n} bloco(s) vazio(s) 'Auto-Added' removido(s)",
            )
        )
    return itens


# ---------------------------------------------------------------------------
# .copilot-rules.md: symlink para o .copilot-shared → cópia do template
# (ADR-003, decisão 6 — 16/12/2026)
# ---------------------------------------------------------------------------

COPILOT_RULES = ".copilot-rules.md"


def detach_shared_copilot_rules(
    config: ProjectConfig, template: Path
) -> list[CreatedItem]:
    """
    Troca o symlink ``.copilot-rules.md`` → ``.copilot-shared`` pela cópia do template.

    Projetos gerados antes de 16/12/2026 ligavam ``.copilot-rules.md`` ao
    arquivo externo ``~/Documentos/DevOps/.copilot-shared/rules/``. O alvo
    nunca é alterado. Backup em ``.copilot-rules.md.backup`` (nome livre
    escolhido por ``caminho_backup``) só quando o alvo, já resolvido, fica
    dentro do projeto: alvo externo continua onde está, e copiá-lo só
    espalharia o arquivo compartilhado, que acumulou dados de outros projetos
    (16/12/2026). Symlink quebrado vira cópia sem backup. Arquivo comum
    (inclusive editado) não é tocado.

    A ordem garante que nada se perde: o backup e a cópia nova são gravados
    antes de o symlink sair; qualquer falha deixa o symlink no lugar e vira
    item ``error``.

    :param config: Configuração do projeto (usa ``project_path``).
    :type config: ProjectConfig
    :param template: ``scaffold/templates/copilot/copilot-rules.md``.
    :type template: Path
    :return: Um item ``updated`` ou ``error``; lista vazia se não há symlink.
    :rtype: list[CreatedItem]

    :Example:

    >>> COPILOT_RULES
    '.copilot-rules.md'
    """
    link = config.project_path / COPILOT_RULES
    if not link.is_symlink():
        return []
    if not template.is_file():
        log.error("Template do copilot-rules ausente: %s", template)
        return [
            CreatedItem(
                path=link,
                kind="file",
                status="error",
                message=f"template ausente ({template}); symlink mantido",
            )
        ]
    novo = link.with_name(COPILOT_RULES + ".novo")
    try:
        mensagem = "symlink para o .copilot-shared trocado pela cópia do template"
        if link.exists():
            alvo = link.resolve()
            if alvo.is_relative_to(config.project_path.resolve()):
                backup = caminho_backup(link)
                shutil.copyfile(link, backup)
                mensagem += f"; conteúdo anterior em {backup.name}"
            else:
                mensagem += (
                    f"; conteúdo anterior continua em {alvo} "
                    "(fora do projeto, sem backup)"
                )
        shutil.copyfile(template, novo)
        novo.replace(link)
    except OSError as error:
        log.error("Falha ao trocar o symlink %s: %s", COPILOT_RULES, error)
        novo.unlink(missing_ok=True)
        return [
            CreatedItem(
                path=link,
                kind="file",
                status="error",
                message=f"{COPILOT_RULES}: não foi possível trocar o symlink: {type(error).__name__}",
            )
        ]
    log.info("%s: %s", COPILOT_RULES, mensagem)
    return [CreatedItem(path=link, kind="file", status="updated", message=mensagem)]


# ---------------------------------------------------------------------------
# .copilot-rules.md consolidado → template (decisão D1.b, 17/12/2026)
# ---------------------------------------------------------------------------

MARCADOR_CONSOLIDADO = "<!-- Consolidado de"


def restore_consolidated_copilot_rules(
    config: ProjectConfig, template: Path
) -> list[CreatedItem]:
    """
    Devolve ao template o ``.copilot-rules.md`` que a consolidação antiga misturou.

    Até 17/12/2026, todo upgrade fundia o ``.copilot-rules-<projeto>.md`` no
    ``.copilot-rules.md``, apagava o primeiro e deixava mais um comentário
    ``<!-- Consolidado de … -->`` (o arquivo crescia a cada upgrade). Agora
    vale o modelo de dois arquivos (D1.a): com o marcador, o conteúdo atual vai
    para backup (``caminho_backup``), o genérico volta a ser a cópia do
    template, e o plugin do Copilot recria o arquivo do projeto em seguida.

    Symlink não é tocado (é a vez de ``detach_shared_copilot_rules``).
    Qualquer falha vira item ``error`` e deixa o arquivo como estava.

    :param config: Configuração do projeto (usa ``project_path``).
    :type config: ProjectConfig
    :param template: ``scaffold/templates/copilot/copilot-rules.md``.
    :type template: Path
    :return: Um item ``updated`` ou ``error``; lista vazia se não há o que migrar.
    :rtype: list[CreatedItem]

    :Example:

    >>> MARCADOR_CONSOLIDADO
    '<!-- Consolidado de'
    """
    regras = config.project_path / COPILOT_RULES
    if regras.is_symlink() or not regras.is_file():
        return []
    try:
        if MARCADOR_CONSOLIDADO not in regras.read_text(encoding="utf-8"):
            return []
        if not template.is_file():
            raise FileNotFoundError(f"template ausente: {template}")
        backup = caminho_backup(regras)
        shutil.copyfile(regras, backup)
        novo = regras.with_name(COPILOT_RULES + ".novo")
        shutil.copyfile(template, novo)
        novo.replace(regras)
    except (OSError, UnicodeDecodeError) as error:
        log.error("Falha ao restaurar %s do template: %s", COPILOT_RULES, error)
        regras.with_name(COPILOT_RULES + ".novo").unlink(missing_ok=True)
        return [
            CreatedItem(
                path=regras,
                kind="file",
                status="error",
                message=f"{COPILOT_RULES} consolidado mantido: {error}",
            )
        ]
    mensagem = (
        f"{COPILOT_RULES} consolidado voltou ao template; "
        f"conteúdo anterior em {backup.name} "
        f"(regras do projeto: .copilot-rules-{config.project_name}.md)"
    )
    log.warning("%s", mensagem)
    return [CreatedItem(path=regras, kind="file", status="updated", message=mensagem)]


# ---------------------------------------------------------------------------
# .gitignore: padrões amplos do merger antigo (decisão D4.b, 17/12/2026)
# ---------------------------------------------------------------------------

GITIGNORE_BLOCO_INICIO = (
    "# === Enterprise Template Security (Auto-Added by Scaffold) ==="
)
GITIGNORE_BLOCO_FIM = "# === Original Content Below ==="
GITIGNORE_PADROES_AMPLOS = frozenset({"*secret*", "*password*", "*token*"})


def remove_broad_gitignore_patterns(config: ProjectConfig) -> list[CreatedItem]:
    """
    Tira ``*secret*``, ``*password*`` e ``*token*`` dos blocos "Auto-Added by Scaffold".

    O merger antigo do ``.gitignore`` punha esses padrões num bloco no topo,
    e o git passava a ignorar em silêncio arquivos legítimos
    (``token_service.py``, ``test_secrets_scan.py``…). Só as linhas dentro do
    bloco saem (de ``GITIGNORE_BLOCO_INICIO`` a ``GITIGNORE_BLOCO_FIM``); o
    mesmo padrão escrito pelo usuário em outra parte do arquivo fica.

    :param config: Configuração do projeto (usa ``project_path``).
    :type config: ProjectConfig
    :return: Um item ``updated`` ou ``error``; lista vazia se não há o que tirar.
    :rtype: list[CreatedItem]

    :Example:

    >>> sorted(GITIGNORE_PADROES_AMPLOS)
    ['*password*', '*secret*', '*token*']
    """
    gitignore = config.project_path / ".gitignore"
    if not gitignore.is_file():
        return []
    try:
        linhas = gitignore.read_text(encoding="utf-8").splitlines(keepends=True)
    except (OSError, UnicodeDecodeError) as error:
        log.error("Falha ao ler %s: %s", gitignore, error)
        return [
            CreatedItem(
                path=gitignore,
                kind="file",
                status="error",
                message=f".gitignore não lido: {error}",
            )
        ]
    novas: list[str] = []
    removidos: list[str] = []
    no_bloco = False
    for linha in linhas:
        limpa = linha.strip()
        if limpa == GITIGNORE_BLOCO_INICIO:
            no_bloco = True
        elif limpa == GITIGNORE_BLOCO_FIM:
            no_bloco = False
        elif no_bloco and limpa in GITIGNORE_PADROES_AMPLOS:
            removidos.append(limpa)
            continue
        novas.append(linha)
    if not removidos:
        return []
    try:
        gitignore.write_text("".join(novas), encoding="utf-8")
    except OSError as error:
        log.error("Falha ao gravar %s: %s", gitignore, error)
        return [
            CreatedItem(
                path=gitignore,
                kind="file",
                status="error",
                message=f".gitignore não gravado: {error}",
            )
        ]
    mensagem = "padrões amplos removidos do bloco Auto-Added: " + ", ".join(
        sorted(set(removidos))
    )
    log.info(".gitignore: %s", mensagem)
    return [
        CreatedItem(path=gitignore, kind="file", status="updated", message=mensagem)
    ]


# ---------------------------------------------------------------------------
# SpecKit do Copilot: agents do modo legado órfãos (achado 4, 17/12/2026)
# ---------------------------------------------------------------------------

AGENTS_DIR = Path(".github") / "agents"
_SPECIFY_MANIFESTOS = Path(".specify") / "integrations"
_SKILL_SPECKIT = re.compile(r"^\.github/skills/speckit-([A-Za-z0-9_-]+)/SKILL\.md$")


def _arquivos_do_manifesto(conteudo: bytes) -> set[str] | None:
    """Chaves de ``files`` de um manifesto do SpecKit; ``None`` se inválido."""
    try:
        dados = json.loads(conteudo)
    except (UnicodeDecodeError, ValueError):
        return None
    arquivos = dados.get("files") if isinstance(dados, dict) else None
    if not isinstance(arquivos, dict):
        return None
    return {rel for rel in arquivos if isinstance(rel, str)}


def archive_orphan_speckit_agents(
    config: ProjectConfig,
    manifestos_antes: dict[Path, bytes],
    now: datetime | None = None,
) -> list[CreatedItem]:
    """
    Move para ``.github/agents.bak-<carimbo>/`` os agents do SpecKit que ficaram órfãos.

    No modo legado, o SpecKit do Copilot instalava ``.github/agents/speckit.*``
    e ``.github/prompts/``. Com ``--skills`` ele passa a instalar
    ``.github/skills/`` e o manifesto novo deixa de listar os agents, que
    continuam no projeto duplicando as skills. São movidos (decisão de
    17/12/2026) só os ``*.agent.md`` de ``.github/agents/`` que:

    1. o manifesto anterior listava e o atual não lista; ou
    2. se chamam ``speckit.<cmd>.agent.md`` e duplicam a skill
       ``.github/skills/speckit-<cmd>/SKILL.md`` registrada num manifesto atual
       (projetos da época da v1.7.1, em que o próprio scaffold copiava os
       agents e não havia manifesto).

    Agents customizados ficam. Os prompts ficam para ``archive_legacy_prompts``.
    Manifesto ilegível não conta para nenhuma das regras.

    :param config: Configuração do projeto (usa ``project_path``).
    :type config: ProjectConfig
    :param manifestos_antes: Conteúdo dos manifestos lido antes do
        ``specify init`` (``project._manifestos_specify``).
    :type manifestos_antes: dict[Path, bytes]
    :param now: Instante usado no nome do backup; default: agora em
        America/Sao_Paulo.
    :type now: datetime | None
    :return: Um item ``updated`` ou ``error``; lista vazia se não há órfãos.
    :rtype: list[CreatedItem]

    :Example:

    >>> AGENTS_DIR.as_posix()
    '.github/agents'
    """
    raiz = config.project_path
    pasta = raiz / AGENTS_DIR
    dentro = pasta.resolve()
    atuais_por_manifesto: dict[Path, set[str]] = {}
    for manifesto in sorted((raiz / _SPECIFY_MANIFESTOS).glob("*.manifest.json")):
        try:
            atuais = _arquivos_do_manifesto(manifesto.read_bytes())
        except OSError:
            atuais = None
        if atuais is not None:
            atuais_por_manifesto[manifesto] = atuais

    candidatos: set[str] = set()
    # 1. listados no manifesto anterior e fora do atual
    for manifesto, conteudo in manifestos_antes.items():
        anteriores = _arquivos_do_manifesto(conteudo)
        atuais = atuais_por_manifesto.get(manifesto)
        if anteriores is not None and atuais is not None:
            candidatos |= anteriores - atuais
    # 2. copiados pelo scaffold antigo (v1.7.1), sem manifesto: o agent
    #    speckit.<cmd> duplica a skill speckit-<cmd> que o specify instalou
    for atuais in atuais_por_manifesto.values():
        for rel in atuais:
            skill = _SKILL_SPECKIT.match(rel)
            if skill:
                candidatos.add(f"{AGENTS_DIR.as_posix()}/speckit.{skill[1]}.agent.md")

    # o que algum manifesto atual ainda registra é do specify: fica
    gerenciados = set().union(*atuais_por_manifesto.values())
    orfaos = {
        caminho
        for caminho in (raiz / rel for rel in candidatos - gerenciados)
        if caminho.name.endswith(".agent.md")
        and caminho.parent.resolve() == dentro
        and caminho.is_file()
        and not caminho.is_symlink()
    }
    if not orfaos:
        return []

    instante = now or datetime.now(_SP)
    destino = _destino_livre(pasta, instante.strftime("%Y%m%d-%H%M%S"))
    movidos: list[str] = []
    try:
        destino.mkdir(parents=True)
        for caminho in sorted(orfaos):
            shutil.move(str(caminho), str(destino / caminho.name))
            movidos.append(caminho.name)
    except OSError as error:
        log.error("Falha ao arquivar agents órfãos do SpecKit: %s", error)
        return [
            CreatedItem(
                path=pasta,
                kind="dir",
                status="error",
                message=(
                    f"agents órfãos do SpecKit não arquivados ({error}); "
                    f"já movidos para .github/{destino.name}/: {len(movidos)}"
                ),
            )
        ]
    mensagem = (
        f"{len(movidos)} agent(s) do SpecKit em modo legado movidos para "
        f".github/{destino.name}/; as skills em .github/skills/ substituem. "
        "Apague o backup quando não precisar mais dele."
    )
    log.info("%s", mensagem)
    return [CreatedItem(path=destino, kind="dir", status="updated", message=mensagem)]
