# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: backup.py
TITULO: Caminho de backup que nunca apaga um backup anterior diferente
DATA: 15/12/2026 15:08
MODIFICADO: 15/12/2026 15:09
VERSÃO: 1.0.0
DEPEND: (stdlib)
STATUS: DEV

Os mergers e o ``--force`` guardavam o arquivo do usuário em
``<nome>.backup`` sobrescrevendo o backup da rodada anterior; da 2ª rodada em
diante o original se perdia (docs/bugs/BUG-upgrade-backup-sobrescrito.md).

``caminho_backup`` devolve onde gravar o backup:

- ``<nome>.backup`` se estiver livre ou já guardar o mesmo conteúdo;
- senão ``<nome>.<AAAAMMDD-HHMMSS>.backup`` (America/Sao_Paulo), com sufixo
  ``-N`` se já existir. O nome termina em ``.backup`` e casa com ``*.backup``.

Histórico:
    1.0.0 (15/12/2026): versão inicial.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

_SP = ZoneInfo("America/Sao_Paulo")
SUFIXO = ".backup"


def caminho_backup(arquivo: Path, now: datetime | None = None) -> Path:
    """
    Escolhe o caminho do backup de ``arquivo`` sem apagar backup diferente.

    :param arquivo: Arquivo que vai ser copiado ou renomeado para o backup.
    :type arquivo: Path
    :param now: Instante usado no carimbo; precisa ter fuso. Default: agora
        em America/Sao_Paulo.
    :type now: datetime | None
    :return: Caminho onde gravar o backup.
    :rtype: Path
    :raises FileNotFoundError: ``arquivo`` não existe.
    :raises ValueError: ``now`` sem fuso horário.

    :Example:

    >>> import tempfile
    >>> pasta = Path(tempfile.mkdtemp())
    >>> _ = (pasta / "a.json").write_text("{}")
    >>> caminho_backup(pasta / "a.json").name
    'a.json.backup'
    """
    if not arquivo.is_file():
        raise FileNotFoundError(f"arquivo para backup não existe: {arquivo}")
    padrao = arquivo.with_name(arquivo.name + SUFIXO)
    if not padrao.exists() or padrao.read_bytes() == arquivo.read_bytes():
        return padrao

    instante = now if now is not None else datetime.now(_SP)
    if instante.tzinfo is None:
        raise ValueError("now precisa ter fuso horário (America/Sao_Paulo)")
    carimbo = instante.astimezone(_SP).strftime("%Y%m%d-%H%M%S")

    destino = arquivo.with_name(f"{arquivo.name}.{carimbo}{SUFIXO}")
    n = 0
    while destino.exists():
        n += 1
        destino = arquivo.with_name(f"{arquivo.name}.{carimbo}-{n}{SUFIXO}")
    return destino
