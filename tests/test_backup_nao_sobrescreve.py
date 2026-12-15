# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_backup_nao_sobrescreve.py
TITULO: O --upgrade nunca apaga um backup anterior do arquivo do usuário
DATA: 15/12/2026 15:08
MODIFICADO: 15/12/2026 15:08
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Validação de 15/12/2026 (docs/bugs/BUG-upgrade-backup-sobrescrito.md): cada
rodada do ``--upgrade`` reescrevia ``<arquivo>.backup``. Na 2ª rodada o backup
passava a guardar a versão já mesclada pela 1ª, e o original do usuário se
perdia. Além disso, o merge de JSON refazia o backup mesmo sem mudança.

Regras cobertas:

- ``caminho_backup``: usa ``<nome>.backup`` se estiver livre ou se já guardar
  o mesmo conteúdo; senão, ``<nome>.<AAAAMMDD-HHMMSS>.backup`` (casa com o
  padrão ``*.backup``), sem colidir com um backup que já exista;
- merge de JSON e de ``.code-workspace`` sem mudança → ``skipped``, sem
  backup e sem reescrever o arquivo;
- duas rodadas seguidas preservam o original do usuário em algum backup;
- ``_copy_file`` respeita o ``skipped`` de um merger (não vira ``drift``).
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from scripts.lib import project
from scripts.lib.backup import caminho_backup
from scripts.lib.issue_template_merge import IssueTemplateMerger
from scripts.lib.json_merge import JSONMerger, WorkspaceMerger

_SP = ZoneInfo("America/Sao_Paulo")
_AGORA = datetime(2026, 12, 15, 15, 8, 9, tzinfo=_SP)


def _json(dados: object) -> str:
    return json.dumps(dados, indent=2) + "\n"


def _backups(pasta: Path, nome: str) -> list[Path]:
    return sorted(p for p in pasta.iterdir() if p.name.startswith(nome + "."))


# ---------------------------------------------------------------------------
# caminho_backup
# ---------------------------------------------------------------------------


def test_caminho_backup_livre_usa_nome_padrao(tmp_path: Path) -> None:
    arquivo = tmp_path / "settings.json"
    arquivo.write_text("{}", encoding="utf-8")
    assert caminho_backup(arquivo, now=_AGORA) == tmp_path / "settings.json.backup"


def test_caminho_backup_com_mesmo_conteudo_reaproveita(tmp_path: Path) -> None:
    arquivo = tmp_path / "settings.json"
    arquivo.write_text('{"a": 1}', encoding="utf-8")
    (tmp_path / "settings.json.backup").write_text('{"a": 1}', encoding="utf-8")
    assert caminho_backup(arquivo, now=_AGORA) == tmp_path / "settings.json.backup"


def test_caminho_backup_diferente_nao_sobrescreve(tmp_path: Path) -> None:
    arquivo = tmp_path / "settings.json"
    arquivo.write_text('{"a": 2}', encoding="utf-8")
    (tmp_path / "settings.json.backup").write_text('{"a": 1}', encoding="utf-8")

    destino = caminho_backup(arquivo, now=_AGORA)

    assert destino == tmp_path / "settings.json.20261215-150809.backup"
    assert destino.name.endswith(".backup")


def test_caminho_backup_com_carimbo_ocupado_acrescenta_contador(
    tmp_path: Path,
) -> None:
    arquivo = tmp_path / "settings.json"
    arquivo.write_text('{"a": 3}', encoding="utf-8")
    (tmp_path / "settings.json.backup").write_text('{"a": 1}', encoding="utf-8")
    (tmp_path / "settings.json.20261215-150809.backup").write_text(
        '{"a": 2}', encoding="utf-8"
    )

    destino = caminho_backup(arquivo, now=_AGORA)

    assert destino == tmp_path / "settings.json.20261215-150809-1.backup"
    assert not destino.exists()


def test_caminho_backup_sem_arquivo_origem_falha(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        caminho_backup(tmp_path / "nao-existe.json", now=_AGORA)


def test_caminho_backup_rejeita_carimbo_sem_fuso(tmp_path: Path) -> None:
    arquivo = tmp_path / "settings.json"
    arquivo.write_text("{}", encoding="utf-8")
    (tmp_path / "settings.json.backup").write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError):
        caminho_backup(arquivo, now=datetime(2026, 12, 15, 15, 8))


# ---------------------------------------------------------------------------
# JSONMerger
# ---------------------------------------------------------------------------

_TEMPLATE = {"editor.formatOnSave": True, "files.exclude": {"**/.venv": True}}
_USUARIO = {"editor.rulers": [120], "minha.chave": "original"}


def test_json_merge_sem_mudanca_nao_cria_backup_nem_reescreve(
    tmp_path: Path,
) -> None:
    arquivo = tmp_path / "settings.json"
    # Já contém tudo o que o template traz, com formatação própria do usuário
    conteudo = json.dumps({**_TEMPLATE, **_USUARIO})
    arquivo.write_text(conteudo, encoding="utf-8")

    resultado = JSONMerger().merge(arquivo, _json(_TEMPLATE), interactive=False)

    assert resultado.status == "skipped"
    assert arquivo.read_text(encoding="utf-8") == conteudo
    assert _backups(tmp_path, "settings.json") == []


