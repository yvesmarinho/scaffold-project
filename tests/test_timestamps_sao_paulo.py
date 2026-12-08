# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_timestamps_sao_paulo.py
TITULO: Timestamps do release-manifest em America/Sao_Paulo
DATA: 17/11/2026 17:20
MODIFICADO: 08/12/2026 16:08
VERSÃO: 1.1.0
DEPEND: pytest
STATUS: DEV

Bugs cobertos:
- ``session-time-tracker.py``: timestamps em UTC (``Z``) e ``session_date``/detecção
  de sessão órfã pela data UTC — sessão iniciada após 21h (SP) caía no dia seguinte.
- ``lib/publish.publish_template``: ``created_at`` do manifesto em UTC e data do nome
  dos arquivos (``YYYYMMDD``) em UTC. Decisão do usuário (17/11/2026): SP com offset.

08/12/2026 - 1.1.0 - Os testes do ``session-time-tracker.py`` saíram com ele
(ADR-007, sessão é global).
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT / "scripts"))

from lib.publish import publish_template  # noqa: E402

# 01:30 UTC do dia 18 == 22:30 do dia 17 em São Paulo (UTC-3)
_VIRADA_UTC = datetime(2026, 11, 18, 1, 30, 0, tzinfo=UTC)


# --- release-manifest (publish) -----------------------------------------------


def _publish(tmp_path: Path, now: datetime | None = None):
    project = tmp_path / "proj"
    (project / "scripts").mkdir(parents=True)
    (project / "scripts" / "x.py").write_text("x = 1\n", encoding="utf-8")
    return publish_template(
        output_dir=tmp_path / "out", project_root=project, version="9.9.9", now=now
    )


def test_manifesto_created_at_em_sao_paulo(tmp_path: Path) -> None:
    result = _publish(tmp_path, _VIRADA_UTC)

    assert result.created_at == "2026-11-17T22:30:00-03:00"
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["created_at"] == "2026-11-17T22:30:00-03:00"


def test_manifesto_nome_dos_arquivos_usa_data_local(tmp_path: Path) -> None:
    result = _publish(tmp_path, _VIRADA_UTC)

    assert result.tarball_path.name == "enterprise-template-v9.9.9-20261117.tar.gz"
    assert result.manifest_path.name == "release-manifest-v9.9.9-20261117.json"


def test_manifesto_rejeita_datetime_sem_timezone(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="timezone"):
        _publish(tmp_path, datetime(2026, 11, 17, 22, 30))


def test_manifesto_default_com_offset(tmp_path: Path) -> None:
    result = _publish(tmp_path)

    assert datetime.fromisoformat(result.created_at).utcoffset() == timedelta(hours=-3)
