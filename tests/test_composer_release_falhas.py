# -*- coding: utf-8 -*-  # noqa: UP009
"""
NOME: test_composer_release_falhas.py
TITULO: composer.py e release.py — falhas, rollback e release real em repo temporário
DATA: 16/12/2026 16:44
MODIFICADO: 16/12/2026 16:45
VERSÃO: 1.0.0
DEPEND: pytest, git
STATUS: DEV

Fase 2, passo 4, do plano de conclusão.

composer: falhas de E/S no meio da composição, rollback (remove criados e
restaura atualizados), schemas de descritor com entradas inválidas, template
não UTF-8 e o loader YAML sem pyyaml.

release: o fluxo real (sem --dry-run) nunca era testado; aqui roda num repo
git temporário com o publish trocado por um stub.

Bugs de 16/12/2026 reproduzidos aqui:
- composer ``--update-profile-files``: o backup ia sempre para
  ``<arquivo>.backup`` e apagava um backup anterior diferente.
- release: o CHANGELOG era fechado antes de validar o ``config.py``; uma
  falha na etapa 4 deixava a release pela metade.
- release: a data vinha de ``date.today()`` (relógio do sistema; UTC no CI)
  em vez de America/Sao_Paulo.
"""

from __future__ import annotations

import builtins
import shutil
import subprocess
import textwrap
from datetime import UTC, datetime
from pathlib import Path

import pytest

from scripts.lib import composer, publish, release
from scripts.lib.composer import ProfileComposer
from scripts.lib.config import CreatedItem, ProjectConfig


def _falha(*_a: object, **_k: object) -> None:
    raise OSError("disco indisponível (simulado)")


# ===========================================================================
# composer
# ===========================================================================


def _descritor(nome: str, arquivos: list[str], layer: object = "layer2") -> str:
    linhas = [
        f"name: {nome}",
        f"layer: {layer}",
        f"templates_path: tpl/{nome}",
        "templates:",
    ]
    linhas += [f"  - path: {a}" for a in arquivos]
    return "\n".join(linhas) + "\n"


@pytest.fixture
def ambiente(tmp_path: Path) -> tuple[Path, ProjectConfig]:
    """Raiz do scaffold com 2 perfis (a: 2 arquivos, b: 1) e um projeto vazio."""
    raiz = tmp_path / "scaffold"
    descr = raiz / "profiles"
    descr.mkdir(parents=True)
    (descr / "a.yaml").write_text(_descritor("a", ["a1.md", "sub/a2.txt"], "core"))
    (descr / "b.yaml").write_text(_descritor("b", ["b1.md"], 3))
    for rel, txt in {
        "tpl/a/a1.md": "perfil a — {project_name}\n",
        "tpl/a/sub/a2.txt": "a2\n",
        "tpl/b/b1.md": "perfil b\n",
    }.items():
        (raiz / rel).parent.mkdir(parents=True, exist_ok=True)
        (raiz / rel).write_text(txt, encoding="utf-8")
    proj = tmp_path / "proj"
    proj.mkdir()
    cfg = ProjectConfig(
        project_name="demo",
        project_title="Demo",
        description="",
        domain="programming",
        language="python",
        github_repo=None,
        target_dir=proj,
        created_at="2026-12-16T16:44:00-03:00",
    )
    return raiz, cfg


def _composer(raiz: Path) -> ProfileComposer:
    return ProfileComposer(raiz / "profiles", raiz)


def test_compose_ordena_por_camada_com_layer_inteiro(ambiente) -> None:  # type: ignore[no-untyped-def]
    raiz, cfg = ambiente
    c = _composer(raiz)
    res = c.compose(["b", "a"], cfg)
    assert res.applied == ["a", "b"]  # core antes de layer 3
    assert c.get_layer("b") > c.get_layer("a")
    assert (cfg.target_dir / "a1.md").read_text() == "perfil a — demo\n"


