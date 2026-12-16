<!-- Criado em: 16/12/2026 12:19 -->
<!-- Modificado em: 16/12/2026 12:27 -->

# Questionário: decisões do plano de conclusão

**Plano**: [PLANO-ACAO-CONCLUSAO-2026-12-16.md](PLANO-ACAO-CONCLUSAO-2026-12-16.md), seção 4.

**Como responder**: marque uma opção com `[x]` e, se quiser, complete "Observações". Responder só com o número também serve (ex.: "D3: opção 1"). As questões **D1 a D8** bloqueiam fases do plano; a coluna "Bloqueia" diz qual.

| # | Tema | Bloqueia |
|---|---|---|
| D1 | Definição de "concluído" e versão | Fase 5 (release) |
| D2 | Aceitar o ADR-009 | Fase 4, passo 2 |
| D3 | `scripts/manage.py` | Fase 1, passo 3 |
| D4 | Backups do `--upgrade` no `.gitignore` gerado | Fase 3, passo 5 |
| D5 | Aviso de core atrasado no `--upgrade` | Fase 4, passo 4 |
| D6 | graphify no projeto gerado | Fase 4, passo 6 |
| D7 | `.copilot-shared` contaminado | Fase 6, passo 2 |
| D8 | Itens antigos do TODO (IMP-45, IMP-65, IMP-47) | Fase 1, passo 1 |

---

## D1. Definição de "concluído" e versão

**Contexto**: o último release é a `v1.7.1` (21/05/2026). Desde então saíram coisas que quebram compatibilidade: a sessão local (ADR-007), o `ProjectConfig.shared_dir` e os ganchos `collect_config`/`get_config_defaults` dos plugins; o formatter passou a ser o ruff.

O plano propõe que o projeto está concluído quando a release sair com:

1. TODO sem item aberto (feito, descartado com justificativa ou movido para o backlog pós-release);
2. cobertura ≥ 90% em `scripts/lib/` medida no CI, `ruff` e `mypy` sem erros, CI verde;
3. `--upgrade` rodado duas vezes seguidas sem mudança na segunda vez;
4. integração com o core `ocs` validada e projeto novo registrado no Obsidian;
5. CHANGELOG limpo, tag e tarball do `--publish` testado.

**D1.a — A definição acima vale?**

- [x] 1. Sim, como está **(recomendado)**
- [ ] 2. Sim, com ajustes (descrever em Observações)
- [ ] 3. Não; outra definição (descrever)

**D1.b — Qual versão?**

- [x] 1. `2.0.0` (há quebras de compatibilidade) **(recomendado)**
- [ ] 2. `1.8.0`
- [ ] 3. Outra:

**Observações:**

---

## D2. Aceitar o ADR-009 (core de sessão por versão fixada)

**Contexto**: o PR #99 criou `make update-core`, que instala o core `obsidian-claude-system` na tag fixada em `scaffold/core-version` (`v0.4.0`). O [ADR-009](../adr/ADR-009-core-global-distribuido-por-versao-fixada.md) está **Proposto**. Ainda falta a validação real nesta máquina (fase 4, passo 1).

- [x] 1. Aceitar depois da validação real **(recomendado)**
- [ ] 2. Aceitar já
- [ ] 3. Revisar o ADR antes (descrever o que mudar)

**Observações:**

---

## D3. `scripts/manage.py`

**Contexto**: arquivo de 588 linhas, 0% de cobertura, com docstring "Enterprise Ansible Manager — TUI: gerenciador interativo para operações de infraestrutura VPS / SSH SPA / ZTA". Não é usado pelo gerador; o `README.md` o cita como "Project management". Parece pertencer ao projeto `enterprise-ansible`.

- [ ] 1. Mover para o `enterprise-ansible` e remover daqui **(recomendado)**
- [x] 2. Só remover daqui (já existe lá ou não é mais usado)
- [ ] 3. Manter (explicar o uso no scaffold)

**Observações:**

---

## D4. Backups do `--upgrade` no `.gitignore` gerado

**Contexto**: desde 15/12 o `.gitignore` gerado ignora `*.backup`. Dois outros backups do upgrade ainda aparecem no `git status` dos projetos: `.backups/copilot-rules/` e `.github/prompts.bak-*`.

