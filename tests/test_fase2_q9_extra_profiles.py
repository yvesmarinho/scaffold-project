# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_fase2_q9_extra_profiles.py
TITULO: Decisões D1/D2 da Fase 2 — q9 do wizard e --extra-profiles desconhecido
DATA: 16/12/2026 17:58
MODIFICADO: 16/12/2026 18:30
VERSÃO: 1.0.0
DEPEND: pytest
STATUS: DEV

Decisões em docs/planning/QUESTIONARIO-FASE2-PENDENCIAS-2026-12-16.md:

- D1 (opção 2) + D1.a (opção 2): a resposta da q9 (equipe e papéis) vai
  para a seção própria ``## 1️⃣2️⃣ Equipe e Papéis`` do template, nas vagas
  ``{{PROFILE_ROLE_n}}``; antes era sempre descartada.
- D2.a (opção 1): ``--ci --extra-profiles`` com nome desconhecido falha cedo
  com ``ValueError`` listando os válidos; antes era descartado sem aviso.
- D2.b (opção 1): o perfil do próprio domínio é aceito sem aviso.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.lib import ui
from scripts.lib.config import ALL_SELECTABLE_PROFILES, DOMAIN_DEFAULT_PROFILES
from scripts.lib.objetivo_wizard import ObjetivoWizard, WizardAnswers

_ROOT = Path(__file__).resolve().parent.parent

# ===========================================================================
# D1 — q9 do wizard
# ===========================================================================


def test_toda_pergunta_do_wizard_tem_destino_no_template() -> None:
    w = ObjetivoWizard()
    template = w.template_path.read_text(encoding="utf-8")
    sem_destino = []
    for q in w.questions:
        base = q.placeholder.strip("{}")
        if f"{{{{{base}}}}}" not in template and not re.search(
            rf"\{{\{{{base}_\d+\}}\}}", template
        ):
            sem_destino.append(f"{q.id} → {q.placeholder}")
    assert sem_destino == []


def test_template_tem_secao_12_equipe_e_papeis_depois_da_11() -> None:
    template = ObjetivoWizard().template_path.read_text(encoding="utf-8")
    i11 = template.index("## 1️⃣1️⃣ Padrões de Nomenclatura")
    i12 = template.index("## 1️⃣2️⃣ Equipe e Papéis")
    assert i12 > i11


def _respostas(**answers: str) -> WizardAnswers:
    return WizardAnswers(
        project_name="x",
        project_title="X",
        project_type="cli-tool",
        project_domain="programming",
        project_language="python",
        created_by="eu",
        answers={"{{DESCRIPTION}}": "faz x", **answers},
    )


def _secao_12(texto: str) -> str:
    return texto.split("## 1️⃣2️⃣ Equipe e Papéis", 1)[1]


@pytest.mark.parametrize("chave", ["q9_profiles", "{{PROFILE_ROLE}}"])
def test_resposta_da_q9_vai_para_a_secao_12(tmp_path: Path, chave: str) -> None:
    saida = tmp_path / "o.yaml"
    respostas = _respostas(**{chave: "dba_architect (expert)\npython_dev (senior)"})
    assert ObjetivoWizard().run_non_interactive(respostas, saida) == 0
    secao = _secao_12(saida.read_text(encoding="utf-8"))
    assert "- dba_architect (expert)" in secao
    assert "- python_dev (senior)" in secao
    assert "{{" not in secao


def test_q9_com_mais_papeis_que_vagas_nao_perde_nenhum(tmp_path: Path) -> None:
    saida = tmp_path / "o.yaml"
    papeis = "\n".join(f"papel-{i}" for i in range(1, 7))
    assert (
        ObjetivoWizard().run_non_interactive(_respostas(q9_profiles=papeis), saida) == 0
    )
    secao = _secao_12(saida.read_text(encoding="utf-8"))
    for i in range(1, 7):
        assert f"- papel-{i}" in secao


def test_q9_sem_resposta_nao_deixa_placeholder(tmp_path: Path) -> None:
    saida = tmp_path / "o.yaml"
    assert ObjetivoWizard().run_non_interactive(_respostas(), saida) == 0
    texto = saida.read_text(encoding="utf-8")
    assert "## 1️⃣2️⃣ Equipe e Papéis" in texto
    assert "PROFILE_ROLE" not in texto


# ===========================================================================
# D2 — --ci --extra-profiles
# ===========================================================================

_DOMINIO = DOMAIN_DEFAULT_PROFILES["programming"]
_OUTRO = next(p for p in ALL_SELECTABLE_PROFILES if p != _DOMINIO)


@pytest.mark.parametrize(
    "valor", ["perfil-que-nao-existe", f"{_OUTRO}, devops-infra", "python-fastapi"]
)
def test_extra_profile_desconhecido_falha_listando_os_validos(valor: str) -> None:
    with pytest.raises(ValueError, match="--extra-profiles") as exc:
        ui._parse_extra_profiles(valor, "programming")
    for valido in ALL_SELECTABLE_PROFILES:
        assert valido in str(exc.value)


def test_perfil_do_dominio_e_aceito_sem_aviso(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert ui._parse_extra_profiles(f"{_DOMINIO}, {_OUTRO}", "programming") == [_OUTRO]
    assert ui._parse_extra_profiles(_DOMINIO, "programming") == []
    capturado = capsys.readouterr()
    assert capturado.out == "" and capturado.err == ""


def test_virgulas_sobrando_e_espacos_sao_tolerados() -> None:
    assert ui._parse_extra_profiles(f" {_OUTRO} ,, ", "programming") == [_OUTRO]


def test_cli_ci_com_perfil_desconhecido_sai_1_sem_gravar(tmp_path: Path) -> None:
    destino = tmp_path / "destino"
    destino.mkdir()
    r = subprocess.run(
        [
            sys.executable,
            str(_ROOT / "scripts" / "scaffold.py"),
            "--new",
            "--ci",
            "--name",
            "demo-x",
            "--domain",
            "programming",
            "--language",
            "python",
            "--extra-profiles",
            "devops-infra",
            "--target-dir",
            str(destino),
        ],
        capture_output=True,
        text=True,
        cwd=_ROOT,
    )
    assert r.returncode == 1, r.stdout + r.stderr
    assert "devops-infra" in r.stdout + r.stderr
    assert list(destino.iterdir()) == []
