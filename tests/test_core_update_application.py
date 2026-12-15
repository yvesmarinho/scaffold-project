# -*- coding: utf-8 -*-
"""
NOME: test_core_update_application.py
TITULO: Casos de uso do update-core com portas falsas (issue #98)
DATA: 15/12/2026 11:15
MODIFICADO: 15/12/2026 11:16
VERSÃO: 0.1.0
DEPEND: lib.core_update

STATUS: DEV
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pytest
from lib.core_update.application import AtualizarCore, DiagnosticarCore
from lib.core_update.domain import (
    CloneError,
    EstadoInstalacao,
    FerramentaAusenteError,
    InstaladorFalhouError,
    InstaladorRecusouError,
    RegistroInvalidoError,
    SegredoAusenteError,
    TagInexistenteError,
    VersaoCore,
)

C_ANTIGO = "a" * 40
C_NOVO = "b" * 40
V = VersaoCore("v0.4.0")


@dataclass
class RepoFalso:
    caminho: Path = Path("/tmp/clone")
    presente: bool = True
    tags: dict[str, str] = field(default_factory=lambda: {"v0.4.0": C_NOVO})
    segredo: bool = True
    # pares (a, b) em que a é ancestral de b
    ancestrais: set[tuple[str, str]] = field(default_factory=set)
    ancestralidade_conhecida: bool = True
    falha_clone: bool = False
    falha_fetch: bool = False
    falha_checkout: bool = False
    chamadas: list[str] = field(default_factory=list)

    def existe(self) -> bool:
        return self.presente

    def clonar(self) -> None:
        self.chamadas.append("clonar")
        if self.falha_clone:
            raise CloneError("gh repo clone falhou")
        self.presente = True

    def buscar_tags(self) -> None:
        self.chamadas.append("buscar_tags")
        if self.falha_fetch:
            raise CloneError("git fetch falhou")

    def commit_da_tag(self, tag: str) -> str | None:
        return self.tags.get(tag)

    def tem_segredo(self) -> bool:
        return self.segredo

    def trocar_para(self, tag: str) -> None:
        self.chamadas.append(f"trocar_para:{tag}")
        if self.falha_checkout:
            raise CloneError("checkout falhou")

    def e_ancestral(self, a: str, b: str) -> bool | None:
        if not self.ancestralidade_conhecida:
            return None
        return (a, b) in self.ancestrais


@dataclass
class InstaladorFalso:
    codigo: int = 0
    ausente: bool = False
    chamadas: list[tuple[Path, bool]] = field(default_factory=list)

    def instalar(self, clone: Path, force: bool = False) -> int:
        if self.ausente:
            raise FerramentaAusenteError("uv não encontrado no PATH")
        self.chamadas.append((clone, force))
        return self.codigo


@dataclass
class RegistroFalso:
    commit: str | None = None
    invalido: bool = False

    def commit_instalado(self) -> str | None:
        if self.invalido:
            raise RegistroInvalidoError("instalacao.json ilegível")
        return self.commit


# ---------------------------------------------------------------------------
# AtualizarCore — falhas primeiro
# ---------------------------------------------------------------------------


class TestAtualizarCoreFalhas:
    def test_clone_ausente_e_falha_ao_clonar_propaga_clone_error(self) -> None:
        repo = RepoFalso(presente=False, falha_clone=True)
        inst = InstaladorFalso()
        with pytest.raises(CloneError):
            AtualizarCore(repo, inst).executar(V)
        assert inst.chamadas == []

    def test_falha_no_fetch_nao_instala(self) -> None:
        repo = RepoFalso(falha_fetch=True)
        inst = InstaladorFalso()
        with pytest.raises(CloneError):
            AtualizarCore(repo, inst).executar(V)
        assert inst.chamadas == []

    def test_tag_inexistente_nao_troca_nem_instala(self) -> None:
        repo = RepoFalso(tags={})
        inst = InstaladorFalso()
        with pytest.raises(TagInexistenteError, match="v0.4.0"):
            AtualizarCore(repo, inst).executar(V)
        assert not any(c.startswith("trocar_para") for c in repo.chamadas)
        assert inst.chamadas == []

    def test_sem_segredo_para_antes_de_trocar_a_tag(self) -> None:
        repo = RepoFalso(segredo=False)
        inst = InstaladorFalso()
        with pytest.raises(SegredoAusenteError, match="obsidian.json"):
            AtualizarCore(repo, inst).executar(V)
        assert not any(c.startswith("trocar_para") for c in repo.chamadas)
        assert inst.chamadas == []

    def test_falha_no_checkout_nao_instala(self) -> None:
        repo = RepoFalso(falha_checkout=True)
        inst = InstaladorFalso()
        with pytest.raises(CloneError):
            AtualizarCore(repo, inst).executar(V)
        assert inst.chamadas == []

    def test_uv_ausente_propaga_ferramenta_ausente(self) -> None:
        with pytest.raises(FerramentaAusenteError, match="uv"):
            AtualizarCore(RepoFalso(), InstaladorFalso(ausente=True)).executar(V)

    def test_instalador_saida_1_vira_instalador_falhou(self) -> None:
        with pytest.raises(InstaladorFalhouError) as erro:
            AtualizarCore(RepoFalso(), InstaladorFalso(codigo=1)).executar(V)
        assert erro.value.codigo == 1

    def test_instalador_saida_2_vira_recusa_com_codigo_2(self) -> None:
        with pytest.raises(InstaladorRecusouError) as erro:
            AtualizarCore(RepoFalso(), InstaladorFalso(codigo=2)).executar(V)
        assert erro.value.codigo == 2

    @pytest.mark.parametrize("codigo", [3, 127, -9])
    def test_instalador_saida_inesperada_vira_falha(self, codigo: int) -> None:
        with pytest.raises(InstaladorFalhouError):
            AtualizarCore(RepoFalso(), InstaladorFalso(codigo=codigo)).executar(V)

    def test_versao_nao_e_versao_core(self) -> None:
        with pytest.raises(TypeError):
            AtualizarCore(RepoFalso(), InstaladorFalso()).executar("v0.4.0")  # type: ignore[arg-type]


class TestAtualizarCoreSucesso:
    def test_clone_ausente_clona_busca_troca_e_instala(self) -> None:
        repo = RepoFalso(presente=False)
        inst = InstaladorFalso()
        resultado = AtualizarCore(repo, inst).executar(V)
        assert repo.chamadas == ["clonar", "buscar_tags", "trocar_para:v0.4.0"]
        assert inst.chamadas == [(repo.caminho, False)]
        assert resultado.clonado is True
        assert resultado.commit == C_NOVO
        assert resultado.versao == V

    def test_clone_existente_nao_clona_de_novo(self) -> None:
        repo = RepoFalso()
        resultado = AtualizarCore(repo, InstaladorFalso()).executar(V)
        assert "clonar" not in repo.chamadas
        assert resultado.clonado is False

    def test_force_e_repassado_ao_instalador(self) -> None:
        inst = InstaladorFalso()
        AtualizarCore(RepoFalso(), inst).executar(V, force=True)
        assert inst.chamadas[0][1] is True


# ---------------------------------------------------------------------------
# DiagnosticarCore (--dry-run)
# ---------------------------------------------------------------------------


class TestDiagnosticarCore:
    def test_nunca_clona_nem_troca_nem_instala(self) -> None:
        repo = RepoFalso(presente=False)
        diag = DiagnosticarCore(repo, RegistroFalso(commit=C_ANTIGO)).executar(V)
        assert "clonar" not in repo.chamadas
        assert not any(c.startswith("trocar_para") for c in repo.chamadas)
        assert diag.estado is EstadoInstalacao.INDETERMINADA
        assert "clone" in diag.detalhe

    def test_sem_registro_e_nao_instalada(self) -> None:
        diag = DiagnosticarCore(RepoFalso(), RegistroFalso(commit=None)).executar(V)
        assert diag.estado is EstadoInstalacao.NAO_INSTALADA
        assert diag.commit_fixado == C_NOVO

    def test_registro_invalido_propaga(self) -> None:
        with pytest.raises(RegistroInvalidoError):
            DiagnosticarCore(RepoFalso(), RegistroFalso(invalido=True)).executar(V)

    def test_tag_inexistente_propaga(self) -> None:
        with pytest.raises(TagInexistenteError):
            DiagnosticarCore(
                RepoFalso(tags={}), RegistroFalso(commit=C_ANTIGO)
            ).executar(V)

    def test_tag_fixada_mais_nova_aponta_atrasada(self) -> None:
        repo = RepoFalso(ancestrais={(C_ANTIGO, C_NOVO)})
        diag = DiagnosticarCore(repo, RegistroFalso(commit=C_ANTIGO)).executar(V)
        assert diag.estado is EstadoInstalacao.ATRASADA
        assert diag.commit_instalado == C_ANTIGO

    def test_mesmo_commit_e_em_dia(self) -> None:
        diag = DiagnosticarCore(RepoFalso(), RegistroFalso(commit=C_NOVO)).executar(V)
        assert diag.estado is EstadoInstalacao.EM_DIA

    def test_instalado_mais_novo_que_a_tag_e_a_frente(self) -> None:
        repo = RepoFalso(ancestrais={(C_NOVO, C_ANTIGO)})
        diag = DiagnosticarCore(repo, RegistroFalso(commit=C_ANTIGO)).executar(V)
        assert diag.estado is EstadoInstalacao.A_FRENTE

    def test_sem_relacao_e_divergente(self) -> None:
        diag = DiagnosticarCore(RepoFalso(), RegistroFalso(commit=C_ANTIGO)).executar(V)
        assert diag.estado is EstadoInstalacao.DIVERGENTE

    def test_ancestralidade_desconhecida_e_indeterminada(self) -> None:
        repo = RepoFalso(ancestralidade_conhecida=False)
        diag = DiagnosticarCore(repo, RegistroFalso(commit=C_ANTIGO)).executar(V)
        assert diag.estado is EstadoInstalacao.INDETERMINADA

    def test_fetch_falha_usa_tags_locais_e_avisa(self) -> None:
        repo = RepoFalso(falha_fetch=True)
        diag = DiagnosticarCore(repo, RegistroFalso(commit=C_NOVO)).executar(V)
        assert diag.estado is EstadoInstalacao.EM_DIA
        assert "tags locais" in diag.detalhe
