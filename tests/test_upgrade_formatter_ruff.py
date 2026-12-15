# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_upgrade_formatter_ruff.py
TITULO: O --upgrade tira black/flake8/isort da config do VS Code de projetos antigos
DATA: 15/12/2026 12:40
MODIFICADO: 15/12/2026 12:28
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Decisão do usuário (15/12/2026): projetos gerados usam ruff (PR #103) e o
``--upgrade`` limpa os projetos antigos. O merge do ``settings.json`` é
aditivo e não remove nada; esta migração remove, de forma explícita:

- chaves ``python.linting.*``, ``flake8.*`` e ``isort.*``;
- ``editor.defaultFormatter`` com o black (no topo); no bloco ``[python]``,
  o black é trocado pelo ruff;
- as extensões recomendadas ``black-formatter``, ``flake8`` e ``isort``.

Vale para ``.vscode/settings.json``, ``.vscode/extensions.json`` e
``<projeto>.code-workspace`` (que o ``--upgrade`` nunca reescreve).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.lib import legacy_migrations
from scripts.lib.legacy_migrations import migrate_formatter_to_ruff

BLACK = "ms-python.black-formatter"
RUFF = "charliermarsh.ruff"

_SETTINGS_ANTIGO = {
    "editor.defaultFormatter": BLACK,
    "editor.formatOnSave": True,
    "flake8.path": ["${workspaceFolder}/.venv/bin/flake8"],
    "flake8.args": [],
    "python.linting.enabled": True,
    "python.linting.flake8Enabled": True,
    "python.linting.mypyEnabled": True,
    "isort.args": ["--profile", "black"],
    "python.analysis.typeCheckingMode": "basic",
    "minha.chave": 42,
}
_EXTENSOES_ANTIGAS = [
    "ms-python.python",
    BLACK,
    "ms-python.flake8",
    "ms-python.isort",
    "minha.extensao",
]


def _escrever(caminho: Path, dados: object) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, indent=2) + "\n", encoding="utf-8")


def _ler(caminho: Path) -> dict:
    return json.loads(caminho.read_text(encoding="utf-8"))


@pytest.fixture
def antigo(make_project_config):
    cfg = make_project_config("programming", "python")
    raiz = cfg.project_path
    _escrever(raiz / ".vscode" / "settings.json", _SETTINGS_ANTIGO)
    _escrever(
        raiz / ".vscode" / "extensions.json", {"recommendations": _EXTENSOES_ANTIGAS}
    )
    _escrever(
        raiz / f"{cfg.project_name}.code-workspace",
        {
            "folders": [{"path": "."}],
            "settings": dict(_SETTINGS_ANTIGO),
            "extensions": {"recommendations": list(_EXTENSOES_ANTIGAS)},
        },
    )
    return cfg


# ---------------------------------------------------------------------------
# Falhas e bordas primeiro
# ---------------------------------------------------------------------------


def test_sem_arquivos_nao_faz_nada(make_project_config) -> None:
    cfg = make_project_config("programming", "python")
    assert migrate_formatter_to_ruff(cfg) == []


def test_json_com_comentario_nao_e_reescrito(make_project_config) -> None:
    cfg = make_project_config("programming", "python")
    arq = cfg.project_path / ".vscode" / "settings.json"
    arq.parent.mkdir(parents=True)
    texto = '{\n  // comentário do usuário\n  "isort.args": ["--profile", "black"]\n}\n'
    arq.write_text(texto, encoding="utf-8")
    itens = migrate_formatter_to_ruff(cfg)
    assert [i.status for i in itens] == ["warning"]
    assert "à mão" in itens[0].message
    assert arq.read_text(encoding="utf-8") == texto  # intacto


@pytest.mark.parametrize("conteudo", ["[]", '"texto"', "42"])
def test_raiz_que_nao_e_objeto_vira_warning(make_project_config, conteudo) -> None:
    cfg = make_project_config("programming", "python")
    arq = cfg.project_path / ".vscode" / "settings.json"
    arq.parent.mkdir(parents=True)
    arq.write_text(conteudo, encoding="utf-8")
    itens = migrate_formatter_to_ruff(cfg)
    assert [i.status for i in itens] == ["warning"]
    assert arq.read_text(encoding="utf-8") == conteudo


