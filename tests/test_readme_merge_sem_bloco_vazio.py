# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_readme_merge_sem_bloco_vazio.py
TITULO: O merge de README não insere bloco vazio e o --upgrade limpa os antigos
DATA: 15/12/2026 15:08
MODIFICADO: 15/12/2026 15:09
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Validação de 15/12/2026 (docs/bugs/BUG-upgrade-readme-bloco-vazio.md): o
``ReadmeMerger`` procurava 5 seções em inglês (Project Status, Stack, ...) que
nenhum template de README tem. Sem achar o que acrescentar, ainda assim
escrevia um bloco vazio ``<!-- Enterprise Template Sections (Auto-Added) -->``
em todo ``README.md`` (raiz, ``.secrets/``, ``docs/*``, ``logs/``...), e mais
um a cada rodada. O log dizia "Added 5 essential sections".

Regras cobertas:

- template sem as seções ausentes → ``skipped`` e arquivo intacto;
- seções que o template tem são acrescentadas uma vez só (idempotente);
- a mensagem conta só o que foi acrescentado;
- ``remove_empty_readme_blocks`` apaga os blocos vazios (um ou vários),
  preserva blocos com conteúdo e ignora ``.git``, ``node_modules`` e ``.venv``.
"""

from __future__ import annotations

from pathlib import Path

from scripts.lib.file_merge import ReadmeMerger
from scripts.lib.legacy_migrations import remove_empty_readme_blocks

_TEMPLATE_PT = "# {nome}\n\n## 🚀 Início Rápido\n\nmake install\n\n## 📚 Documentação\n"
_TEMPLATE_EN = "# T\n\n## Stack\n\nPython\n\n## Usage\n\nmake run\n"
_USUARIO = "# Meu projeto\n\nIntro do usuário.\n\n## Minha seção\n\nTexto.\n"

_BLOCO_VAZIO = (
    "---\n\n<!-- Enterprise Template Sections (Auto-Added) -->\n\n\n\n"
    "---\n\n<!-- Original Sections Below -->\n\n"
)


def test_template_sem_secoes_essenciais_nao_altera_readme(tmp_path: Path) -> None:
    readme = tmp_path / "README.md"
    readme.write_text(_USUARIO, encoding="utf-8")

    resultado = ReadmeMerger().merge(readme, _TEMPLATE_PT, interactive=False)

    assert resultado.status == "skipped"
    assert readme.read_text(encoding="utf-8") == _USUARIO


def test_readme_de_subpasta_sem_secoes_nao_altera(tmp_path: Path) -> None:
    readme = tmp_path / ".secrets" / "README.md"
    readme.parent.mkdir()
    conteudo = "# Secrets\n\nNunca versionar.\n"
    readme.write_text(conteudo, encoding="utf-8")

    ReadmeMerger().merge(readme, "# Secrets\n\nNunca versionar.\n", interactive=False)

    assert readme.read_text(encoding="utf-8") == conteudo


def test_secoes_do_template_entram_uma_vez_so(tmp_path: Path) -> None:
    readme = tmp_path / "README.md"
    readme.write_text(_USUARIO, encoding="utf-8")

    primeiro = ReadmeMerger().merge(readme, _TEMPLATE_EN, interactive=False)
    depois_1 = readme.read_text(encoding="utf-8")
    segundo = ReadmeMerger().merge(readme, _TEMPLATE_EN, interactive=False)

    assert primeiro.status == "created"
    assert "2" in (primeiro.message or "")
    assert depois_1.count("## Stack") == 1
    assert depois_1.count("## Usage") == 1
    assert "## Minha seção" in depois_1
    assert "Intro do usuário." in depois_1
    assert "Enterprise" not in depois_1
    assert segundo.status == "skipped"
    assert readme.read_text(encoding="utf-8") == depois_1


# ---------------------------------------------------------------------------
# Limpeza dos blocos vazios já gravados em projetos antigos
# ---------------------------------------------------------------------------


def _projeto(make_project_config):
    return make_project_config("programming", "python")


def test_remove_bloco_vazio_unico(make_project_config) -> None:
    cfg = _projeto(make_project_config)
    readme = cfg.project_path / "README.md"
    readme.write_text(
        "# P\n\nIntro.\n\n" + _BLOCO_VAZIO + "## Seção\n\nTexto.\n", encoding="utf-8"
    )

    resultados = remove_empty_readme_blocks(cfg)

    assert readme.read_text(encoding="utf-8") == "# P\n\nIntro.\n\n## Seção\n\nTexto.\n"
    assert [r.status for r in resultados] == ["updated"]


def test_remove_blocos_vazios_acumulados(make_project_config) -> None:
    cfg = _projeto(make_project_config)
    readme = cfg.project_path / "docs" / "README.md"
    readme.parent.mkdir(parents=True, exist_ok=True)
    readme.write_text("# Docs\n\n" + _BLOCO_VAZIO * 3 + "## Índice\n", encoding="utf-8")

    remove_empty_readme_blocks(cfg)

    texto = readme.read_text(encoding="utf-8")
    assert "Auto-Added" not in texto
    assert "Original Sections Below" not in texto
    assert texto == "# Docs\n\n## Índice\n"


def test_remove_bloco_vazio_no_fim_sem_secoes(make_project_config) -> None:
    cfg = _projeto(make_project_config)
    readme = cfg.project_path / "logs" / "README.md"
    readme.parent.mkdir(parents=True, exist_ok=True)
    readme.write_text("# Logs\n\n" + _BLOCO_VAZIO, encoding="utf-8")

    remove_empty_readme_blocks(cfg)

    assert readme.read_text(encoding="utf-8") == "# Logs\n"


def test_preserva_bloco_com_conteudo(make_project_config) -> None:
    cfg = _projeto(make_project_config)
    readme = cfg.project_path / "README.md"
    com_conteudo = (
        "# P\n\n---\n\n<!-- Enterprise Template Sections (Auto-Added) -->\n\n"
        "## Stack\n\nPython\n\n---\n\n<!-- Original Sections Below -->\n\n## A\n"
    )
    readme.write_text(com_conteudo, encoding="utf-8")

    resultados = remove_empty_readme_blocks(cfg)

    assert readme.read_text(encoding="utf-8") == com_conteudo
    assert resultados == []


def test_sem_blocos_nao_retorna_nada(make_project_config) -> None:
    cfg = _projeto(make_project_config)
    (cfg.project_path / "README.md").write_text(_USUARIO, encoding="utf-8")

    assert remove_empty_readme_blocks(cfg) == []


def test_ignora_pastas_de_dependencias(make_project_config) -> None:
    cfg = _projeto(make_project_config)
    alvos = [
        cfg.project_path / "node_modules" / "pkg" / "README.md",
        cfg.project_path / ".venv" / "lib" / "README.md",
        cfg.project_path / ".git" / "README.md",
    ]
    for alvo in alvos:
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text("# X\n\n" + _BLOCO_VAZIO, encoding="utf-8")

    remove_empty_readme_blocks(cfg)

    for alvo in alvos:
        assert "Auto-Added" in alvo.read_text(encoding="utf-8")


def test_falha_de_escrita_vira_erro_e_segue(make_project_config, monkeypatch) -> None:
    cfg = _projeto(make_project_config)
    ruim = cfg.project_path / "a" / "README.md"
    bom = cfg.project_path / "b" / "README.md"
    for alvo in (ruim, bom):
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text("# X\n\n" + _BLOCO_VAZIO, encoding="utf-8")

    original = Path.write_text

    def _falha(self: Path, *args, **kwargs):
        if self == ruim:
            raise PermissionError("somente leitura")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", _falha)

    resultados = {r.path: r.status for r in remove_empty_readme_blocks(cfg)}

    assert resultados[ruim] == "error"
    assert resultados[bom] == "updated"
    assert "Auto-Added" not in bom.read_text(encoding="utf-8")
