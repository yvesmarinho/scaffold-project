<!-- Criado em: 16/12/2026 19:18 -->
<!-- Modificado em: 17/12/2026 09:07 -->

# BUG — `--upgrade` não idempotente: o 2º upgrade ainda muda arquivos

**Encontrado em:** 16/12/2026 (PR #118, teste `xfail` estrito `test_segundo_upgrade_diz_que_esta_atualizado`). Diagnóstico completo feito em 16/12/2026, na Fase 3 do plano de conclusão.
**Testes:** `tests/test_upgrade_idempotente.py` e `tests/test_upgrade_idempotente_decisoes.py`.
**Status:** ✅ corrigido em 17/12/2026, com as decisões D1–D5 do [questionário](../planning/QUESTIONARIO-FASE3-UPGRADE-IDEMPOTENTE-2026-12-16.md).

## Diagnóstico

Projeto gerado com `--new --ci`, seguido de três `--upgrade --ci`. Antes e depois de cada upgrade, registrei o hash de todos os arquivos (fora `.git/`). Em regime estável (do 2º para o 3º upgrade), estes mudavam:

| Arquivo | Causa | Situação |
|---|---|---|
| `.github/ISSUE_TEMPLATE/*.md` | `IssueTemplateMerger._merge_markdown` tratava o corpo como "updated" sempre que a similaridade passava de 0,7, inclusive 1,0. O arquivo era renomeado para um backup com carimbo e regravado a cada upgrade. | ✅ corrigido: sem mudança de frontmatter nem de corpo, fica `skipped` e sem backup |
| `.git-hooks/pre-commit.secrets` | Regravado e reportado como `updated` sempre ("garantir versão atualizada"). Na criação, saía sem `+x`, que só o upgrade aplicava. | ✅ corrigido: igual e executável fica `skipped`; a criação já aplica `0755` |
| Mensagem final | Contava só os `created`, e dizia "já está atualizado" depois de `updated`/`merged`. | ✅ corrigido: `_alterados()` conta `created`, `updated` e `merged` |
| `.copilot-rules.md` | O plugin recria `.copilot-rules-<projeto>.md`, e a consolidação o funde no `.copilot-rules.md` e o apaga. O arquivo ganha um comentário `<!-- Consolidado de … -->` por upgrade e cresce. | ✅ D1: a consolidação ignora o `.copilot-rules-<projeto>.md` oficial e só junta variantes legadas. `restore_consolidated_copilot_rules` devolve ao template o `.copilot-rules.md` que tem o marcador `<!-- Consolidado de`, com backup e aviso no resumo |
| `.scaffold-state.yaml` | `updated_at` é gravado em todo upgrade, em UTC. | ✅ D2: `write_scaffold_state(touch=…)`. O upgrade só atualiza `updated_at` quando mudou algo e não regrava o state sem mudança; o valor vai em America/Sao_Paulo com offset |
| `.specify/integrations/*.manifest.json` | `specify init --force` regrava o `installed_at`. | ✅ D3: o manifesto que só difere no `installed_at` volta ao anterior, e o item fica `skipped` |

Só no 1º upgrade de um projeto recém-gerado:

| Arquivo | Causa | Situação |
|---|---|---|
| `.gitignore` | O merger acrescenta `.vault_pass`, `*secret*`, `*password*` e `*token*`, que a criação não tem. Os três últimos fazem o git ignorar arquivos legítimos. | ✅ D4: o merger perdeu `*secret*`/`*password*`/`*token*` e ganhou as variantes do vault (`.vault_pass*`, `.vault_password*`, `vault_pass.txt`, `*.vault_pass`), que o `gitignore.tmpl` da criação também traz. `remove_broad_gitignore_patterns` tira os amplos do bloco Auto-Added |
| `docs/PROFILE-GUIDE-core.md` | Gerado pelo upgrade e pelo compose, mas não pela criação. | ✅ D5: a criação também gera o guia |

## Achado extra (17/12/2026)

Com D1–D5 aplicadas, o 1º upgrade de um projeto novo ainda regravava o `.scaffold-state.yaml`. A criação grava em `paths.target_dir` a pasta-pai e o upgrade in-place, a pasta do projeto. As duas formas apontam para o mesmo projeto, e `_validate_and_fix_paths` já aceitava ambas. Correção: `_target_dir_do_state` mantém o valor salvo quando ele aponta para o mesmo projeto. Projeto movido de pasta continua tendo o caminho corrigido.

## Verificação

- Projeto gerado com `--new --ci` e três `--upgrade --ci` reais seguidos: os três dizem "já está atualizado", e `git status` fica limpo.
- `test_primeiro_e_segundo_upgrade_nao_mudam_nenhum_arquivo` compara o hash de todos os arquivos (fora `.git/`) antes e depois do 1º e do 2º upgrade, com o `specify` real.

## Critério de pronto

O teste `tests/test_flow_upgrade_ramos.py::test_segundo_upgrade_diz_que_esta_atualizado` (hoje `xfail` estrito) passa: o 2º upgrade não muda nenhum arquivo e diz "já está atualizado". ✅ Atingido em 17/12/2026: o `xfail` foi removido.