def test_recommendations_que_nao_e_lista_vira_warning(make_project_config) -> None:
    cfg = make_project_config("programming", "python")
    arq = cfg.project_path / ".vscode" / "extensions.json"
    _escrever(arq, {"recommendations": BLACK})
    itens = migrate_formatter_to_ruff(cfg)
    assert [i.status for i in itens] == ["warning"]


def test_falha_de_escrita_vira_error_e_segue(antigo, monkeypatch) -> None:
    original = Path.write_text

    def falha(self: Path, *args, **kwargs):
        if self.name == "settings.json":
            raise PermissionError("somente leitura")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", falha)
    itens = migrate_formatter_to_ruff(antigo)
    por_arquivo = {i.path.name: i.status for i in itens}
    assert por_arquivo["settings.json"] == "error"
    assert por_arquivo["extensions.json"] == "updated"  # o lote continua


def test_vscode_apontando_para_fora_do_projeto_e_ignorado(
    make_project_config, tmp_path: Path
) -> None:
    cfg = make_project_config("programming", "python")
    fora = tmp_path / "fora"
    _escrever(fora / "settings.json", _SETTINGS_ANTIGO)
    (cfg.project_path / ".vscode").symlink_to(fora, target_is_directory=True)
    itens = migrate_formatter_to_ruff(cfg)
    assert [i.status for i in itens] == ["skipped"]
    assert _ler(fora / "settings.json") == _SETTINGS_ANTIGO  # intacto


def test_settings_ja_limpo_nao_gera_item(make_project_config) -> None:
    cfg = make_project_config("programming", "python")
    limpo = {"[python]": {"editor.defaultFormatter": RUFF}, "minha.chave": 1}
    _escrever(cfg.project_path / ".vscode" / "settings.json", limpo)
    assert migrate_formatter_to_ruff(cfg) == []


# ---------------------------------------------------------------------------
# Migração
# ---------------------------------------------------------------------------


def test_settings_remove_chaves_antigas_e_preserva_as_do_usuario(antigo) -> None:
    migrate_formatter_to_ruff(antigo)
    s = _ler(antigo.project_path / ".vscode" / "settings.json")
    assert not [k for k in s if k.startswith(("python.linting.", "flake8.", "isort."))]
    assert "editor.defaultFormatter" not in s
    assert s["minha.chave"] == 42
    assert s["editor.formatOnSave"] is True
    assert s["python.analysis.typeCheckingMode"] == "basic"
    assert s["[python]"]["editor.defaultFormatter"] == RUFF


def test_bloco_python_com_black_vira_ruff(make_project_config) -> None:
    cfg = make_project_config("programming", "python")
    _escrever(
        cfg.project_path / ".vscode" / "settings.json",
        {"[python]": {"editor.defaultFormatter": BLACK, "editor.tabSize": 4}},
    )
    migrate_formatter_to_ruff(cfg)
    bloco = _ler(cfg.project_path / ".vscode" / "settings.json")["[python]"]
    assert bloco["editor.defaultFormatter"] == RUFF
    assert bloco["editor.tabSize"] == 4


def test_formatter_de_outra_linguagem_fica(make_project_config) -> None:
    cfg = make_project_config("programming", "typescript")
    settings = {"editor.defaultFormatter": "esbenp.prettier-vscode", "isort.args": []}
    _escrever(cfg.project_path / ".vscode" / "settings.json", settings)
    migrate_formatter_to_ruff(cfg)
    s = _ler(cfg.project_path / ".vscode" / "settings.json")
    assert s["editor.defaultFormatter"] == "esbenp.prettier-vscode"
    assert "isort.args" not in s
    assert "[python]" not in s  # projeto não Python não ganha bloco ruff


