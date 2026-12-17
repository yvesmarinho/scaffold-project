# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_objetivo_wizard_fluxo.py
TITULO: ObjetivoWizard.run — fluxo interativo com terminal simulado
DATA: 16/12/2026 16:20
MODIFICADO: 17/12/2026 15:06
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Fase 2, passo 4, do plano de conclusão: o ``run`` interativo (62 linhas) e os
helpers de pergunta não tinham teste. Um "terminal" simulado responde, em
ordem, ao ``Prompt.ask`` (perguntas de uma linha) e ao ``input()`` (perguntas
multilinha); um item que é exceção é levantado no lugar da resposta.

Bugs de 16/12/2026 reproduzidos aqui:
- "Voltar" (Ctrl+Z/EOF) tirava a resposta anterior da pilha mas não repetia a
  pergunta anterior e pulava a atual: uma pergunta P0 obrigatória ficava sem
  resposta, sem aviso.
- EOF na primeira pergunta P0 (sem anterior) também pulava a pergunta.
- O draft do Ctrl+C ia para o diretório atual, não para junto do arquivo de
  saída.
"""

from __future__ import annotations

import builtins
from collections.abc import Iterator
from pathlib import Path

import pytest

from scripts.lib import objetivo_wizard as wiz_mod
from scripts.lib.objetivo_wizard import ObjetivoWizard, WizardAnswers, WizardQuestion

_FIM = ["", ""]  # duas linhas vazias encerram uma resposta multilinha

_METADADOS = [
    "meu-projeto", "Meu Projeto", "cli-tool", "programming", "python", "eu", "media"
]  # fmt: skip


class Terminal:
    """Fila de respostas para Prompt.ask e input(); registra os prompts."""

    def __init__(self, respostas: list[object]) -> None:
        self._fila: Iterator[object] = iter(respostas)
        self.prompts: list[str] = []

    def _proxima(self) -> str:
        try:
            item = next(self._fila)
        except StopIteration:
            raise AssertionError(
                "o wizard pediu mais respostas que o roteiro"
            ) from None
        if isinstance(item, BaseException):
            raise item
        return str(item)

    def ask(self, prompt: str = "", *_a: object, **_k: object) -> str:
        self.prompts.append(str(prompt))
        return self._proxima()

    def input(self, prompt: str = "") -> str:
        self.prompts.append(str(prompt))
        return self._proxima()


@pytest.fixture
def terminal(monkeypatch: pytest.MonkeyPatch) -> callable:  # type: ignore[valid-type]
    def _instalar(respostas: list[object]) -> Terminal:
        t = Terminal(respostas)
        monkeypatch.setattr(wiz_mod.Prompt, "ask", t.ask)
        monkeypatch.setattr(builtins, "input", t.input)
        return t

    return _instalar


def _roteiro_novo(p1: str = "n") -> list[object]:
    return [
        *_METADADOS,
        "novo",
        "Faz uma coisa útil",  # q1 (uma linha)
        "item incluído A",  # q3 (multilinha)
        "item incluído B",
        *_FIM,
        "python com pytest",  # q6
        "resultado 1",  # q10 (multilinha)
        *_FIM,
        p1,  # seções opcionais?
    ]


# ---------------------------------------------------------------------------
# Caminhos felizes
# ---------------------------------------------------------------------------


def test_run_projeto_novo_gera_yaml_valido(tmp_path: Path, terminal) -> None:  # type: ignore[no-untyped-def]
    terminal(_roteiro_novo())
    saida = tmp_path / "objetivo-init.yaml"
    assert ObjetivoWizard().run(saida) == 0
    texto = saida.read_text(encoding="utf-8")
    assert "Faz uma coisa útil" in texto
    assert "greenfield" in texto  # q2 preenchida sozinha em projeto novo
    assert "- resultado 1" in texto  # lista de um item só não se perde
    assert "{{" not in texto


def test_run_projeto_update_pergunta_o_problema(tmp_path: Path, terminal) -> None:  # type: ignore[no-untyped-def]
    roteiro = [
        *_METADADOS,
        "update",
        "Faz uma coisa útil",
        "O sistema antigo é lento",  # q2
        *_FIM,
        "item A",
        *_FIM,
        "python",
        "resultado 1",
        *_FIM,
        "n",
    ]
    terminal(roteiro)
    saida = tmp_path / "objetivo-init.yaml"
    assert ObjetivoWizard().run(saida) == 0
    assert "O sistema antigo é lento" in saida.read_text(encoding="utf-8")


def test_run_com_secoes_opcionais_e_eof_numa_p1(tmp_path: Path, terminal) -> None:  # type: ignore[no-untyped-def]
    roteiro = _roteiro_novo(p1="sim") + [
        "restrição 1",  # q4
        *_FIM,
        EOFError(),  # q5: volta/pula
        "Google",  # q7
        "",  # q8 opcional vazia
        "",
        "",  # q9 opcional vazia
        "",
    ]
    terminal(roteiro)
    saida = tmp_path / "objetivo-init.yaml"
    assert ObjetivoWizard().run(saida) == 0
    assert "restrição 1" in saida.read_text(encoding="utf-8")


def test_run_sem_caminho_grava_no_diretorio_atual(
    tmp_path: Path,
    terminal,
    monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    terminal(_roteiro_novo())
    monkeypatch.chdir(tmp_path)
    assert ObjetivoWizard().run() == 0
    assert (tmp_path / "objetivo-init.yaml").exists()


# ---------------------------------------------------------------------------
# Validação e novas tentativas
# ---------------------------------------------------------------------------


def test_metadados_vazios_e_escolha_invalida_perguntam_de_novo(
    tmp_path: Path,
    terminal,  # type: ignore[no-untyped-def]
) -> None:
    roteiro = _roteiro_novo()
    roteiro[0:0] = [""]  # nome vazio → repete
    roteiro[3:3] = ["tipo-que-nao-existe"]  # tipo inválido → repete
    t = terminal(roteiro)
    saida = tmp_path / "o.yaml"
    assert ObjetivoWizard().run(saida) == 0
    assert sum("Resposta" in p for p in t.prompts) >= 2


def test_pergunta_obrigatoria_vazia_repete(tmp_path: Path, terminal) -> None:  # type: ignore[no-untyped-def]
    roteiro = _roteiro_novo()
    i = roteiro.index("Faz uma coisa útil")
    roteiro[i:i] = [""]  # q1 vazia → repete
    terminal(roteiro)
    saida = tmp_path / "o.yaml"
    assert ObjetivoWizard().run(saida) == 0
    assert "Faz uma coisa útil" in saida.read_text(encoding="utf-8")


def test_validacao_customizada_repete_a_pergunta(terminal) -> None:  # type: ignore[no-untyped-def]
    def _so_digitos(v: str) -> None:
        if not v.isdigit():
            raise ValueError("use só dígitos")

    q = WizardQuestion(
        id="qx",
        section=1,
        priority="P0",
        prompt="Número?",
        example="",
        placeholder="{{X}}",
        validation=_so_digitos,
    )
    terminal(["abc", "42"])
    assert ObjetivoWizard()._ask_question(q) == "42"


def test_pergunta_opcional_vazia_devolve_none(terminal) -> None:  # type: ignore[no-untyped-def]
    q = WizardQuestion(
        id="qy",
        section=1,
        priority="P1",
        prompt="Opcional?",
        example="ex",
        placeholder="{{Y}}",
        required=False,
    )
    terminal([""])
    assert ObjetivoWizard()._ask_question(q) is None


# ---------------------------------------------------------------------------
# Voltar (Ctrl+Z / EOF) e cancelar (Ctrl+C)
# ---------------------------------------------------------------------------


def test_voltar_repete_a_pergunta_anterior_sem_pular_a_atual(
    tmp_path: Path,
    terminal,  # type: ignore[no-untyped-def]
) -> None:
    roteiro = [
        *_METADADOS,
        "novo",
        "primeira versão",  # q1
        EOFError(),  # em q3: voltar
        "segunda versão",  # q1 de novo
        "item A",  # q3
        *_FIM,
        "python",  # q6
        "resultado 1",  # q10
        *_FIM,
        "n",
    ]
    terminal(roteiro)
    saida = tmp_path / "o.yaml"
    assert ObjetivoWizard().run(saida) == 0
    texto = saida.read_text(encoding="utf-8")
    assert "segunda versão" in texto
    assert "primeira versão" not in texto
    assert "item A" in texto


def test_eof_na_primeira_pergunta_cancela_e_salva_draft(
    tmp_path: Path,
    terminal,  # type: ignore[no-untyped-def]
) -> None:
    terminal([*_METADADOS, "novo", EOFError()])
    saida = tmp_path / "o.yaml"
    assert ObjetivoWizard().run(saida) == 1
    assert not saida.exists()
    assert (tmp_path / "objetivo-draft.yaml").exists()


def test_ctrl_c_salva_draft_junto_da_saida(
    tmp_path: Path,
    terminal,
    monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    outro = tmp_path / "cwd"
    outro.mkdir()
    monkeypatch.chdir(outro)
    destino = tmp_path / "destino"
    destino.mkdir()
    terminal([*_METADADOS[:2], KeyboardInterrupt()])
    assert ObjetivoWizard().run(destino / "objetivo-init.yaml") == 1
    assert (destino / "objetivo-draft.yaml").exists()
    assert not (outro / "objetivo-draft.yaml").exists()


def test_erro_ao_gravar_devolve_1(tmp_path: Path, terminal) -> None:  # type: ignore[no-untyped-def]
    terminal(_roteiro_novo())
    assert ObjetivoWizard().run(tmp_path / "nao-existe" / "o.yaml") == 1


def test_stdin_fechado_nos_metadados_devolve_1(tmp_path: Path, terminal) -> None:  # type: ignore[no-untyped-def]
    terminal([EOFError()])
    assert ObjetivoWizard().run(tmp_path / "o.yaml") == 1
    assert not (tmp_path / "o.yaml").exists()


# ---------------------------------------------------------------------------
# Não interativo, draft e saída sem Rich
# ---------------------------------------------------------------------------


def _respostas() -> WizardAnswers:
    return WizardAnswers(
        project_name="x",
        project_title="X",
        project_type="cli-tool",
        project_domain="programming",
        project_language="python",
        created_by="eu",
        answers={"{{DESCRIPTION}}": "faz x"},
    )


def test_nao_interativo_grava(tmp_path: Path) -> None:
    saida = tmp_path / "o.yaml"
    assert ObjetivoWizard().run_non_interactive(_respostas(), saida) == 0
    assert "faz x" in saida.read_text(encoding="utf-8")


def test_nao_interativo_erro_de_escrita(tmp_path: Path) -> None:
    destino = tmp_path / "nao-existe" / "o.yaml"
    assert ObjetivoWizard().run_non_interactive(_respostas(), destino) == 1


def test_nao_interativo_sem_caminho_usa_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    assert ObjetivoWizard().run_non_interactive(_respostas()) == 0
    assert (tmp_path / "objetivo-init.yaml").exists()


def test_template_ausente_falha_sem_quebrar(tmp_path: Path) -> None:
    w = ObjetivoWizard(template_path=tmp_path / "nao-existe.yaml")
    assert w.run_non_interactive(_respostas(), tmp_path / "o.yaml") == 1
    w.save_draft(tmp_path / "draft.yaml")  # erro tratado, sem exceção
    assert not (tmp_path / "draft.yaml").exists()


def test_sem_rich_usa_input_e_remove_markup(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(wiz_mod, "HAS_RICH", False)
    respostas = iter(["", "valor", "invalida", "", "b"])
    monkeypatch.setattr(builtins, "input", lambda _p="": next(respostas))
    w = ObjetivoWizard()
    assert w._ask_simple("Pergunta", "ex") == "valor"
    assert w._ask_choice("Escolha", ["a", "b"], default="a") == "a"
    assert w._ask_choice("Escolha", ["a", "b"], default="a") == "b"
    w._print("[bold]texto[/bold]")
    assert "[bold]" not in capsys.readouterr().out


def test_lista_com_mais_itens_que_vagas_nao_perde_nenhum(tmp_path: Path) -> None:
    respostas = _respostas()
    respostas.answers["{{CONSTRAINT}}"] = "r1\nr2\nr3\nr4\nr5"
    respostas.answers["{{RULE}}"] = "regra única"
    saida = tmp_path / "o.yaml"
    assert ObjetivoWizard().run_non_interactive(respostas, saida) == 0
    texto = saida.read_text(encoding="utf-8")
    for item in ("- r1", "- r2", "- r3", "- r4", "- r5", "regra única"):
        assert item in texto
