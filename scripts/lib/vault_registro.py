# -*- coding: utf-8 -*-
"""
NOME: vault_registro.py
TITULO: Cadastro do projeto no vault Obsidian via ``ocs projeto cadastrar``
DATA: 17/12/2026 15:16
MODIFICADO: 17/12/2026 15:16
VERSÃO: 0.1.0
DEPEND: lib.config, pyyaml

Fase 4, item 5, do plano de conclusão. Decisões D3–D5 de 17/12/2026
(``docs/planning/QUESTIONARIO-FASE4-REGISTRO-OBSIDIAN-2026-12-17.md``):

- a criação interativa cadastra o projeto (status ``ativo``, prioridade e
  contexto da criação, descrição cortada em 200 caracteres, slug padrão do
  core); ``--ci`` não cadastra;
- ``ocs`` ausente, vault fora do ar ou recusa do core só geram aviso;
- um cadastro bem-sucedido grava a marca ``vault`` no ``.scaffold-state.yaml``;
- o ``--upgrade`` sem a marca mostra uma linha de aviso, e
  ``--registrar-vault`` cadastra (o core é idempotente) e grava a marca.

O core não tem comando de consulta; a marca é o que diz ao scaffold que o
projeto já foi cadastrado.

HISTÓRICO:
    17/12/2026 15:16 - 0.1.0 - Criação (Fase 4, item 5).

STATUS: DEV
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yaml

from .config import PADRAO_CONTEXTO, PADRAO_PRIORIDADE, CreatedItem, ProjectConfig

log = logging.getLogger(__name__)

MAX_DESCRICAO = 200
TIMEOUT_CADASTRO = 60
STATUS_INICIAL = "ativo"
_STATE = ".scaffold-state.yaml"
_COMO_REGISTRAR = "depois rode `scaffold --upgrade --registrar-vault` no projeto"

Executor = Callable[..., "subprocess.CompletedProcess[Any]"]
Localizador = Callable[[str], "str | None"]


class MarcaNaoGravadaError(Exception):
    """O cadastro deu certo, mas a marca não entrou no ``.scaffold-state.yaml``."""


def cortar_descricao(texto: str, limite: int = MAX_DESCRICAO) -> str | None:
    """
    Descrição da nota: até ``limite`` caracteres, cortada entre palavras.

    :param texto: descrição do projeto.
    :param limite: tamanho máximo aceito pelo core.
    :return: a descrição, ou ``None`` se vazia.

    :Example:

    >>> cortar_descricao("  Uma frase.  ")
    'Uma frase.'
    >>> cortar_descricao("") is None
    True
    """
    limpo = " ".join((texto or "").split())
    if not limpo:
        return None
    if len(limpo) <= limite:
        return limpo
    corte = limpo[: limite - 1]
    espaco = corte.rfind(" ")
    if espaco <= 0:
        return limpo[:limite]
    return corte[:espaco].rstrip() + "…"


def comando_cadastro(config: ProjectConfig, ocs: str) -> list[str]:
    """
    Monta o ``ocs projeto cadastrar`` do projeto.

    Prioridade e contexto ausentes (projeto anterior ao item 7) usam os
    padrões ``media`` e ``pessoal``. O slug fica com o padrão do core (nome
    da pasta), que é o ``project_name``.

    :param config: configuração do projeto.
    :param ocs: caminho do executável ``ocs``.
    :return: a linha de comando.
    """
    cmd = [
        ocs, "projeto", "cadastrar",
        "--caminho", str(config.project_path),
        "--status", STATUS_INICIAL,
        "--prioridade", config.prioridade or PADRAO_PRIORIDADE,
        "--contexto", config.contexto or PADRAO_CONTEXTO,
    ]  # fmt: skip
    descricao = cortar_descricao(config.description)
    if descricao:
        cmd += ["--descricao", descricao]
    return [*cmd, "--json"]


def _ler_state(config: ProjectConfig) -> dict:
    caminho = config.project_path / _STATE
    dados = yaml.safe_load(caminho.read_text(encoding="utf-8"))
    if not isinstance(dados, dict):
        raise ValueError(f"{caminho} não é um mapeamento")
    return dados


def _marcar(config: ProjectConfig, slug: str, quando: str) -> None:
    caminho = config.project_path / _STATE
    try:
        dados = _ler_state(config)
        dados["vault"] = {"slug": slug, "cadastrado_em": quando}
        caminho.write_text(
            yaml.dump(
                dados, allow_unicode=True, default_flow_style=False, sort_keys=False
            ),
            encoding="utf-8",
        )
    except (OSError, ValueError, yaml.YAMLError) as erro:
        raise MarcaNaoGravadaError(str(erro)) from erro


def tem_marca(config: ProjectConfig) -> bool:
    """
    Diz se o state registra um cadastro no vault (``vault.cadastrado_em``).

    :param config: configuração do projeto.
    :return: ``True`` com a marca válida; ``False`` sem ela ou com state ilegível.
    """
    try:
        vault = _ler_state(config).get("vault")
    except (OSError, ValueError, yaml.YAMLError):
        return False
    return isinstance(vault, dict) and bool(vault.get("cadastrado_em"))


def _aviso(motivo: str) -> str:
    return f"projeto não cadastrado no vault ({motivo}); {_COMO_REGISTRAR}"


def cadastrar_no_vault(
    config: ProjectConfig,
    executar: Executor = subprocess.run,
    localizar: Localizador = shutil.which,
    timeout: int = TIMEOUT_CADASTRO,
    agora: str | None = None,
) -> CreatedItem:
    """
    Cadastra o projeto no vault e grava a marca no state. Nunca levanta.

    :param config: configuração do projeto (com o state já gravado).
    :param executar: ``subprocess.run`` (injetável nos testes).
    :param localizar: ``shutil.which`` (injetável nos testes).
    :param timeout: limite em segundos.
    :param agora: data/hora da marca (padrão: agora em America/Sao_Paulo).
    :return: ``created`` (nota nova), ``skipped`` (já cadastrado) ou
        ``warning`` (nada mudou, ou a marca não foi gravada).
    """
    alvo = Path("projects") / f"{config.project_name}.md"
    ocs = localizar("ocs")
    if ocs is None:
        return CreatedItem(alvo, "file", "warning", _aviso("ocs não instalado"))
    try:
        proc = executar(
            comando_cadastro(config, ocs),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as erro:
        log.warning("ocs projeto cadastrar falhou: %s", erro)
        return CreatedItem(alvo, "file", "warning", _aviso(f"ocs falhou: {erro}"))
    if proc.returncode != 0:
        detalhe = (proc.stderr or "").strip().splitlines()
        motivo = detalhe[-1].removeprefix("ocs: ") if detalhe else "sem detalhe"
        log.warning("ocs projeto cadastrar saiu com %s: %s", proc.returncode, motivo)
        return CreatedItem(alvo, "file", "warning", _aviso(motivo))
    try:
        resposta = json.loads(proc.stdout)
        slug = str(resposta["slug"])
        nota = Path(str(resposta["nota"]))
        criada = bool(resposta["criada"])
    except (ValueError, KeyError, TypeError) as erro:
        log.warning("Resposta inesperada do ocs: %r (%s)", proc.stdout, erro)
        return CreatedItem(
            alvo, "file", "warning", _aviso("resposta inesperada do ocs")
        )

    quando = agora or datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat(
        timespec="seconds"
    )
    try:
        _marcar(config, slug, quando)
    except MarcaNaoGravadaError as erro:
        log.warning("Marca do vault não gravada: %s", erro)
        return CreatedItem(
            nota, "file", "warning",
            f"cadastrado no vault, mas a marca não foi gravada no state ({erro})",
        )  # fmt: skip
    if criada:
        return CreatedItem(nota, "file", "created", "projeto cadastrado no vault")
    return CreatedItem(nota, "file", "skipped", "projeto já cadastrado no vault")


def aviso_registro_upgrade(config: ProjectConfig) -> str | None:
    """
    Linha de aviso do ``--upgrade`` quando o state não tem a marca do vault.

    :param config: configuração do projeto.
    :return: a linha, ou ``None`` com a marca.
    """
    if tem_marca(config):
        return None
    return (
        "⚠️  Projeto sem cadastro conhecido no vault Obsidian: rode "
        "`scaffold --upgrade --registrar-vault` (opcional: --prioridade, --contexto)"
    )
