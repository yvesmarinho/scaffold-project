# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_ui_coleta_e_resumo.py
TITULO: ui.py — validação do modo CI, coleta interativa, perfis, resumo e log
DATA: 16/12/2026 16:35
MODIFICADO: 17/12/2026 15:06
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Fase 2, passo 4, do plano de conclusão: ramos do ``ui.py`` sem teste — entradas
inválidas no ``--ci``, novas tentativas no nome interativo, escolha de perfis
(Layer 1 e Layer 2), resumo de confirmação, conflito de diretório e os locais
do log da operação. Os prompts do Rich são trocados por uma fila de respostas.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from scripts.lib import ui
from scripts.lib.config import (
    ALL_SELECTABLE_PROFILES,
    DOMAIN_DEFAULT_PROFILES,
    CreatedItem,
    ProjectConfig,
)


def _fila(monkeypatch: pytest.MonkeyPatch, respostas: list[str]) -> list[str]:
    it: Iterator[str] = iter(respostas)
    perguntas: list[str] = []

    def _ask(prompt: str = "", *_a: object, **_k: object) -> str:
        perguntas.append(str(prompt))
        return next(it)

    monkeypatch.setattr(ui.Prompt, "ask", _ask)
    return perguntas


# ---------------------------------------------------------------------------
# _collect_ci — entradas inválidas falham cedo
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("overrides", "trecho"),
    [
        ({"domain": "programming", "language": "python"}, "ausentes"),
        ({"name": "x", "domain": "nao-existe", "language": "python"}, "--domain"),
        ({"name": "x", "domain": "programming", "language": "cobol"}, "--language"),
        (
            {"name": "Nome_Ruim", "domain": "programming", "language": "python"},
            "--name",
        ),
        (
            {
                "name": "x",
                "domain": "programming",
                "language": "python",
                "ai_assistant": "hal",
            },
            "--ai-assistant",
        ),
    ],
)
def test_ci_rejeita_entrada_invalida(
    overrides: dict, trecho: str, tmp_path: Path
) -> None:
    overrides.setdefault("target_dir", str(tmp_path))
    with pytest.raises(ValueError, match=trecho):
        ui._collect_ci(overrides)


def test_ci_usa_diretorio_padrao_e_perfis_extras(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ui, "get_default_target_dir", lambda: tmp_path)
    cfg = ui._collect_ci(
        {
            "name": "meu-app",
            "domain": "programming",
            "language": "python",
            "extra_profiles": "all",
        }
    )
    assert cfg.target_dir == tmp_path.resolve()
    assert cfg.project_title == "Meu App"
    assert (
        cfg.extra_profiles
        and DOMAIN_DEFAULT_PROFILES["programming"] not in cfg.extra_profiles
    )


# ---------------------------------------------------------------------------
# _parse_extra_profiles
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("valor", ["domain-only", "none", ""])
def test_parse_extras_vazios(valor: str) -> None:
    assert ui._parse_extra_profiles(valor, "programming") == []


def test_parse_extras_lista_explicita_ignora_o_do_dominio() -> None:
    dominio = DOMAIN_DEFAULT_PROFILES["programming"]
    outro = next(p for p in ALL_SELECTABLE_PROFILES if p != dominio)
    valor = f" {outro} , {dominio}"
    # Contrato (decisão D2, 16/12/2026): o perfil do próprio domínio é aceito
    # sem aviso; nome desconhecido falha — ver test_fase2_q9_extra_profiles.py
    assert ui._parse_extra_profiles(valor, "programming") == [outro]


# ---------------------------------------------------------------------------
# _validate_directory_conflict
# ---------------------------------------------------------------------------


def test_conflito_avisa_quando_pasta_com_mesmo_nome_tem_conteudo(
    tmp_path: Path,
) -> None:
    pasta = tmp_path / "meu-app"
    pasta.mkdir()
    (pasta / "algo.txt").write_text("x", encoding="utf-8")
    ok, aviso = ui._validate_directory_conflict("meu-app", pasta)
    assert ok and "já existe e tem conteúdo" in aviso


