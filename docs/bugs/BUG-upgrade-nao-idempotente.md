<!-- Criado em: 16/12/2026 19:18 -->
<!-- Modificado em: 16/12/2026 19:18 -->

# BUG — `--upgrade` não idempotente: o 2º upgrade ainda muda arquivos

**Encontrado em:** 16/12/2026 (PR #118, teste `xfail` estrito `test_segundo_upgrade_diz_que_esta_atualizado`). Diagnóstico completo feito em 16/12/2026, na Fase 3 do plano de conclusão.
**Testes:** `tests/test_upgrade_idempotente.py`.
**Status:** parcialmente corrigido. O restante depende do [questionário](../planning/QUESTIONARIO-FASE3-UPGRADE-IDEMPOTENTE-2026-12-16.md).

## Diagnóstico

Projeto gerado com `--new --ci`, seguido de três `--upgrade --ci`. Antes e depois de cada upgrade, registrei o hash de todos os arquivos (fora `.git/`). Em regime estável (do 2º para o 3º upgrade), estes mudavam:

| Arquivo | Causa | Situação |
|---|---|---|
| `.github/ISSUE_TEMPLATE/*.md` | `IssueTemplateMerger._merge_markdown` tratava o corpo como "updated" sempre que a similaridade passava de 0,7, inclusive 1,0. O arquivo era renomeado para um backup com carimbo e regravado a cada upgrade. | ✅ corrigido: sem mudança de frontmatter nem de corpo, fica `skipped` e sem backup |
| `.git-hooks/pre-commit.secrets` | Regravado e reportado como `updated` sempre ("garantir versão atualizada"). Na criação, saía sem `+x`, que só o upgrade aplicava. | ✅ corrigido: igual e executável fica `skipped`; a criação já aplica `0755` |
| Mensagem final | Contava só os `created`, e dizia "já está atualizado" depois de `updated`/`merged`. | ✅ corrigido: `_alterados()` conta `created`, `updated` e `merged` |
| `.copilot-rules.md` | O plugin recria `.copilot-rules-<projeto>.md`, e a consolidação o funde no `.copilot-rules.md` e o apaga. O arquivo ganha um comentário `<!-- Consolidado de … -->` por upgrade e cresce. | ⏳ D1 |
| `.scaffold-state.yaml` | `updated_at` é gravado em todo upgrade, em UTC. | ⏳ D2 |
| `.specify/integrations/*.manifest.json` | `specify init --force` regrava o `installed_at`. | ⏳ D3 |

Só no 1º upgrade de um projeto recém-gerado:

| Arquivo | Causa | Situação |
|---|---|---|
| `.gitignore` | O merger acrescenta `.vault_pass`, `*secret*`, `*password*` e `*token*`, que a criação não tem. Os três últimos fazem o git ignorar arquivos legítimos. | ⏳ D4 |
| `docs/PROFILE-GUIDE-core.md` | Gerado pelo upgrade e pelo compose, mas não pela criação. | ⏳ D5 |

## Critério de pronto

O teste `tests/test_flow_upgrade_ramos.py::test_segundo_upgrade_diz_que_esta_atualizado` (hoje `xfail` estrito) passa: o 2º upgrade não muda nenhum arquivo e diz "já está atualizado".
