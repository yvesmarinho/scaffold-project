# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_runtime_versoes_conhecidas.py
TITULO: O --upgrade atualiza scripts de runtime que estão numa versão antiga intacta
DATA: 15/12/2026 15:08
MODIFICADO: 15/12/2026 15:09
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Validação de 15/12/2026 (docs/bugs/BUG-upgrade-nao-propaga-fix-sanitize.md): o
``sanitize.py`` com o vazamento de secrets no log (corrigido no PR #75) ficava
nos projetos antigos, porque todo arquivo diferente do upstream era ``drift`` e
só o ``--force`` o substituía.

Regra nova: ``scaffold/templates/runtime/versoes-conhecidas.json`` lista o
sha256 de todas as versões já publicadas de cada arquivo de runtime. Se o
arquivo do projeto bate com uma delas, o usuário não o editou: o upgrade
atualiza (com backup). Se não bate com nenhuma, continua ``drift``.

O manifesto precisa conter a versão atual de cada arquivo: assim, quem muda um
arquivo de runtime é obrigado a regenerá-lo (``make runtime-hashes``), e a
versão anterior fica registrada.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.lib import project

_RAIZ = Path(__file__).resolve().parents[1]
_MANIFESTO = _RAIZ / "scaffold" / "templates" / "runtime" / "versoes-conhecidas.json"


def _sha(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


# ---------------------------------------------------------------------------
# Manifesto
# ---------------------------------------------------------------------------


def test_manifesto_cobre_todos_os_arquivos_de_runtime() -> None:
    dados = json.loads(_MANIFESTO.read_text(encoding="utf-8"))
    arquivos = dados["arquivos"]
    assert dados["schema_version"] == 1
    assert set(arquivos) == set(project.RUNTIME_FILES)


@pytest.mark.parametrize("rel", project.RUNTIME_FILES)
def test_manifesto_contem_versao_atual(rel: str) -> None:
    arquivos = json.loads(_MANIFESTO.read_text(encoding="utf-8"))["arquivos"]
    atual = _sha((project.RUNTIME_SCRIPTS_DIR / rel).read_bytes())
    assert atual in arquivos[rel], (
        f"{rel} mudou: rode `make runtime-hashes` para registrar a versão nova"
    )


def test_gerador_em_modo_check_aprova_o_manifesto() -> None:
    proc = subprocess.run(
        [sys.executable, "scripts/gerar_versoes_runtime.py", "--check"],
        cwd=_RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


# ---------------------------------------------------------------------------
# _copy_file com versões conhecidas
# ---------------------------------------------------------------------------

_VULNERAVEL = b"def get_security_report(text):\n    return text[:20]  # vaza\n"


@pytest.fixture
def runtime_falso(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Runtime upstream falso com sanitize.py novo e a versão vulnerável conhecida."""
    upstream = tmp_path / "runtime" / "scripts"
    (upstream / "lib").mkdir(parents=True)
    (upstream / "lib" / "sanitize.py").write_text(
        "def get_security_report(text):\n    return 'tipo: 1'\n", encoding="utf-8"
    )
    monkeypatch.setattr(project, "RUNTIME_SCRIPTS_DIR", upstream)
    monkeypatch.setattr(
        project,
        "_versoes_conhecidas",
        lambda: {"lib/sanitize.py": frozenset({_sha(_VULNERAVEL)})},
    )
    return upstream


def test_versao_antiga_intacta_e_atualizada_com_backup(
    runtime_falso: Path, tmp_path: Path
) -> None:
    dst = tmp_path / "proj" / "scripts" / "lib" / "sanitize.py"
    dst.parent.mkdir(parents=True)
    dst.write_bytes(_VULNERAVEL)

    resultado = project._copy_file(runtime_falso / "lib" / "sanitize.py", dst)

    assert resultado.status == "created"
    assert "versão anterior" in (resultado.message or "")
    assert dst.read_bytes() == (runtime_falso / "lib" / "sanitize.py").read_bytes()
    assert (dst.parent / "sanitize.py.backup").read_bytes() == _VULNERAVEL


def test_versao_editada_pelo_usuario_continua_drift(
    runtime_falso: Path, tmp_path: Path
) -> None:
    dst = tmp_path / "proj" / "scripts" / "lib" / "sanitize.py"
    dst.parent.mkdir(parents=True)
    editado = _VULNERAVEL + b"# minha alteracao\n"
    dst.write_bytes(editado)

    resultado = project._copy_file(runtime_falso / "lib" / "sanitize.py", dst)

    assert resultado.status == "drift"
    assert dst.read_bytes() == editado
    assert not (dst.parent / "sanitize.py.backup").exists()


def test_arquivo_fora_do_runtime_nao_usa_manifesto(
    runtime_falso: Path, tmp_path: Path
) -> None:
    src = tmp_path / "outro" / "sanitize.py"
    src.parent.mkdir()
    src.write_text("novo\n", encoding="utf-8")
    dst = tmp_path / "proj" / "sanitize.py"
    dst.parent.mkdir()
    dst.write_bytes(_VULNERAVEL)

    assert project._copy_file(src, dst).status == "drift"


def test_copy_support_libs_atualiza_sanitize_vulneravel(
    runtime_falso: Path, make_project_config
) -> None:
    for nome in ("__init__.py", "memory.py", "git_validators.py"):
        (runtime_falso / "lib" / nome).write_text("# lib\n", encoding="utf-8")
    cfg = make_project_config("programming", "python")
    dst = cfg.project_path / "scripts" / "lib" / "sanitize.py"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(_VULNERAVEL)

    resultados = project.copy_support_libs(cfg)

    por_nome = {r.path.name: r for r in resultados}
    assert por_nome["sanitize.py"].status == "created"
    assert b"vaza" not in dst.read_bytes()


def test_manifesto_ilegivel_cai_no_drift(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ruim = tmp_path / "versoes-conhecidas.json"
    ruim.write_text("{ quebrado", encoding="utf-8")
    monkeypatch.setattr(project, "_VERSOES_CONHECIDAS_JSON", ruim)
    project._carregar_versoes_conhecidas.cache_clear()
    try:
        assert project._carregar_versoes_conhecidas() == {}
    finally:
        project._carregar_versoes_conhecidas.cache_clear()
