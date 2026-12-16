# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_copilot_rules_sem_shared.py
TITULO: .copilot-rules.md vem só do template versionado (ADR-003, decisão 6)
DATA: 16/12/2026 10:00
MODIFICADO: 16/12/2026 12:46
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Decisão do usuário (16/12/2026): concluir a decisão 6 do ADR-003. O
``.copilot-rules.md`` do projeto gerado é uma cópia de
``scaffold/templates/copilot/copilot-rules.md``, nunca um symlink para o
``.copilot-shared`` externo.

Bug junto (docs/bugs/BUG-copilot-rules-consolidacao-escreve-no-shared.md): a
consolidação do ``--upgrade`` gravava *através* do symlink e misturava, no
arquivo compartilhado, regras específicas de vários projetos, que passavam a
valer para todos os projetos ligados a ele.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.lib import project
from scripts.lib.ai.plugins.copilot import CopilotPlugin
from scripts.lib.copilot_rules_consolidate import consolidate_copilot_rules
from scripts.lib.legacy_migrations import detach_shared_copilot_rules

TEMPLATE = project._COPILOT_TEMPLATES / "copilot-rules.md"
SHARED_CONTENT = (
    "# Copilot Rules — outro-projeto\n\n## Regra externa\n\nconteúdo do shared\n"
)


@pytest.fixture
def cfg(make_project_config):
    config = make_project_config("programming", "python")
    config.project_path.mkdir(parents=True, exist_ok=True)
    return config


@pytest.fixture
def shared_rules(tmp_path) -> Path:
    """Arquivo compartilhado externo, no layout antigo (``rules/``)."""
    arquivo = tmp_path / ".copilot-shared" / "rules" / ".copilot-rules.md"
    arquivo.parent.mkdir(parents=True)
    arquivo.write_text(SHARED_CONTENT, encoding="utf-8")
    return arquivo


def _ligar_ao_shared(cfg, shared_rules: Path) -> Path:
    link = cfg.project_path / ".copilot-rules.md"
    link.symlink_to(shared_rules)
    return link


# ---------------------------------------------------------------------------
# Criação e upgrade pelo plugin: nunca symlink
# ---------------------------------------------------------------------------


def test_setup_cria_copia_do_template_mesmo_com_shared_existente(cfg, shared_rules):
    CopilotPlugin().setup(cfg)

    regras = cfg.project_path / ".copilot-rules.md"
    assert not regras.is_symlink()
    assert regras.read_bytes() == TEMPLATE.read_bytes()


def test_setup_sem_shared_dir_nao_avisa_nem_pula(cfg):
    itens = CopilotPlugin().setup(cfg)

    assert not any(i.kind == "symlink" for i in itens)
    assert (cfg.project_path / ".copilot-rules.md").is_file()


def test_upgrade_nao_cria_symlink(cfg, shared_rules):
    CopilotPlugin().upgrade(cfg)

    assert not (cfg.project_path / ".copilot-rules.md").is_symlink()


def test_template_nao_cita_copilot_shared():
    assert ".copilot-shared" not in TEMPLATE.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Migração de projetos antigos
# ---------------------------------------------------------------------------


def test_migracao_sem_symlink_nao_faz_nada(cfg):
    regras = cfg.project_path / ".copilot-rules.md"
    regras.write_text("editado pelo usuário\n", encoding="utf-8")

    assert detach_shared_copilot_rules(cfg, TEMPLATE) == []
    assert regras.read_text(encoding="utf-8") == "editado pelo usuário\n"


def test_migracao_sem_arquivo_nao_faz_nada(cfg):
    assert detach_shared_copilot_rules(cfg, TEMPLATE) == []
    assert not (cfg.project_path / ".copilot-rules.md").exists()


def _backups(cfg) -> list[Path]:
    return sorted(cfg.project_path.glob(".copilot-rules.md*.backup"))


def test_migracao_alvo_externo_troca_pela_copia_sem_backup(cfg, shared_rules):
    """
    O alvo fora do projeto não é alterado: o conteúdo anterior continua lá.

    Um backup dentro do projeto só copiaria o arquivo externo (no caso real,
    contaminado com dados de infraestrutura de outros projetos) para mais um
    lugar.
    """
    link = _ligar_ao_shared(cfg, shared_rules)

    itens = detach_shared_copilot_rules(cfg, TEMPLATE)

    assert [i.status for i in itens] == ["updated"]
    assert not link.is_symlink()
    assert link.read_bytes() == TEMPLATE.read_bytes()
    assert _backups(cfg) == []
    assert str(shared_rules) in itens[0].message


def test_migracao_alvo_externo_por_symlink_relativo_sem_backup(cfg, shared_rules):
    """O layout antigo do scaffold criava o symlink com caminho relativo."""
    link = cfg.project_path / ".copilot-rules.md"
    link.symlink_to(Path("..") / ".copilot-shared" / "rules" / ".copilot-rules.md")
    assert link.exists()

    itens = detach_shared_copilot_rules(cfg, TEMPLATE)

    assert [i.status for i in itens] == ["updated"]
    assert _backups(cfg) == []


