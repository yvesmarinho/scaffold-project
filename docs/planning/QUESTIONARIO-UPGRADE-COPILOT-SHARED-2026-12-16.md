<!-- Criado em: 16/12/2026 14:02 -->
<!-- Modificado em: 16/12/2026 14:24 -->

# Questionário — upgrade dos 3 projetos do `.copilot-shared` (16/12/2026)

> ✅ Respondido em 16/12/2026: **D1, D2 e D3 fora do escopo** — o usuário fará o upgrade dos 3 projetos pessoalmente; o foco fica no scaffold-project. D4: opção 1 (corrigir já, recusando a combinação), em 16/12/2026.

Origem: fase 6, passo 1, do `PLANO-ACAO-CONCLUSAO-2026-12-16.md`. Bug encontrado no caminho:
`docs/bugs/BUG-upgrade-ignora-dry-run.md`.

| # | Tema | Bloqueia |
|---|------|----------|
| D1 | O que fazer com o upgrade já aplicado no `cmdb-platform` | commit no cmdb-platform |
| D2 | Divergência de path no `python-n8n-collector` | upgrade do n8n-collector |
| D3 | `enterprise-database-docker` sem `.scaffold-state.yaml` | upgrade do database-docker |
| D4 | Corrigir o bug do `--dry-run` antes de continuar | D2 e D3 |

## D1 — `cmdb-platform`: upgrade aplicado sem querer

**Contexto:** o `--upgrade --dry-run` aplicou o upgrade de verdade (bug). O projeto estava na
branch `fix-bug046-port-type-speed-lookup`, sem alterações rastreadas pendentes. Agora há 52
arquivos rastreados alterados (+738/−3994), 19 deles removidos pelas migrações legadas (scripts
`session-*`, `scripts/lib/session_*.py`, `.copilot-rules-cmdb-platform.md`, prompts de domínio
viraram skills). O `.copilot-rules.md` virou arquivo: template mais as regras do cmdb,
consolidadas. Backups ficaram em `.backups/copilot-rules/` (template e as regras do cmdb; nenhuma
cópia do arquivo contaminado) e em `.github/prompts.bak-20261216-140131/`. O `.copilot-shared` não
foi alterado. `.backups/` não está no `.gitignore` do projeto.

- [ ] 1. **(recomendado)** Manter o upgrade e levá-lo para uma branch própria
  (`chore-upgrade-scaffold`), separada da `fix-bug046`; revisar o diff e fazer commit/PR
- [ ] 2. Manter na branch atual `fix-bug046-…`
- [ ] 3. Desfazer tudo (`git restore .` + remover os não versionados criados às 14:01) e rodar
  de novo depois da correção do D4

**D1.a — backups** (`.backups/`, `.github/prompts.bak-*`):
- [ ] 1. **(recomendado)** Não versionar: apagar depois de revisar o diff
- [ ] 2. Versionar junto com o upgrade

**Observações:**

## D2 — `python-n8n-collector`: path salvo diferente

**Contexto:** o `.scaffold-state.yaml` guarda `~/Documentos/DevOps/Vya-Jobs/` (o projeto foi
movido para `Projetos/`). O upgrade pergunta o que fazer e, fora de um terminal interativo, quebra
com `EOFError`. Com `--ci`, ele atualiza o path sozinho e segue.

- [ ] 1. **(recomendado)** Rodar `--upgrade --ci` (atualiza o path para `Projetos/`), numa branch nova do projeto
- [ ] 2. Você roda no seu terminal e escolhe a opção 1 no prompt
- [ ] 3. Não fazer upgrade agora

**Observações:**

## D3 — `enterprise-database-docker`: sem `.scaffold-state.yaml`

**Contexto:** sem o state, o `--upgrade` recusa. O `--adopt` detecta linguagem e domínio, cria
o state e delega ao upgrade, que roda a migração do `.copilot-rules.md`. Ele não sobrescreve os
arquivos existentes, mas cria os ausentes e roda as migrações legadas, como no cmdb.

- [ ] 1. **(recomendado)** `--adopt --ci`, numa branch nova do projeto
- [ ] 2. Só trocar o symlink à mão: copiar o template para `.copilot-rules.md`, sem adotar
- [ ] 3. Não mexer agora

**Observações:**

## D4 — bug do `--dry-run` no upgrade

**Contexto:** `docs/bugs/BUG-upgrade-ignora-dry-run.md`. Sem a correção, não há como pré-visualizar
o D2 e o D3.

- [ ] 1. **(recomendado)** Corrigir já no scaffold-project (teste vermelho → `--upgrade/--adopt
  --dry-run` recusado com erro claro), PR e merge; depois seguir D2 e D3
- [ ] 2. Seguir D2 e D3 sem pré-visualização (trabalho em branch nova; dá para desfazer com git) e
  corrigir o bug depois, na fase 3
- [ ] 3. Simulação completa do upgrade (listar o que criaria/migraria/removeria): mais trabalho

**Observações:**

## Depois de responder

Responda aqui (`[x]`) ou no chat (ex.: "D1: 1, D1.a: 1, D2: 1, D3: 1, D4: 1"). As decisões vão para
`docs/TODO.md` (seção "Plano de conclusão — v2.0.0", fase 6) e para o relatório do bug.
