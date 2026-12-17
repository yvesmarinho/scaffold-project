<!-- Criado em: 16/12/2026 19:17 -->
<!-- Modificado em: 17/12/2026 09:07 -->

# Questionário: Fase 3 — upgrade idempotente

**Origem**: [docs/TODO.md](../TODO.md), Fase 3 do plano de conclusão (v2.0.0), item "Upgrade não idempotente". O diagnóstico de 16/12/2026 rodou três `--upgrade --ci` seguidos num projeto recém-gerado e comparou o hash de cada arquivo entre as rodadas.

**Como responder**: marque uma opção com `[x]` e, se quiser, complete "Observações". Também serve responder só com o número (ex.: "D1: opção 1"). Todas as questões bloqueiam o fechamento do item; a coluna "Bloqueia" diz qual parte.

**Já corrigido sem precisar de decisão (PR desta etapa)**:

- issue templates (`.github/ISSUE_TEMPLATE/*.md`) reescritos com backup novo a cada upgrade, mesmo sem mudança;
- `.git-hooks/pre-commit.secrets` regravado e reportado como `updated` a cada upgrade; na criação ele saía sem `+x`;
- a mensagem final contava só os `created` e dizia "já está atualizado" depois de reescrever arquivos.

**Ainda muda a cada upgrade, em regime estável**: `.copilot-rules.md` (e seu backup), `.scaffold-state.yaml` e `.specify/integrations/*.manifest.json`. **Só no 1º upgrade de um projeto novo**: `.gitignore` e `docs/PROFILE-GUIDE-core.md`.

| # | Tema | Bloqueia |
|---|---|---|
| D1 | Consolidação do `.copilot-rules` × `.copilot-rules-<projeto>.md` | Idempotência (o arquivo cresce a cada upgrade) |
| D2 | `updated_at` do `.scaffold-state.yaml` | Idempotência |
| D3 | `specify init --force` a cada upgrade | Idempotência |
| D4 | Padrões amplos que o upgrade põe no `.gitignore` | 1º upgrade = criação |
| D5 | `docs/PROFILE-GUIDE-core.md` só no upgrade | 1º upgrade = criação |

---

## D1. Consolidação do `.copilot-rules` × `.copilot-rules-<projeto>.md`

**Contexto**:

- O gerador cria dois arquivos: `.copilot-rules.md` (regras genéricas, cópia de `scaffold/templates/copilot/copilot-rules.md`) e `.copilot-rules-<projeto>.md` (regras do projeto). O template genérico diz: "Para regras específicas do projeto ativo, ver `.copilot-rules-[projeto].md`". O manifesto do `--dry-run` também lista os dois arquivos.
- No upgrade, o plugin do Copilot recria `.copilot-rules-<projeto>.md`. Logo depois, `consolidate_copilot_rules` (BUG-16) junta todos os `.copilot-rules*.md` num só, faz backup em `.backups/copilot-rules/` e **apaga** o arquivo do projeto.
- Resultado: a cada upgrade, o arquivo do projeto é recriado e consolidado de novo, e o `.copilot-rules.md` ganha mais uma linha `<!-- Consolidado de 2 arquivos: … -->` (4 linhas depois de 4 upgrades). O conteúdo do projeto também vai parar dentro do arquivo "genérico", que deixa de bater com o template e passa a aparecer como drift.
- A consolidação foi criada para variantes legadas (`.copilot-strict-rules.md`, `.copilot-strict-enforcement.md`, `copilot-instructions.md` na raiz…), mas o padrão `.copilot-rules-*.md` também pega o arquivo oficial do projeto.

**D1.a — Qual modelo vale?**

- [x] 1. Dois arquivos, como o template, o manifesto e o plugin já fazem: a consolidação passa a **ignorar** o `.copilot-rules-<nome-do-projeto>.md` oficial e só junta as variantes legadas. **(recomendado)**
- [ ] 2. Um arquivo só: o gerador e o plugin deixam de criar `.copilot-rules-<projeto>.md`, as regras do projeto vão para dentro do `.copilot-rules.md`, e o texto do template e o manifesto mudam.
- [ ] 3. Outra (descrever em Observações).

**D1.b — O que fazer com projetos já atualizados, cujo `.copilot-rules.md` já tem conteúdo consolidado e comentários repetidos?**

- [x] 1. Migração no upgrade: se o `.copilot-rules.md` tem o marcador `<!-- Consolidado de`, salvar backup, restaurar o arquivo genérico do template e deixar o plugin gerar o `.copilot-rules-<projeto>.md`. O conteúdo antigo fica no backup, com aviso no resumo do upgrade. **(recomendado com D1.a opção 1)**
- [ ] 2. Só limpar os comentários `<!-- Consolidado de … -->` repetidos, deixando um, e manter o conteúdo como está (para de crescer, mas continua misturado).
- [ ] 3. Nada automático: documentar a correção manual no MIGRATION-GUIDE.

**Observações:**

---

## D2. `updated_at` do `.scaffold-state.yaml`

**Contexto**:

- `write_scaffold_state` (`scripts/lib/project.py`) grava `updated_at` com a hora de **todo** upgrade, mesmo quando nada mudou. Assim, todo upgrade deixa um diff no git.
- O valor é gravado em UTC (`2026-12-16T22:13:57Z`), fora do padrão do projeto (ISO 8601 com offset de America/Sao_Paulo, ex.: `2026-12-16T19:13:57-03:00`).

**D2.a — Quando atualizar `updated_at`?**