def test_json_merge_duas_rodadas_preserva_original(tmp_path: Path) -> None:
    arquivo = tmp_path / "settings.json"
    original = _json(_USUARIO)
    arquivo.write_text(original, encoding="utf-8")

    JSONMerger().merge(arquivo, _json(_TEMPLATE), interactive=False)
    # Entre as rodadas, o template ganha uma chave nova
    novo_template = {**_TEMPLATE, "editor.tabSize": 4}
    JSONMerger().merge(arquivo, _json(novo_template), interactive=False)

    conteudos = [
        p.read_text(encoding="utf-8") for p in _backups(tmp_path, "settings.json")
    ]
    assert original in conteudos
    assert json.loads(arquivo.read_text(encoding="utf-8"))["editor.tabSize"] == 4


def test_json_merge_overlay_invalido_nao_altera_nada(tmp_path: Path) -> None:
    arquivo = tmp_path / "settings.json"
    arquivo.write_text("{ // comentário JSONC\n}", encoding="utf-8")

    resultado = JSONMerger().merge(arquivo, _json(_TEMPLATE), interactive=False)

    assert resultado.status == "error"
    assert arquivo.read_text(encoding="utf-8") == "{ // comentário JSONC\n}"
    assert _backups(tmp_path, "settings.json") == []


# ---------------------------------------------------------------------------
# WorkspaceMerger
# ---------------------------------------------------------------------------

_WS_TEMPLATE = {
    "folders": [{"path": "."}],
    "settings": {"editor.formatOnSave": True},
    "extensions": {"recommendations": ["charliermarsh.ruff"]},
}


def test_workspace_merge_sem_mudanca_nao_cria_backup(tmp_path: Path) -> None:
    arquivo = tmp_path / "proj.code-workspace"
    WorkspaceMerger().merge(
        _escrito(arquivo, _json({"folders": [{"path": "."}]})),
        _json(_WS_TEMPLATE),
        interactive=False,
    )
    antes = arquivo.read_text(encoding="utf-8")
    for backup in _backups(tmp_path, "proj.code-workspace"):
        backup.unlink()

    resultado = WorkspaceMerger().merge(arquivo, _json(_WS_TEMPLATE), interactive=False)

    assert resultado.status == "skipped"
    assert arquivo.read_text(encoding="utf-8") == antes
    assert _backups(tmp_path, "proj.code-workspace") == []


def test_workspace_merge_duas_rodadas_preserva_original(tmp_path: Path) -> None:
    arquivo = tmp_path / "proj.code-workspace"
    original = _json({"folders": [{"path": "."}, {"path": "../libs"}]})
    arquivo.write_text(original, encoding="utf-8")

    WorkspaceMerger().merge(arquivo, _json(_WS_TEMPLATE), interactive=False)
    novo = {**_WS_TEMPLATE, "settings": {"editor.formatOnSave": True, "x.y": 1}}
    WorkspaceMerger().merge(arquivo, _json(novo), interactive=False)

    conteudos = [
        p.read_text(encoding="utf-8") for p in _backups(tmp_path, "proj.code-workspace")
    ]
    assert original in conteudos


def _escrito(caminho: Path, conteudo: str) -> Path:
    caminho.write_text(conteudo, encoding="utf-8")
    return caminho


# ---------------------------------------------------------------------------
# IssueTemplateMerger (markdown com frontmatter)
# ---------------------------------------------------------------------------

_ISSUE_TEMPLATE = (
    "---\nname: Bug\nabout: Reportar bug\nlabels: [bug]\n---\n\n## Descrição\n"
)


def test_issue_template_duas_rodadas_preserva_original(tmp_path: Path) -> None:
    pasta = tmp_path / ".github" / "ISSUE_TEMPLATE"
    pasta.mkdir(parents=True)
    arquivo = pasta / "bug_report.md"
    original = "---\nname: Meu bug\n---\n\nTexto do usuário\n"
    arquivo.write_text(original, encoding="utf-8")

    IssueTemplateMerger().merge(arquivo, _ISSUE_TEMPLATE, interactive=False)
    novo = _ISSUE_TEMPLATE.replace("labels: [bug]", "labels: [bug]\nassignees: [eu]")
    IssueTemplateMerger().merge(arquivo, novo, interactive=False)

    conteudos = [
        p.read_text(encoding="utf-8") for p in _backups(pasta, "bug_report.md")
    ]
    assert original in conteudos


# ---------------------------------------------------------------------------
# _copy_file: o skipped de um merger é a palavra final
# ---------------------------------------------------------------------------


def test_copy_file_json_sem_mudanca_e_skipped_e_nao_drift(tmp_path: Path) -> None:
    src = tmp_path / "upstream" / "settings.json"
    src.parent.mkdir()
    src.write_text(_json(_TEMPLATE), encoding="utf-8")
    dst = tmp_path / "proj" / "settings.json"
    dst.parent.mkdir()
    dst.write_text(json.dumps({**_TEMPLATE, **_USUARIO}), encoding="utf-8")
    antes = dst.read_text(encoding="utf-8")

    resultado = project._copy_file(src, dst, force=True)

    assert resultado.status == "skipped"
    assert dst.read_text(encoding="utf-8") == antes
    assert _backups(dst.parent, "settings.json") == []
