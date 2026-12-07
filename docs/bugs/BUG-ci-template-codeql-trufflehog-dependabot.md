<!-- Criado em: 07/12/2026 12:35 -->
<!-- Modificado em: 07/12/2026 12:41 -->
# Bug: workflows gerados falhavam em todo projeto (CodeQL, TruffleHog, Dependabot)

- **Origem**: revisão das notificações de falha de CI em 07/12/2026. Os mesmos três
  defeitos apareciam em 14 repositórios gerados por este template.

## Sintomas

| Arquivo gerado | Falha | Causa |
|---|---|---|
| `.github/workflows/security-scan.yml` | `CodeQL Analysis (javascript)` aborta no `database finalize` (exit 32) | matriz fixa `['python', 'javascript']` em projeto sem código JS |
| `.github/workflows/security-scan.yml` | `Secret Scanning`: "BASE and HEAD commits are the same" | `base` = branch padrão também em `push` na própria branch e no `schedule` |
| `.github/dependabot.yml` | atualização diária: "/package.json not found" / "No files found in /" | blocos `pip` e `npm` sempre presentes, com ou sem manifesto |

| `.github/workflows/git-validation.yml` (base-configs) | `Validate Branch Name`: setup-python sem manifesto | `cache: "pip"` exige `requirements.txt`/`pyproject.toml` |
| `.github/workflows/git-validation.yml` (base-configs) | `Validation Summary` falha em todo `push` | job de título do PR é pulado em `push` e o resumo exigia `success` |

## Correção

- `scripts/lib/project.py`: `codeql_languages_for()` mapeia a linguagem do projeto
  (`python` → `python`, `typescript` → `javascript-typescript`, `go` → `go`,
  `other` → `actions`); linguagem sem mapeamento levanta `UnsupportedLanguageError`
  antes de gravar qualquer arquivo.
- `dependabot.yml.tmpl` recebe `{{LANGUAGE_UPDATES}}`; os blocos ficam em
  `dependabot-pip.yml.tmpl` (python) e `dependabot-npm.yml.tmpl` (typescript).
- TruffleHog (template base e `lgpd-baseline`): `base` só é a branch padrão em
  `pull_request`; nos demais eventos fica vazia (scan do histórico inteiro, conforme
  a documentação do TruffleHog).

- `git-validation.yml`: `cache: "pip"` removido; o resumo aceita `skipped` no título do PR.

## Testes

- `tests/test_github_security_por_linguagem.py` (novos, escritos antes da correção:
  linguagem por linguagem, placeholders, base do TruffleHog, linguagem inválida/vazia).
- `tests/test_branches_projetos_gerados.py`: `test_git_validation_sem_cache_pip` e
  `test_git_validation_resumo_aceita_titulo_pulado_em_push`.
- `tests/test_smoke_imp27.py::test_secret_scan_trufflehog_so_usa_base_em_pull_request`.

## Projetos já gerados

Corrigidos um a um (PR por repositório). Projetos gerados antes desta versão recebem
a correção com `--upgrade --force`, que reescreve os arquivos gerenciados com divergência.