- [x] 1. Só quando o upgrade mudou algo (algum item `created`/`updated`/`merged`); sem mudança, o arquivo fica intacto. **(recomendado)**
- [ ] 2. Sempre, como hoje ("último upgrade executado"), aceitando o diff.
- [ ] 3. Separar em dois campos: `updated_at` (última mudança) e `last_checked_at` (última execução). O segundo também gera diff.

**D2.b — Fuso do valor gravado:**

- [x] 1. Passar a gravar em America/Sao_Paulo com offset (`-03:00`); quem lê com `datetime.fromisoformat` continua funcionando. **(recomendado)**
- [ ] 2. Manter UTC (`Z`).

**Observações:**

---

## D3. `specify init --force` a cada upgrade

**Contexto**:

- Todo upgrade roda o instalador oficial do SpecKit (`specify init --force`) para a IA do projeto. É ele que atualiza templates, scripts e comandos do SpecKit, e ele preserva `.specify/memory` e `specs/`.
- O instalador regrava `.specify/integrations/<ia>.manifest.json` com um novo `installed_at`, mesmo quando a `version` (hoje `1.5.2.dev0`) e os hashes dos arquivos não mudaram. Esse é o único diff que ele deixa num upgrade estável.
- Os dois itens aparecem como `created` no resumo do upgrade.

- [x] 1. Depois do `specify init`, se o manifesto novo só difere do anterior no `installed_at`, restaurar o anterior e reportar o item como `skipped`. O instalador continua rodando sempre, então nenhuma atualização do SpecKit é perdida. **(recomendado)**
- [ ] 2. Só rodar o `specify init` quando a versão instalada do `specify` for diferente da `version` do manifesto, ou com `--force`.
- [ ] 3. Manter como está e aceitar o diff do `installed_at`.

**Observações:**

---

## D4. Padrões amplos que o upgrade acrescenta ao `.gitignore`

**Contexto**:

- O `.gitignore` gerado na criação já tem `.secrets/`, `secrets/`, `*.key`, `*.keystore`, `.env`, `.env.*` e `!.env.example`.
- No 1º upgrade, o merger de `.gitignore` (`GitignoreMerger.CRITICAL_PATTERNS`, `scripts/lib/file_merge.py`) acrescenta um bloco no topo com `.vault_pass`, `*secret*`, `*password*` e `*token*`, mais um carimbo de data. A criação não põe esses padrões, então criação e upgrade divergem.
- `*secret*`, `*password*` e `*token*` fazem o git ignorar **em silêncio** qualquer arquivo novo com essas palavras no nome. Neste repositório, eles ignorariam `scripts/secrets_scan.py`, `tests/test_secrets_scan.py`, `docs/bugs/BUG-sanitize-report-vaza-secrets.md` e os templates `secrets/*.tmpl`. Num projeto, ignorariam `src/auth/token_service.py`, `reset_password.py` etc. Os arquivos já versionados não são afetados.

- [x] 1. Tirar `*secret*`, `*password*` e `*token*` do merger. Manter os padrões precisos (`.vault_pass`, `*.pem`, `*.crt`) e colocá-los também no `.gitignore` da criação, para que criação e upgrade fiquem iguais. A proteção contra segredos continua no hook `pre-commit.secrets` e no `.secrets/`. **(recomendado)**
**ADICIONAR** vault
- [ ] 2. Manter os padrões amplos e colocá-los também na criação (iguais, mas com o risco de ignorar código legítimo).
- [ ] 3. Manter como está.

**D4.b — Só se escolher a opção 1: e os projetos que já receberam esses padrões?**

- [x] 1. A migração do upgrade remove `*secret*`, `*password*` e `*token*` do bloco "Auto-Added by Scaffold", e só desse bloco (padrões escritos pelo usuário em outras partes ficam). **(recomendado)**
- [ ] 2. Não mexer; documentar no MIGRATION-GUIDE.

**Observações:**

---

## D5. `docs/PROFILE-GUIDE-core.md` só existe depois do upgrade

**Contexto**:

- `templates.generate_profile_guide` é chamado pelo `--upgrade` e pelo `--compose`, mas não pela criação (`--new`). Então o 1º upgrade de todo projeto novo cria `docs/PROFILE-GUIDE-core.md`.

- [x] 1. Gerar o guia também na criação, para que criação e upgrade fiquem iguais. **(recomendado)**
- [ ] 2. Tirar o guia do upgrade e deixá-lo só no `--compose`.
- [ ] 3. Manter como está.

**Observações:**

---

## Depois de responder

> ✅ Respondido em 17/12/2026; respostas levadas a `docs/TODO.md` (Fase 3) e a `docs/bugs/BUG-upgrade-nao-idempotente.md`. Todas as opções recomendadas. A nota "ADICIONAR vault" da D4 foi esclarecida no chat: ignorar também as variantes comuns do arquivo de senha do Ansible Vault (`.vault_pass*`, `.vault_password*`, `vault_pass.txt`, `*.vault_pass`).
<!-- Ao concluir, trocar a linha acima por: > ✅ Respondido em DD/MM/AAAA; respostas levadas a <destino>. -->

As respostas vão para o `docs/TODO.md` (Fase 3) e para o bug doc `docs/bugs/BUG-upgrade-nao-idempotente.md`. A implementação segue o TDD. O critério de pronto é o teste `test_segundo_upgrade_diz_que_esta_atualizado`, hoje marcado `xfail` estrito, passar: o 2º upgrade não muda nenhum arquivo e diz "já está atualizado".
