<!-- Criado em: 16/12/2026 11:44 -->
<!-- Modificado em: 27/12/2026 17:42 -->

# Plano de ação para concluir o Scaffold Project Template

**Base**: `docs/TODO.md` em 16/12/2026 (31 itens abertos), `/code-review high` sem achados, cobertura medida hoje e estado da `main` em `0fad416`.

## 1. O que é "concluído" (decisão D1: aceita em 16/12/2026)

O projeto está concluído quando a **v2.0.0** for publicada com:

1. **Nada aberto no TODO.** Cada item foi feito, descartado com justificativa ou movido para um backlog pós-2.0 nomeado.
2. **Gates de qualidade das regras globais cumpridos**:
   - cobertura ≥ 90% em `scripts/lib/`, medida no CI;
   - `ruff check`, `ruff format --check` e `mypy` sem erros;
   - CI verde.
3. **`--upgrade` confiável**: um projeto antigo atualizado duas vezes seguidas não gera mudança, backup novo nem aviso na segunda vez.
4. **Integração com o core de sessão (`ocs`) validada nesta máquina.** O projeto recém-criado já aparece na lista de projetos ativos do Obsidian.
5. **CHANGELOG limpo, tag `v2.0.0` e tarball do `--publish` testado.**

Por que **2.0.0** e não 1.8.0: o `[Unreleased]` acumula sete meses de mudanças, e algumas quebram compatibilidade:
- a sessão local saiu (ADR-007);
- o `ProjectConfig.shared_dir` saiu;
- os ganchos dos plugins saíram;
- o formatter mudou para ruff.

## 2. Diagnóstico

