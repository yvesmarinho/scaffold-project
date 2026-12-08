"""
Testes do dependabot.yml e do security-scan.yml gerados conforme a linguagem.

Ref: docs/bugs/2026-12-07-ci-template-defeitos.md
     - CodeQL não pode analisar linguagem sem código no projeto (falha "no source")
     - Dependabot não pode listar ecossistema sem manifesto (falha "not found")
     - TruffleHog não pode usar base == head fora de pull_request
"""

from pathlib import Path

import pytest
import yaml

from scripts.lib.config import ProjectConfig
from scripts.lib.project import (
    UnsupportedLanguageError,
    codeql_languages_for,
    generate_github_security_files,
)


def _config(tmp_path: Path, language: str) -> ProjectConfig:
    (tmp_path / "proj").mkdir(parents=True, exist_ok=True)
    return ProjectConfig(
        project_name="proj",
        project_title="Proj",
        description="Projeto de teste",
        domain="programming",
        language=language,  # type: ignore[arg-type]
        github_repo="https://github.com/org/proj",
        shared_dir=Path("/tmp/shared"),
        target_dir=tmp_path,
        created_at="2026-12-07T12:00:00",
    )


def _gerar(tmp_path: Path, language: str) -> tuple[dict, dict, str]:
    generate_github_security_files(_config(tmp_path, language))
    gh = tmp_path / "proj" / ".github"
    dependabot_txt = (gh / "dependabot.yml").read_text(encoding="utf-8")
    scan_txt = (gh / "workflows" / "security-scan.yml").read_text(encoding="utf-8")
    return yaml.safe_load(dependabot_txt), yaml.safe_load(scan_txt), scan_txt


def _ecossistemas(dependabot: dict) -> set[str]:
    return {u["package-ecosystem"] for u in dependabot["updates"]}


@pytest.mark.parametrize(
    ("language", "esperado"),
    [
        ("python", ["python"]),
        ("typescript", ["javascript-typescript"]),
        ("go", ["go"]),
        ("other", ["actions"]),
    ],
)
def test_codeql_analisa_so_a_linguagem_do_projeto(tmp_path, language, esperado):
    _, scan, _ = _gerar(tmp_path, language)
    assert scan["jobs"]["codeql"]["strategy"]["matrix"]["language"] == esperado


@pytest.mark.parametrize(
    ("language", "esperado"),
    [
        ("python", {"github-actions", "pip"}),
        ("typescript", {"github-actions", "npm"}),
        ("go", {"github-actions"}),
        ("other", {"github-actions"}),
    ],
)
def test_dependabot_sem_ecossistema_sem_manifesto(tmp_path, language, esperado):
    dependabot, _, _ = _gerar(tmp_path, language)
    assert _ecossistemas(dependabot) == esperado


@pytest.mark.parametrize("language", ["python", "typescript", "go", "other"])
def test_nenhum_placeholder_sobra(tmp_path, language):
    generate_github_security_files(_config(tmp_path, language))
    gh = tmp_path / "proj" / ".github"
    for f in (gh / "dependabot.yml", gh / "workflows" / "security-scan.yml"):
        texto = f.read_text(encoding="utf-8").replace("${{", "")
        assert "{{" not in texto, f.name


def test_trufflehog_so_usa_base_em_pull_request(tmp_path):
    _, scan, texto = _gerar(tmp_path, "python")
    passos = scan["jobs"]["secret-scan"]["steps"]
    truffle = next(p for p in passos if "trufflehog" in p.get("uses", ""))
    base = truffle["with"]["base"]
    assert "github.event_name == 'pull_request'" in base
    assert "base: ${{ github.event.repository.default_branch }}" not in texto


def test_linguagem_desconhecida_levanta_erro_semantico():
    with pytest.raises(UnsupportedLanguageError):
        codeql_languages_for("cobol")


def test_linguagem_vazia_levanta_erro_semantico():
    with pytest.raises(UnsupportedLanguageError):
        codeql_languages_for("")


def test_linguagem_desconhecida_nao_gera_arquivos(tmp_path):
    with pytest.raises(UnsupportedLanguageError):
        generate_github_security_files(_config(tmp_path, "cobol"))
    assert not (tmp_path / "proj" / ".github" / "dependabot.yml").exists()