def test_conflito_pasta_vazia_ou_outro_nome_nao_avisa(tmp_path: Path) -> None:
    pasta = tmp_path / "meu-app"
    pasta.mkdir()
    assert ui._validate_directory_conflict("meu-app", pasta) == (True, "")
    assert ui._validate_directory_conflict("outro", pasta) == (True, "")


def test_conflito_sem_permissao_de_leitura_nao_quebra(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pasta = tmp_path / "meu-app"
    pasta.mkdir()

    def _negado(_self: Path) -> Iterator[Path]:
        raise PermissionError("sem acesso (simulado)")

    monkeypatch.setattr(Path, "iterdir", _negado)
    assert ui._validate_directory_conflict("meu-app", pasta) == (True, "")


# ---------------------------------------------------------------------------
# _collect_interactive
# ---------------------------------------------------------------------------


def test_interativo_repete_nome_vazio_e_invalido(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ui, "_select_domain", lambda d: "programming")
    monkeypatch.setattr(ui, "_select_language", lambda d: "python")
    monkeypatch.setattr(ui, "_select_ai_assistant", lambda d: "both")
    monkeypatch.setattr(ui, "_collect_extra_profiles", lambda d, lang: [])
    perguntas = _fila(
        monkeypatch,
        [
            "",
            "Nome Inválido",
            "meu-app",
            "",
            "uma descrição",
            "media",
            "pessoal",  # prioridade e contexto (Fase 4, item 7)
            "",
            str(tmp_path),
        ],  # fmt: skip
    )
    cfg = ui._collect_interactive({})
    assert cfg.project_name == "meu-app"
    assert cfg.project_title == "Meu App"  # título vazio usa o derivado do nome
    assert cfg.github_repo is None
    assert sum("Nome do projeto" in p for p in perguntas) == 3


# ---------------------------------------------------------------------------
# Perfis (Layer 1 e Layer 2)
# ---------------------------------------------------------------------------


def test_perfis_extras_modo_1_apenas_dominio(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ui, "_select_layer2_profile", lambda d, lang: None)
    _fila(monkeypatch, ["1"])
    assert ui._collect_extra_profiles("programming", "python") == []


def test_perfis_extras_modo_2_todos_e_layer2(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ui, "_select_layer2_profile", lambda d, lang: "python-fastapi")
    _fila(monkeypatch, ["2"])
    perfis = ui._collect_extra_profiles("programming", "python")
    assert perfis[-1] == "python-fastapi"
    assert DOMAIN_DEFAULT_PROFILES["programming"] not in perfis


def test_perfis_extras_modo_3_ignora_numeros_invalidos(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ui, "_select_layer2_profile", lambda d, lang: None)
    disponiveis = [
        p
        for p in ALL_SELECTABLE_PROFILES
        if p != DOMAIN_DEFAULT_PROFILES["programming"]
    ]
    _fila(monkeypatch, ["3", "1, 99, abc, 0"])
    assert ui._collect_extra_profiles("programming", "python") == [disponiveis[0]]


def test_perfis_extras_modo_3_enter_para_nenhum(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ui, "_select_layer2_profile", lambda d, lang: None)
    _fila(monkeypatch, ["3", ""])
    assert ui._collect_extra_profiles("programming", "python") == []


def test_layer2_sem_compativeis_nao_pergunta(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ui, "_get_compatible_layer2_profiles", lambda d, lang: [])
    perguntas = _fila(monkeypatch, [])
    assert ui._select_layer2_profile("programming", "python") is None
    assert perguntas == []


@pytest.mark.parametrize(("escolha", "esperado"), [("1", None), ("3", "b")])
def test_layer2_escolha(
    monkeypatch: pytest.MonkeyPatch, escolha: str, esperado: str | None
) -> None:
    monkeypatch.setattr(
        ui, "_get_compatible_layer2_profiles", lambda d, lang: ["a", "b"]
    )
    _fila(monkeypatch, [escolha])
    assert ui._select_layer2_profile("programming", "python") == esperado


def test_layer2_sem_pasta_de_perfis(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    falso = tmp_path / "scripts" / "lib" / "ui.py"
    monkeypatch.setattr(ui, "__file__", str(falso))
    assert ui._get_compatible_layer2_profiles("programming", "python") == []


def test_layer2_ignora_descritor_invalido(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    perfis = tmp_path / "scaffold" / "profiles"
    perfis.mkdir(parents=True)
    (perfis / "quebrado.yaml").write_text("chave: [sem fechar", encoding="utf-8")
    (perfis / "vazio.yaml").write_text("", encoding="utf-8")
    monkeypatch.setattr(ui, "__file__", str(tmp_path / "scripts" / "lib" / "ui.py"))
    assert ui._get_compatible_layer2_profiles("programming", "python") == []


# ---------------------------------------------------------------------------
# confirm_summary
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("resposta", [True, False])
def test_resumo_mostra_tabela_e_devolve_a_confirmacao(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    resposta: bool,
) -> None:
    cfg = ProjectConfig(
        project_name="meu-app",
        project_title="Meu App",
        description="",
        domain="programming",
        language="python",
        github_repo=None,
        target_dir=tmp_path,
        created_at="2026-12-16T16:35:00-03:00",
        extra_profiles=["extra-x"],
    )
    monkeypatch.setattr(ui.Confirm, "ask", lambda *_a, **_k: resposta)
    assert ui.confirm_summary(cfg) is resposta
    saida = capsys.readouterr().out
    assert "meu-app" in saida and "extra-x" in saida


# ---------------------------------------------------------------------------
# Log da operação e resumo final
# ---------------------------------------------------------------------------


def test_log_vai_para_projeto_ferramenta_e_log_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ferramenta = tmp_path / "ferramenta-logs"
    monkeypatch.setenv(ui._SCAFFOLD_LOGS_ENV, str(ferramenta))
    proj = tmp_path / "proj"
    proj.mkdir()
    extra = tmp_path / "extra-logs"
    itens = [
        CreatedItem(path=proj / "a.md", kind="file", status="created"),
        CreatedItem(path=tmp_path / "fora.md", kind="file", status="skipped"),
    ]
    principal = ui.save_operation_log(itens, proj, "upgrade", log_dir=extra)
    assert principal is not None and principal.parent == proj / "logs"
    assert list(ferramenta.glob("*.md")) or list(ferramenta.iterdir())
    assert list(extra.iterdir())
    assert str(tmp_path / "fora.md") in principal.read_text(encoding="utf-8")


def test_log_dir_igual_ao_do_projeto_nao_duplica(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(ui._SCAFFOLD_LOGS_ENV, str(tmp_path / "ferramenta"))
    proj = tmp_path / "proj"
    proj.mkdir()
    itens = [CreatedItem(path=proj / "a.md", kind="file", status="created")]
    ui.save_operation_log(itens, proj, log_dir=proj / "logs")
    assert len(list((proj / "logs").iterdir())) == 1


def test_resumo_final_agrupa_raiz_pastas_e_caminhos_externos(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    proj = tmp_path / "proj"
    itens = [
        CreatedItem(path=proj / "README.md", kind="file", status="created"),
        CreatedItem(path=proj / "docs" / "x.md", kind="file", status="skipped"),
        CreatedItem(path=tmp_path / "fora" / "y.md", kind="file", status="error"),
        CreatedItem(path=proj / "link.md", kind="symlink", status="skipped"),
    ]
    ui.print_final_summary(itens, project_path=proj, save_log=False)
    saida = capsys.readouterr().out
    assert "1 criado(s) | 2 pulado(s) | 1 erro(s)" in saida
    assert "(root)" in saida and "docs" in saida