def test_extensoes_trocadas_e_as_do_usuario_preservadas(antigo) -> None:
    migrate_formatter_to_ruff(antigo)
    rec = _ler(antigo.project_path / ".vscode" / "extensions.json")["recommendations"]
    assert not {BLACK, "ms-python.flake8", "ms-python.isort"} & set(rec)
    assert RUFF in rec
    assert "minha.extensao" in rec
    assert len(rec) == len(set(rec))


def test_workspace_tambem_e_migrado(antigo) -> None:
    migrate_formatter_to_ruff(antigo)
    ws = _ler(antigo.project_path / f"{antigo.project_name}.code-workspace")
    assert "isort.args" not in ws["settings"]
    assert ws["settings"]["[python]"]["editor.defaultFormatter"] == RUFF
    assert BLACK not in ws["extensions"]["recommendations"]
    assert ws["folders"] == [{"path": "."}]


def test_itens_dizem_o_que_saiu(antigo) -> None:
    itens = migrate_formatter_to_ruff(antigo)
    assert {i.path.name for i in itens} == {
        "settings.json",
        "extensions.json",
        f"{antigo.project_name}.code-workspace",
    }
    assert all(i.status == "updated" for i in itens)
    settings = next(i for i in itens if i.path.name == "settings.json")
    assert "isort.args" in settings.message
    assert "ruff" in settings.message


def test_idempotente(antigo) -> None:
    migrate_formatter_to_ruff(antigo)
    antes = {
        p: p.read_text(encoding="utf-8")
        for p in antigo.project_path.rglob("*")
        if p.is_file()
    }
    assert migrate_formatter_to_ruff(antigo) == []
    depois = {p: p.read_text(encoding="utf-8") for p in antes}
    assert antes == depois


def test_upgrade_chama_a_migracao() -> None:
    fonte = (
        Path(__file__).resolve().parent.parent / "scripts/lib/flows/upgrade.py"
    ).read_text(encoding="utf-8")
    pos_merge = fonte.index("vscode.generate_extensions(cfg)")
    pos_migra = fonte.index("legacy_migrations.migrate_formatter_to_ruff(cfg)")
    assert pos_migra > pos_merge  # roda depois do merge do settings.json
    assert hasattr(legacy_migrations, "migrate_formatter_to_ruff")


# ---------------------------------------------------------------------------
# Integração: scaffold.py --upgrade num projeto com a config antiga
# ---------------------------------------------------------------------------


def test_upgrade_real_limpa_projeto_antigo(tmp_path: Path) -> None:
    from tests.test_upgrade_projetos_antigos import _scaffold

    proc = _scaffold(
        "new", "--ci", "--name", "p-black", "--domain", "programming",
        "--language", "python", "--ai-assistant", "copilot",
        "--shared-dir", str(tmp_path / "_shared"), "--target-dir", str(tmp_path),
        cwd=tmp_path,
    )  # fmt: skip
    assert proc.returncode == 0, proc.stderr[-1500:]
    proj = tmp_path / "p-black"
    # simula projeto gerado antes do ruff
    settings = proj / ".vscode" / "settings.json"
    dados = _ler(settings)
    dados.pop("[python]", None)
    dados.update(_SETTINGS_ANTIGO)
    _escrever(settings, dados)
    ext = proj / ".vscode" / "extensions.json"
    _escrever(ext, {"recommendations": _EXTENSOES_ANTIGAS})

    proc = _scaffold("--upgrade", "--ci", "--target-dir", str(proj), cwd=tmp_path)

    assert proc.returncode == 0, proc.stderr[-1500:]
    texto = settings.read_text(encoding="utf-8")
    for termo in ("black", "isort", "flake8", "python.linting."):
        assert termo not in texto, termo
    s = _ler(settings)
    assert s["[python]"]["editor.defaultFormatter"] == RUFF
    assert s["minha.chave"] == 42
    rec = _ler(ext)["recommendations"]
    assert RUFF in rec and BLACK not in rec and "minha.extensao" in rec