def test_migracao_alvo_externo_via_pasta_do_projeto_sem_backup(cfg, shared_rules):
    """Caminho que parece interno, mas passa por uma pasta-symlink para fora."""
    (cfg.project_path / "regras").symlink_to(shared_rules.parent)
    link = cfg.project_path / ".copilot-rules.md"
    link.symlink_to(cfg.project_path / "regras" / ".copilot-rules.md")

    detach_shared_copilot_rules(cfg, TEMPLATE)

    assert _backups(cfg) == []


def test_migracao_alvo_dentro_do_projeto_guarda_backup(cfg):
    """Alvo dentro do projeto: é conteúdo do projeto, e o backup preserva."""
    alvo = cfg.project_path / "docs" / "regras.md"
    alvo.parent.mkdir()
    alvo.write_text("regras do projeto\n", encoding="utf-8")
    link = cfg.project_path / ".copilot-rules.md"
    link.symlink_to(alvo)

    itens = detach_shared_copilot_rules(cfg, TEMPLATE)

    assert [i.status for i in itens] == ["updated"]
    assert link.read_bytes() == TEMPLATE.read_bytes()
    backup = cfg.project_path / ".copilot-rules.md.backup"
    assert backup.read_text(encoding="utf-8") == "regras do projeto\n"
    assert not backup.is_symlink()


def test_migracao_nao_altera_o_arquivo_compartilhado(cfg, shared_rules):
    _ligar_ao_shared(cfg, shared_rules)

    detach_shared_copilot_rules(cfg, TEMPLATE)

    assert shared_rules.read_text(encoding="utf-8") == SHARED_CONTENT


def test_migracao_symlink_quebrado_vira_copia_sem_backup(cfg, tmp_path):
    link = cfg.project_path / ".copilot-rules.md"
    link.symlink_to(tmp_path / "nao-existe" / ".copilot-rules.md")

    itens = detach_shared_copilot_rules(cfg, TEMPLATE)

    assert [i.status for i in itens] == ["updated"]
    assert link.read_bytes() == TEMPLATE.read_bytes()
    assert not (cfg.project_path / ".copilot-rules.md.backup").exists()


def test_migracao_idempotente(cfg, shared_rules):
    _ligar_ao_shared(cfg, shared_rules)
    detach_shared_copilot_rules(cfg, TEMPLATE)

    assert detach_shared_copilot_rules(cfg, TEMPLATE) == []


def test_migracao_template_ausente_preserva_symlink(cfg, shared_rules, tmp_path):
    link = _ligar_ao_shared(cfg, shared_rules)

    itens = detach_shared_copilot_rules(cfg, tmp_path / "sem-template.md")

    assert [i.status for i in itens] == ["error"]
    assert link.is_symlink()


def test_migracao_falha_de_io_vira_item_error(cfg, shared_rules, monkeypatch):
    link = _ligar_ao_shared(cfg, shared_rules)

    def _falha(*_args, **_kwargs):
        raise PermissionError("somente leitura")

    monkeypatch.setattr("scripts.lib.legacy_migrations.shutil.copyfile", _falha)
    itens = detach_shared_copilot_rules(cfg, TEMPLATE)

    assert [i.status for i in itens] == ["error"]
    # Nada perdido: o projeto continua apontando para o conteúdo anterior.
    assert link.is_symlink()


# ---------------------------------------------------------------------------
# Consolidação: nunca grava através de symlink
# ---------------------------------------------------------------------------


def test_consolidacao_nao_grava_no_arquivo_compartilhado(cfg, shared_rules):
    _ligar_ao_shared(cfg, shared_rules)
    (cfg.project_path / ".copilot-rules-meu-projeto.md").write_text(
        "# Regras\n\n## Específica do projeto\n\nIP e servidor deste projeto\n",
        encoding="utf-8",
    )
    # Dois arquivos não-symlink: é o caso em que a consolidação roda.
    (cfg.project_path / ".copilot-strict-rules.md").write_text(
        "# Strict\n\n## Regra estrita\n\ny\n", encoding="utf-8"
    )

    consolidate_copilot_rules(cfg.project_path)

    assert shared_rules.read_text(encoding="utf-8") == SHARED_CONTENT


def test_consolidacao_com_symlink_preserva_arquivo_do_projeto(cfg, shared_rules):
    _ligar_ao_shared(cfg, shared_rules)
    especifico = cfg.project_path / ".copilot-rules-meu-projeto.md"
    especifico.write_text("# Regras\n\n## Específica\n\nx\n", encoding="utf-8")
    (cfg.project_path / ".copilot-strict-rules.md").write_text(
        "# Strict\n\n## Regra estrita\n\ny\n", encoding="utf-8"
    )

    assert consolidate_copilot_rules(cfg.project_path) is None
    assert especifico.exists()
