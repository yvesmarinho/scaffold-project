# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_bug_tracker_duracao_orfa.py
TITULO: Duração acima de 24 h e fim da sessão órfã no session-time-tracker
DATA: 04/12/2026 16:50
MODIFICADO: 04/12/2026 16:51
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Bugs cobertos (debate 2.1 da fase 11 do obsidian-claude-system):

1. ``_format_duration`` usava ``timedelta.seconds``, que descarta os dias: uma
   sessão de 24 h 3 min 33 s era gravada como ``00:03:33``.
2. A sessão órfã (de outro dia, sem ``stop``) era fechada com o fim = agora (o
   próximo ``start``). Decisão do usuário (04/12/2026): com pausa aberta, o fim é
   o início dessa pausa; sem pausa aberta, 23:59:59 do dia em que a sessão
   começou (America/Sao_Paulo); retomada depois da meia-noite prevalece. O fim
   estimado é marcado com ``fim_estimado`` em ``pause_details`` (o esquema do
   CSV não muda).
"""

from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

_TRACKERS = {
    "scripts": Path(__file__).resolve().parent.parent
    / "scripts"
    / "session-time-tracker.py",
    "template": Path(__file__).resolve().parent.parent
    / "scaffold"
    / "templates"
    / "runtime"
    / "scripts"
    / "session-time-tracker.py",
}


@pytest.fixture(params=sorted(_TRACKERS), ids=sorted(_TRACKERS))
def tracker(request: pytest.FixtureRequest, tmp_path: Path) -> ModuleType:
    """Carrega cada cópia do rastreador com estado e histórico em ``tmp_path``."""
    spec = importlib.util.spec_from_file_location(
        f"session_time_tracker_{request.param}", _TRACKERS[request.param]
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.STATE_DIR = tmp_path
    module.STATE_FILE = tmp_path / "current.json"
    module.HISTORY_CSV = tmp_path / "history.csv"
    return module


def _estado(
    inicio: str, pausas: list[dict] | None = None, aberta: dict | None = None
) -> dict:
    return {
        "session_date": inicio[:10],
        "start_time": inicio,
        "pauses": pausas or [],
        "current_pause": aberta,
        "status": "active",
    }


def _fechar(tracker: ModuleType, estado: dict) -> dict[str, str]:
    tracker.STATE_FILE.write_text(json.dumps(estado), encoding="utf-8")
    tracker._force_finish_orphan(estado)
    with open(tracker.HISTORY_CSV, encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    assert len(linhas) == 1
    return linhas[0]


# --- bug 1: duração acima de 24 h ----------------------------------------------


@pytest.mark.parametrize(
    ("segundos", "esperado"),
    [
        (0, "00:00:00"),
        (3599, "00:59:59"),
        (86_400, "24:00:00"),
        (86_400 + 213, "24:03:33"),
        (6 * 86_400 + 5353, "145:29:13"),
        (59.9, "00:00:59"),
    ],
)
def test_format_duration_soma_os_dias(
    tracker: ModuleType, segundos: float, esperado: str
) -> None:
    assert tracker._format_duration(segundos) == esperado


def test_format_duration_negativa_e_recusada(tracker: ModuleType) -> None:
    with pytest.raises(ValueError):
        tracker._format_duration(-1)


# --- bug 2: fim da sessão órfã ---------------------------------------------------


def test_orfa_sem_pausa_fecha_no_fim_do_dia(tracker: ModuleType) -> None:
    linha = _fechar(tracker, _estado("2026-05-24T12:09:00-03:00"))
    assert linha["end_time"] == "2026-05-24T23:59:59-03:00"
    assert linha["total_duration"] == "11:50:59"
    assert linha["net_duration"] == "11:50:59"
    assert linha["pause_details"] == "fim_estimado"


def test_orfa_com_pausa_aberta_fecha_no_inicio_da_pausa(tracker: ModuleType) -> None:
    feita = {
        "reason": "café",
        "start": "2026-05-24T10:00:00-03:00",
        "end": "2026-05-24T10:15:00-03:00",
        "duration_seconds": 900.0,
    }
    aberta = {"reason": "almoço", "start": "2026-05-24T12:00:00-03:00"}
    linha = _fechar(tracker, _estado("2026-05-24T09:00:00-03:00", [feita], aberta))
    assert linha["end_time"] == "2026-05-24T12:00:00-03:00"
    assert linha["total_duration"] == "03:00:00"
    assert linha["pause_duration"] == "00:15:00"
    assert linha["net_duration"] == "02:45:00"
    assert linha["num_pauses"] == "1"
    assert linha["pause_details"] == "café:00:15:00; fim_estimado"


def test_orfa_retomada_depois_da_meia_noite_prevalece(tracker: ModuleType) -> None:
    pausa = {
        "reason": "jantar",
        "start": "2026-05-24T20:00:00-03:00",
        "end": "2026-05-25T00:30:00-03:00",
        "duration_seconds": 16_200.0,
    }
    linha = _fechar(tracker, _estado("2026-05-24T18:00:00-03:00", [pausa]))
    assert linha["end_time"] == "2026-05-25T00:30:00-03:00"
    assert linha["total_duration"] == "06:30:00"
    assert linha["net_duration"] == "02:00:00"


def test_orfa_iniciada_em_utc_legado_usa_o_dia_de_sao_paulo(
    tracker: ModuleType,
) -> None:
    """``Z`` legado: 01:30 UTC do dia 18 é 22:30 do dia 17 em São Paulo."""
    linha = _fechar(tracker, _estado("2026-11-18T01:30:00Z"))
    assert linha["end_time"] == "2026-11-17T23:59:59-03:00"
    assert linha["total_duration"] == "01:29:59"


def test_orfa_remove_o_estado(tracker: ModuleType) -> None:
    _fechar(tracker, _estado("2026-05-24T12:09:00-03:00"))
    assert not tracker.STATE_FILE.exists()


def test_orfa_sem_inicio_e_recusada(tracker: ModuleType) -> None:
    estado = _estado("2026-05-24T12:09:00-03:00")
    estado["start_time"] = ""
    tracker.STATE_FILE.write_text(json.dumps(estado), encoding="utf-8")
    with pytest.raises(ValueError):
        tracker._force_finish_orphan(estado)
    assert tracker.STATE_FILE.exists()
    assert not tracker.HISTORY_CSV.exists()