| Área | Situação hoje | Lacuna |
|---|---|---|
| Release | Último: `v1.7.1` (21/05/2026); `SCAFFOLD_VERSION = "1.7.1"` | 7 meses sem release. O CHANGELOG tem `[1.7.1]` duplicado e um `[9.9.9] — 2026-03-14` duplicado, que parece resto de teste |
| Testes | 2270 passam, 29 pulados | — |
| Cobertura | `scripts/lib/`: **77%** (total `scripts/`: 60%) | Meta 90%. Os flows rodam em subprocesso nos testes e o coverage não os conta: `new_project` 9%, `merge_template` 5%, `objetivo_*` 12%. O número real é maior, mas não é medido. O `pytest.ini` sobrepõe o `pyproject.toml` |
| Lint e tipos | ruff sem erros; mypy com **1 erro** (`pyproject_merge.py:23`, `unused-ignore`) | Configuração do ruff em chaves obsoletas (`[tool.ruff]` → `[tool.ruff.lint]`) |
| `--upgrade` | 3 correções de 15/12 e a decisão 6 do ADR-003 concluída | 6 achados abertos da validação de 15/12 |
| Core `ocs` | `make update-core` existe (PR #99); ADR-009 **Proposto** | Sem validação real; nomes antigos das skills na documentação; o registro do projeto no Obsidian não existe |
| Higiene | — | `scripts/manage.py` (588 linhas, 0% de cobertura) é a TUI "Enterprise Ansible Manager", **de outro projeto**. Há itens do TODO de abril e maio provavelmente obsoletos (IMP-45, IMP-65 P1/P2) e um item duplicado (prioridade no `objetivo-init`) |

## 3. Plano por fases

Cada fase vira um ou mais PRs pequenos, sempre com branch, testes antes e CI verde. O formato de cada passo é **passo → verificação**.

### Fase 0: decisões (1 conversa, sem código)

As decisões estão na seção 4. Sem as respostas D1 a D5, as fases 1 e 4 não fecham.

### Fase 1: higiene do backlog e do repositório (1 sessão)

1. Descartar ou mover para o backlog pós-2.0, cada um com uma justificativa de uma linha:
   - IMP-65 P2 (dashboard de métricas do session-start): a sessão saiu do projeto com o ADR-007;
   - IMP-65 P1 Gaps (88 h);
   - IMP-45 (Engram como fallback);
   - IMP-47 (lint L2 em matriz).

   → `grep -c '^\s*- \[ \]' docs/TODO.md` cai, e nenhum item desses fica sem destino.
2. Fechar o item duplicado "prioridade no `objetivo-init.yaml`" (seção 2026-11-09+), apontando para o item P3 da seção 2026-12-16+ → resta só um item aberto sobre o tema.
3. `scripts/manage.py`: remover daqui (D3: não é movido para outro projeto) → o arquivo some, o `README.md` deixa de citá-lo e a cobertura total sobe.
4. CHANGELOG: tirar o `[1.7.1]` e o `[9.9.9]` duplicados → `grep -c '^## \[' CHANGELOG.md` não tem repetição.

### Fase 2: gates de qualidade (2 a 3 sessões)

1. Unificar a configuração do pytest em um lugar só (o `pyproject.toml` ou o `pytest.ini`) → `uv run pytest` gera o relatório de cobertura sem flag manual.
2. Medir cobertura também em subprocesso (`COVERAGE_PROCESS_START` com `parallel = true` e `coverage combine`) → `new_project`, `upgrade` e `merge_template` deixam de aparecer abaixo de 15%.
3. Publicar a cobertura no CI com `--cov-fail-under` igual ao valor medido (catraca) → o CI falha se a cobertura cair.
4. Testes de falha e de casos de borda nos módulos com maior lacuna real depois do passo 2 (hoje: `project.py` com 167 linhas sem teste, `objetivo_wizard.py` com 109, `upgrade.py` com 102, `composer.py`, `ui.py`). Subir a catraca a cada PR até 90% → a catraca chega a 90 em `scripts/lib/`.
5. Corrigir os achados menores:
   - mypy `unused-ignore` em `pyproject_merge.py:23`;
   - ruff `[tool.ruff.lint]`;
   - `pytestArgs` do workspace apontando para `test/`.

   → `mypy` e `ruff` sem erros nem avisos.

### Fase 3: `--upgrade` confiável (2 sessões)

> ✅ Concluída em 17/12/2026: os 7 itens. O reteste está em [VALIDACAO-upgrade-projetos-antigos-2026-12-15.md](../bugs/VALIDACAO-upgrade-projetos-antigos-2026-12-15.md#reteste-de-17122026-fase-3-concluída) (PRs #125 a #127).

Os itens vêm de [VALIDACAO-upgrade-projetos-antigos-2026-12-15.md](../bugs/VALIDACAO-upgrade-projetos-antigos-2026-12-15.md). Cada um começa pelo teste que reproduz o problema.

1. **Média**: SpecKit Copilot em modo legado. Cada upgrade recria `.github/prompts/` e mais um `prompts.bak-*`. Caminho já testado: `--integration-options="--skills"` e remover os prompts legados → a segunda rodada não cria `prompts.bak-*`.
2. `.copilot-rules` reconsolidado a cada upgrade, com o comentário "Consolidado de N" acumulando → a segunda rodada não muda o arquivo nem gera backup.
3. Aviso "DIVERGÊNCIA DE PATHS" no stdout do `--json` → o stdout faz `json.loads` mesmo com o projeto movido de pasta.
4. `validate_workspace_upgrade.py`: reprova projetos TypeScript e projetos novos → passa num projeto TS e num projeto recém-criado.
5. `.backups/copilot-rules/` e `.github/prompts.bak-*` no `.gitignore` gerado (D4) → `git status` limpo depois do upgrade.
6. `scaffold_version` sempre `1.0.0` no `.scaffold-state.yaml` → grava `SCAFFOLD_VERSION`.
7. **Teste de aceitação da fase**: upgrade duplo em 4 cópias de projetos reais de versões antigas → a segunda rodada termina com 0 mudanças.

### Fase 4: integração com o core `ocs` e o Obsidian (2 sessões)

Depende do core `obsidian-claude-system`: o comando `ocs` de cadastro de projeto está registrado no TODO dele (PR #63).

1. Validação real do `make update-core` nesta máquina (passos no TODO) → `ocs sessao saude --json` OK, e `make update-core ARGS=--dry-run` diz "em dia".
2. QUICKSTART: documentar o link para o `obsidian.json` existente; aceitar o ADR-009 (D2) → ADR com status **Aceito**.
3. Trocar os nomes antigos das skills (`/close-session`, `/today`…) pelos `ocs-*` na documentação e nas mensagens → `grep` pelos nomes antigos não acha nada fora do histórico.
4. `--upgrade` avisa quando o core está atrasado, sem instalar (D5) → aparece um aviso de uma linha no resumo. ✅ 17/12/2026 (`scripts/lib/core_update/aviso.py`)
5. **Projeto criado entra na lista de projetos ativos do Obsidian**, via `ocs`:
   - não duplica nota existente;
   - vault fora do ar só gera aviso;
   - `--ci` não registra.

   → criar um projeto faz aparecer `projects/<slug>.md` e o link no `00-index.md`. ✅ 17/12/2026 (`scripts/lib/vault_registro.py`; marca `vault` no state e `--upgrade --registrar-vault`, decisão D5 do [questionário](QUESTIONARIO-FASE4-REGISTRO-OBSIDIAN-2026-12-17.md))
6. **graphify no projeto gerado** (D6): na criação, seção `## graphify` no `CLAUDE.md` gerado e extração inicial (`graphify update .`); graphify ausente só gera aviso; `--ci` não extrai. No `--upgrade`, acrescentar a seção ao `CLAUDE.md` sem extrair e registrar no `docs/TODO.md` do projeto um item para rodar a extração → um projeto novo já tem `graphify-out/` e a seção; um projeto atualizado tem a seção e o item no TODO. ✅ 17/12/2026 (`scripts/lib/graphify_setup.py`)
7. Prioridade do projeto no `objetivo-init` (`alta`/`media`/`baixa`, os mesmos valores do vault), usada no registro do passo 5. ✅ 17/12/2026, ajustado pelo [questionário](QUESTIONARIO-FASE4-REGISTRO-OBSIDIAN-2026-12-17.md) (D1–D2): a **criação** pergunta prioridade e contexto (`--prioridade`, `--contexto`, padrões `media`/`pessoal`), gravados no `.scaffold-state.yaml`; o `objetivo-init` grava a prioridade só como informação. Para o passo 5: status `ativo`, descrição da criação (≤ 200 caracteres), slug padrão (D3); o `--upgrade` não cadastra, só avisa com o comando pronto se a nota não existir (D4).

### Fase 5: release v2.0.0 (1 sessão)

1. Fechar o `[Unreleased]` como `[2.0.0] — <data>`, com uma seção **"Quebras e migração"** que aponta para o `MIGRATION-GUIDE.md`. ✅ 27/12/2026
2. `SCAFFOLD_VERSION = "2.0.0"` e as versões que dependem dela (testes e perfis). ✅ 27/12/2026
3. Atualizar README, QUICKSTART e MIGRATION-GUIDE, acrescentando sem apagar o conteúdo anterior. ✅ 27/12/2026
4. `--publish`: gerar o tarball, extrair e criar um projeto a partir dele → `uv run --frozen scripts/scaffold.py --list-profiles` funciona dentro do pacote. ✅ 27/12/2026, sem o `--frozen`: com o uv 0.14.0 ele falha, por falta de um lockfile próprio do script (PEP 723). Valem `uv run scripts/scaffold.py` e `uv run --frozen python scripts/scaffold.py`.
5. Tag `v2.0.0` e GitHub Release → a release aparece com o tarball anexado. ✅ 27/12/2026: tag no merge do PR #136 (`ede756a`) e [release publicada](https://github.com/yvesmarinho/scaffold-project/releases/tag/v2.0.0)

### Fase 6: fora do repositório (operacional, em paralelo)

1. Rodar o `--upgrade` nos 3 projetos ainda ligados ao `.copilot-shared`: `cmdb-platform`, `python-n8n-collector` e `enterprise-database-docker` → `.copilot-rules.md` vira arquivo comum, com backup.
2. Arquivar ou apagar o `~/Documentos/DevOps/.copilot-shared/rules/.copilot-rules.md` contaminado (D7).
3. Projetos com o `.vscode/mcp.json` antigo (`obsidian-rest`): passar pelo `--upgrade` ou corrigir à mão, com confirmação projeto a projeto.
4. `personal-finance`: aplicar à mão a correção do `get_security_report` (o arquivo foi editado no próprio projeto).
5. Revisar commits com autor `Test User` (de 20/05 a 24/11) em outros repositórios e aplicar `.mailmap`.
6. Abrir issue no `obsidian-claude-system`: o link do `obsidian.json` aponta para dentro do clone.

### Backlog pós-2.0 (não bloqueia a conclusão)

- `helm lint` e `helm template` no CI do perfil k8s-helm.
- IMP-47: `make lint` real por toolchain, em matriz no CI.
- Seção genérica "Segurança (P0)" no template `copilot-rules.md`.

## 4. Decisões do dono do projeto (respondidas em 16/12/2026)

| # | Decisão | Recomendação | Decisão (16/12/2026) |
|---|---|---|---|
| D1 | A definição de "concluído" da seção 1 vale? A versão é **2.0.0**? | Sim: há quebras de compatibilidade | ✅ Definição aceita como está; versão **2.0.0** |
| D2 | Aceitar o ADR-009 (core por versão fixada)? | Aceitar depois da validação real (fase 4, passo 1) | ✅ Como recomendado |
| D3 | `scripts/manage.py` (TUI do Ansible): remover daqui ou mover para o `enterprise-ansible`? | Mover, porque não pertence ao scaffold | ✅ **Só remover daqui** (não mover) |
| D4 | Backups do upgrade (`.backups/`, `prompts.bak-*`) entram no `.gitignore` gerado? | Sim, como o `*.backup` | ✅ Ignorar os dois, também nos projetos existentes via `--upgrade` |
| D5 | O `--upgrade` avisa quando o core está atrasado? | Sim, só o aviso, sem instalar | ✅ Como recomendado |
| D6 | graphify: extrair na criação ou só preparar e orientar? | Extrair (só AST, sem custo), com aviso se o graphify estiver ausente | ✅ Extrair na criação; no `--upgrade`, só a seção no `CLAUDE.md` **e um item no `docs/TODO.md` do projeto para rodar a extração** |
| D7 | O que fazer com o `.copilot-shared` contaminado? | Arquivar fora de `~/Documentos/DevOps` depois da fase 6, passo 1 | ✅ Como recomendado |
| D8 | Descartar IMP-45, IMP-65 P1/P2 e IMP-47 (fase 1, passo 1)? | Descartar o IMP-45 e o IMP-65 P2; mover o IMP-65 P1 e o IMP-47 para o pós-2.0 | ✅ Como recomendado |

## 5. Ordem e esforço

| Fase | Depende de | Sessões (estimativa) |
|---|---|---|
| 0 Decisões | — | conversa |
| 1 Higiene | D3, D8 | 1 |
| 2 Qualidade | 1 | 2–3 |
| 3 `--upgrade` | 2, passo 1 (para medir) | 2 |
| 4 Core e Obsidian | D2, D5, D6 e o comando `ocs` do core | 2 |
| 5 Release | 1 a 4 | 1 |
| 6 Operacional | fase 5 (ou já, para os passos 1 e 2) | em paralelo |

Total estimado: **8 a 9 sessões**. O caminho crítico é fase 2 → fase 3 → fase 5. O risco principal é a fase 4, passo 5, que depende de uma entrega do `obsidian-claude-system`. Se ela atrasar, a v2.0.0 sai com "orientar no resumo final" no lugar do registro automático, e o registro vai para a 2.1.