def test_falha_no_segundo_perfil_desfaz_o_primeiro(
    ambiente,
    monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    raiz, cfg = ambiente
    c = _composer(raiz)
    original = c._apply_profile

    def _aplica(nome: str, cfg_: ProjectConfig, force: bool = False):  # type: ignore[no-untyped-def]
        if nome == "b":
            monkeypatch.setattr(Path, "write_bytes", _falha)
        return original(nome, cfg_, force=force)

    monkeypatch.setattr(c, "_apply_profile", _aplica)
    res = c.compose(["a", "b"], cfg)
    monkeypatch.undo()
    assert res.errors and "b1.md" in res.errors[0]
    assert res.applied == ["a"]
    assert not (cfg.target_dir / "a1.md").exists()
    assert not (cfg.target_dir / "sub" / "a2.txt").exists()
    assert len(res.rolled_back) == 2


def test_rollback_restaura_arquivo_atualizado(ambiente) -> None:  # type: ignore[no-untyped-def]
    raiz, cfg = ambiente
    alvo = cfg.target_dir / "a1.md"
    alvo.write_text("versão do usuário\n", encoding="utf-8")
    c = _composer(raiz)
    itens, erro = c._apply_profile("a", cfg, force=True)
    assert erro is None
    assert [i.status for i in itens if i.path == alvo] == ["updated"]
    c._rollback(itens)
    assert alvo.read_text(encoding="utf-8") == "versão do usuário\n"


def test_force_nao_apaga_backup_anterior(ambiente) -> None:  # type: ignore[no-untyped-def]
    raiz, cfg = ambiente
    alvo = cfg.target_dir / "a1.md"
    alvo.write_text("versão 2 do usuário\n", encoding="utf-8")
    antigo = cfg.target_dir / "a1.md.backup"
    antigo.write_text("backup antigo do usuário\n", encoding="utf-8")
    c = _composer(raiz)
    itens, erro = c._apply_profile("a", cfg, force=True)
    assert erro is None
    assert antigo.read_text(encoding="utf-8") == "backup antigo do usuário\n"
    backups = [p.read_text() for p in cfg.target_dir.glob("a1.md*.backup")]
    assert "versão 2 do usuário\n" in backups
    # e o rollback restaura a partir do backup novo, não do antigo
    c._rollback(itens)
    assert alvo.read_text(encoding="utf-8") == "versão 2 do usuário\n"


def test_destino_diferente_sem_force_preserva(ambiente) -> None:  # type: ignore[no-untyped-def]
    raiz, cfg = ambiente
    alvo = cfg.target_dir / "a1.md"
    alvo.write_text("meu\n", encoding="utf-8")
    c = _composer(raiz)
    assert c.divergent_files(["a", "nao-existe"], cfg) == [alvo]
    itens, _ = c._apply_profile("a", cfg)
    assert alvo.read_text(encoding="utf-8") == "meu\n"
    assert any("--update-profile-files" in (i.message or "") for i in itens)


def test_erro_ao_ler_template_interrompe(
    ambiente,
    monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    raiz, cfg = ambiente
    monkeypatch.setattr(Path, "read_text", _falha)
    itens, erro = _composer(raiz)._apply_profile("a", cfg)
    assert erro and itens[-1].status == "error"


def test_erro_no_backup_do_force_interrompe_sem_sobrescrever(
    ambiente,
    monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    raiz, cfg = ambiente
    alvo = cfg.target_dir / "a1.md"
    alvo.write_text("meu\n", encoding="utf-8")
    monkeypatch.setattr(shutil, "copy2", _falha)
    itens, erro = _composer(raiz)._apply_profile("a", cfg, force=True)
    assert erro and "Falha ao atualizar" in erro
    assert alvo.read_text(encoding="utf-8") == "meu\n"


def test_template_nao_utf8_e_copiado_como_binario(ambiente) -> None:  # type: ignore[no-untyped-def]
    raiz, cfg = ambiente
    (raiz / "tpl" / "a" / "a1.md").write_bytes(b"\xff\xfe bin\xe1rio")
    itens, erro = _composer(raiz)._apply_profile("a", cfg)
    assert erro is None
    assert (cfg.target_dir / "a1.md").read_bytes() == b"\xff\xfe bin\xe1rio"


def test_divergent_files_ignora_erro_de_leitura(
    ambiente,
    monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    raiz, cfg = ambiente
    (cfg.target_dir / "a1.md").write_text("meu\n", encoding="utf-8")
    c = _composer(raiz)
    monkeypatch.setattr(Path, "read_bytes", _falha)
    assert c.divergent_files(["a"], cfg) == []


def test_rollback_tolera_erro_ao_remover(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    criado = tmp_path / "x.md"
    criado.write_text("x", encoding="utf-8")
    atualizado = tmp_path / "y.md"
    atualizado.write_text("novo", encoding="utf-8")
    (tmp_path / "y.md.backup").write_text("velho", encoding="utf-8")
    itens = [
        CreatedItem(path=criado, kind="file", status="created"),
        CreatedItem(path=atualizado, kind="file", status="updated"),
    ]
    c = ProfileComposer(tmp_path / "sem-perfis", tmp_path)
    monkeypatch.setattr(Path, "unlink", _falha)
    monkeypatch.setattr(Path, "replace", _falha)
    assert c._rollback(itens) == []


def test_get_template_entries_ignora_entradas_invalidas() -> None:
    schema_a = {
        "templates_path": "tpl/x/",
        "templates": ["texto", {"path": ""}, {"path": "sbom.json", "generated": True}],
    }
    schema_b = {"generates": {"files": ["texto", {"source": "s"}]}}
    assert composer.get_template_entries(schema_a) == []
    assert composer.get_template_entries(schema_b) == []
    assert composer.get_template_entries({"outro": 1}) == []
    assert (
        composer.get_template_entries({**schema_a, "templates_status": "pendente"})
        == []
    )


def test_loader_sem_pyyaml_le_campos_escalares(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    arq = tmp_path / "p.yaml"
    arq.write_text(
        textwrap.dedent("""\
            # comentário
            name: "meu-perfil"
            layer: 'core'
            description: |
              texto em bloco
            vazio:
        """),
        encoding="utf-8",
    )
    original = builtins.__import__

    def _sem_yaml(nome: str, *a: object, **k: object):  # type: ignore[no-untyped-def]
        if nome == "yaml":
            raise ImportError("pyyaml ausente (simulado)")
        return original(nome, *a, **k)

    monkeypatch.setattr(builtins, "__import__", _sem_yaml)
    assert composer._load_yaml(arq) == {"name": "meu-perfil", "layer": "core"}


# ===========================================================================
# release
# ===========================================================================

_CHANGELOG = textwrap.dedent("""\
    # Changelog

    ## [Unreleased]

    ### Added
    - Novidade A

    ## [1.0.0] — 2026-01-01

    ### Added
    - Release inicial
""")


def _git(raiz: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=raiz, check=True, capture_output=True, text=True
    ).stdout


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    raiz = tmp_path / "repo"
    (raiz / "scripts" / "lib").mkdir(parents=True)
    (raiz / "CHANGELOG.md").write_text(_CHANGELOG, encoding="utf-8")
    (raiz / "scripts" / "lib" / "config.py").write_text(
        'SCAFFOLD_VERSION = "1.0.0"\n', encoding="utf-8"
    )
    _git(raiz, "init", "-q", "-b", "main")
    _git(raiz, "config", "user.email", "test@example.com")
    _git(raiz, "config", "user.name", "Test")
    _git(raiz, "add", ".")
    _git(raiz, "commit", "-q", "-m", "inicial")

    class _Publicado:
        def __init__(self, caminho: Path) -> None:
            self.tarball_path = caminho

    def _publish(out: Path, _root: Path, version: str) -> _Publicado:
        alvo = out / f"stub-v{version}.tar.gz"
        alvo.write_bytes(b"tar")
        return _Publicado(alvo)

    monkeypatch.setattr(publish, "publish_template", _publish)
    return raiz


def _arquivos(raiz: Path) -> tuple[str, str]:
    return (
        (raiz / "CHANGELOG.md").read_text(encoding="utf-8"),
        (raiz / "scripts" / "lib" / "config.py").read_text(encoding="utf-8"),
    )


def test_release_real_fecha_changelog_sobe_versao_gera_tarball_e_tag(
    repo: Path,
) -> None:
    res = release.run_release("v1.1.0", repo)
    assert res.ok and res.tag_created
    changelog, config = _arquivos(repo)
    assert "## [Unreleased]\n\n---\n\n## [1.1.0] — " in changelog
    assert 'SCAFFOLD_VERSION = "1.1.0"' in config
    assert res.tarball and res.tarball.exists()
    assert "Novidade A" in _git(repo, "tag", "-l", "-n9", "v1.1.0")


def test_release_tag_existente_nao_mexe_em_nada(repo: Path) -> None:
    _git(repo, "tag", "v1.1.0")
    antes = _arquivos(repo)
    res = release.run_release("1.1.0", repo)
    assert not res.ok and "já existe" in res.errors[0]
    assert _arquivos(repo) == antes


def test_release_sem_changelog(repo: Path) -> None:
    (repo / "CHANGELOG.md").unlink()
    res = release.run_release("1.1.0", repo)
    assert "CHANGELOG.md não encontrado" in res.errors[0]


@pytest.mark.parametrize("dry_run", [True, False])
@pytest.mark.parametrize(
    ("changelog", "trecho"),
    [
        ("# Changelog\n\n## [1.0.0] — 2026-01-01\n- x\n", "Unreleased"),
        ("# Changelog\n\n## [Unreleased]\n\n## [1.0.0] — 2026-01-01\n- x\n", "vazia"),
    ],
)
def test_release_changelog_invalido_nao_altera_config(
    repo: Path, changelog: str, trecho: str, dry_run: bool
) -> None:
    (repo / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
    antes = _arquivos(repo)
    res = release.run_release("1.1.0", repo, dry_run=dry_run)
    assert not res.ok and trecho in res.errors[0]
    assert _arquivos(repo) == antes


@pytest.mark.parametrize("dry_run", [True, False])
@pytest.mark.parametrize("config", [None, "OUTRA = 1\n"])
def test_release_config_invalido_nao_fecha_o_changelog(
    repo: Path, config: str | None, dry_run: bool
) -> None:
    caminho = repo / "scripts" / "lib" / "config.py"
    if config is None:
        caminho.unlink()
    else:
        caminho.write_text(config, encoding="utf-8")
    res = release.run_release("1.1.0", repo, dry_run=dry_run)
    assert not res.ok and "config.py" in res.errors[0]
    assert (repo / "CHANGELOG.md").read_text(encoding="utf-8") == _CHANGELOG


def test_release_falha_na_tag_avisa_que_os_arquivos_mudaram(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _tag_falha(*_a: object, **_k: object) -> None:
        raise subprocess.CalledProcessError(128, "git tag", stderr="fatal: simulado\n")

    monkeypatch.setattr(release, "create_git_tag", _tag_falha)
    res = release.run_release("1.1.0", repo)
    assert not res.ok and not res.tag_created
    assert "fatal: simulado" in res.errors[0]
    assert "git checkout" in res.errors[0]  # orienta a desfazer o que já foi gravado


def test_release_changelog_sem_versao_anterior(repo: Path) -> None:
    (repo / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n\n- única novidade\n", encoding="utf-8"
    )
    res = release.run_release("0.1.0", repo)
    assert res.ok
    texto = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [0.1.0] — " in texto and "única novidade" in texto


def test_data_da_release_usa_america_sao_paulo() -> None:
    # 01:30 UTC de 17/12 ainda é 16/12 em São Paulo (UTC-3)
    agora = datetime(2026, 12, 17, 1, 30, tzinfo=UTC)
    assert release._data_release(agora) == "2026-12-16"


def test_release_result_ok_exige_sucesso_sem_erros() -> None:
    r = release.ReleaseResult(version="1.0.0", success=True)
    assert r.ok
    r.errors.append("x")
    assert not r.ok
