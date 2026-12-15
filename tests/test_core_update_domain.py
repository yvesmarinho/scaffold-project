# -*- coding: utf-8 -*-
"""
NOME: test_core_update_domain.py
TITULO: Domínio do update-core — versão fixada e classificação (issue #98)
DATA: 15/12/2026 11:15
MODIFICADO: 15/12/2026 11:17
VERSÃO: 0.1.0
DEPEND: lib.core_update.domain

STATUS: DEV
"""

from __future__ import annotations

import pytest
from lib.core_update.domain import (
    SAIDA_FALHA,
    SAIDA_RECUSA,
    CloneError,
    EstadoInstalacao,
    InstaladorRecusouError,
    VersaoCore,
    VersaoInvalidaError,
    classificar,
    commit_valido,
)

A = "a" * 40
B = "b" * 40


class TestVersaoCore:
    @pytest.mark.parametrize(
        "texto",
        [
            "",
            "   ",
            "\n",
            "0.4.0",
            "v0.4",
            "v0.4.0-rc1",
            "V0.4.0",
            "v0.4.0 extra",
            "main",
        ],
    )
    def test_formatos_invalidos_sao_recusados(self, texto: str) -> None:
        with pytest.raises(VersaoInvalidaError):
            VersaoCore.de_texto(texto)

    def test_conteudo_nao_texto_e_recusado(self) -> None:
        with pytest.raises(VersaoInvalidaError):
            VersaoCore.de_texto(None)  # type: ignore[arg-type]

    def test_versao_invalida_sai_com_codigo_de_recusa(self) -> None:
        assert VersaoInvalidaError.codigo == SAIDA_RECUSA

    def test_espacos_e_quebra_de_linha_sao_ignorados(self) -> None:
        assert VersaoCore.de_texto("  v1.12.3\n").tag == "v1.12.3"


class TestCodigos:
    def test_falhas_comuns_saem_com_1(self) -> None:
        assert CloneError.codigo == SAIDA_FALHA

    def test_recusa_do_instalador_sai_com_2(self) -> None:
        assert InstaladorRecusouError.codigo == SAIDA_RECUSA


class TestCommitValido:
    @pytest.mark.parametrize("valor", [None, "", "abc", "A" * 40, "g" * 40, 123])
    def test_invalidos(self, valor: object) -> None:
        assert commit_valido(valor) is False

    def test_valido(self) -> None:
        assert commit_valido(A) is True


class TestClassificar:
    def test_sem_instalacao(self) -> None:
        assert classificar(None, None, None, None) is EstadoInstalacao.NAO_INSTALADA

    def test_sem_commit_fixado(self) -> None:
        assert classificar(A, None, None, None) is EstadoInstalacao.INDETERMINADA

    def test_divergente_so_com_as_duas_ancestralidades_falsas(self) -> None:
        assert classificar(A, B, False, False) is EstadoInstalacao.DIVERGENTE

    def test_ancestralidade_parcial_e_indeterminada(self) -> None:
        assert classificar(A, B, False, None) is EstadoInstalacao.INDETERMINADA