- [x] 1. Ignorar os dois no `.gitignore` gerado (e acrescentar nos projetos existentes pelo `--upgrade`) **(recomendado)**
- [ ] 2. Ignorar só `.backups/`
- [ ] 3. Não ignorar; o usuário decide em cada projeto

**Observações:**

---

## D5. Aviso de core atrasado no `--upgrade`

**Contexto**: o `make update-core --dry-run` já sabe comparar o core instalado com a tag fixada (`DiagnosticarCore`). A pergunta é se o `--upgrade` de um projeto também deve mostrar isso.

- [x] 1. Sim, só um aviso de uma linha no resumo, sem instalar **(recomendado)**
- [ ] 2. Sim, e oferecer instalar (pergunta interativa; nunca no `--ci`)
- [ ] 3. Não; o core é assunto do `make update-core`

**Observações:**

---

## D6. graphify no projeto gerado

**Contexto**: item do TODO de 16/12. Hoje o scaffold só ignora `graphify-out/` no `.gitignore` gerado. Em qualquer opção, a seção `## graphify` entra no `CLAUDE.md` gerado, graphify ausente só gera aviso, e o `--ci` não roda a extração.

**D6.a — Na criação do projeto:**

- [x] 1. Rodar a extração inicial (`graphify update .`, só AST, sem custo de API) **(recomendado)**
- [ ] 2. Só preparar (seção no `CLAUDE.md`) e orientar o comando no resumo final

**D6.b — No `--upgrade` de projetos existentes:**

- [x] 1. Acrescentar a seção `## graphify` no `CLAUDE.md`, sem rodar a extração **(recomendado)**
- [ ] 2. Acrescentar a seção e rodar a extração
- [ ] 3. Não mexer em projetos existentes

**Observações:** Adicionar ao TODO do projeto para executar a extração.

---

## D7. `.copilot-shared` contaminado

**Contexto**: o arquivo `~/Documentos/DevOps/.copilot-shared/rules/.copilot-rules.md` tem regras misturadas de vários projetos, com nomes de servidor e um IP (bug corrigido nos PRs #107 e #108). Três projetos ainda apontam para ele por symlink até passarem pelo `--upgrade`: `cmdb-platform`, `python-n8n-collector` e `enterprise-database-docker`.

- [x] 1. Arquivar a pasta inteira fora de `~/Documentos/DevOps` depois do upgrade dos 3 projetos **(recomendado)**
- [ ] 2. Apagar a pasta depois do upgrade dos 3 projetos
- [ ] 3. Manter como está

**Observações:**

---

## D8. Itens antigos do TODO

**Contexto**: itens de abril e maio de 2026 que ainda aparecem abertos e podem ter perdido o sentido.

| Item | O que é | Recomendação |
|---|---|---|
| IMP-45 | Engram MCP oficial como fallback do mini-Engram em Python | Descartar: a memória entre sessões foi para o vault (ADR-001/007) |
| IMP-65 P2 | Dashboard de métricas do session-start | Descartar: a sessão saiu do projeto (ADR-007) |
| IMP-65 P1 Gaps | 15 lacunas de "production hygiene" (88 h estimadas) | Mover para o backlog pós-release e revisar lá |
| IMP-47 | `make lint` real por toolchain em matriz no CI | Mover para o backlog pós-release |

- [x] 1. Seguir as recomendações da tabela **(recomendado)**
- [ ] 2. Descartar os quatro
- [ ] 3. Decidir item a item (marcar abaixo)
  - IMP-45: [ ] descartar · [ ] pós-release · [ ] manter na release
  - IMP-65 P2: [ ] descartar · [ ] pós-release · [ ] manter na release
  - IMP-65 P1 Gaps: [ ] descartar · [ ] pós-release · [ ] manter na release
  - IMP-47: [ ] descartar · [ ] pós-release · [ ] manter na release

**Observações:**

---

## Depois de responder

> ✅ Respondido em 16/12/2026; respostas levadas ao plano (seção 4) e ao `docs/TODO.md`.

As respostas vão para o plano (seção 4, coluna "Decisão") e para o `docs/TODO.md`. As fases 1 a 4 começam pela ordem da seção 5 do plano.
