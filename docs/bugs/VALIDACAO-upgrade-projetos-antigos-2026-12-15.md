<!-- Criado em: 15/12/2026 15:18 -->
<!-- Modificado em: 17/12/2026 12:12 -->

# Validação: `--upgrade` em projetos gerados por versões antigas do scaffold

- **Data**: 15/12/2026
- **Pergunta**: o scaffold está pronto para atualizar projetos gerados por versões antigas?
- **Veredito**: **parcialmente**. Os 3 achados mais graves foram corrigidos na mesma data; os 4 restantes
  estão no `docs/TODO.md`.

## Como foi testado
- 7 projetos gerados por 5 versões antigas do scaffold (`v1.7.1` de 21/05, `2db2db9`, `5b44d55`, `05482b1` e
  `ff15ac5`), Python e TypeScript, via `git worktree`.
- Cópias de 4 projetos reais: `speckup-sync`, `personal-finance`, `game-arrow-puzzle-web` e
  `enterprise-consultor-ai`. Sem `.secrets/`, `.env*`, `.venv` e `node_modules`; os originais não foram
  tocados.
- `HOME`, `GIT_CONFIG_GLOBAL` e `SCAFFOLD_LOGS_DIR` isolados; `scaffold.py --upgrade --ci --json`.

## O que já funcionava
- Saída 0 e 0 erros em todos.
- Sessão local antiga removida (ADR-007) e branch `dev` criada.
- black/flake8/isort trocados por ruff no `.vscode` e no workspace.
- Constituição do SpecKit preenchida quando estava só com placeholders.

## Achados

| # | Gravidade | Achado | Status |
|---|---|---|---|
| 1 | Segurança | `sanitize.py` com vazamento de secrets não era atualizado sem `--force` | ✅ [corrigido](BUG-upgrade-nao-propaga-fix-sanitize.md) |
| 2 | Alta | Bloco vazio "Auto-Added" em todo README, acumulando a cada rodada | ✅ [corrigido](BUG-upgrade-readme-bloco-vazio.md) |
| 3 | Alta | `*.backup` sobrescrito a cada rodada; o original do usuário se perdia | ✅ [corrigido](BUG-upgrade-backup-sobrescrito.md) |
| 4 | Média | SpecKit Copilot em modo legado nos projetos da época da `v1.7.1`; cada upgrade recria `.github/prompts/` e cria mais um `prompts.bak-*` | ✅ corrigido em 17/12/2026: `specify` com `--skills` e agents `speckit.*` órfãos arquivados em `.github/agents.bak-*` |
| 5 | Baixa | Regras do Copilot reconsolidadas a cada rodada; o comentário "Consolidado de 2 arquivos" acumula | ✅ corrigido em 17/12/2026 (D1, [BUG](BUG-upgrade-nao-idempotente.md)) |
| 6 | Baixa | No `--json`, o aviso de divergência de paths sai antes do JSON (saída inválida) | ✅ corrigido em 16/12/2026 |
| 7 | Baixa | `validate_workspace_upgrade.py` reprova projetos TypeScript (exige `python.*` no `settings.json`) e projetos novos (2 arquivos de regras) | ✅ corrigido em 17/12/2026: a chave exigida depende da linguagem do state, e os dois arquivos de regras são aceitos |

### Detalhes dos achados abertos
4. O `specify init --force --integration copilot` mantém o modo legado (agentes e prompts `speckit.*`) quando o
   projeto já o tem registrado. Com `--integration-options="--skills"`, ele passa a instalar skills, mas deixa
   os prompts e os agentes antigos no projeto; eles precisam ser removidos à parte.
5. Projetos novos têm `.copilot-rules.md` e `.copilot-rules-<nome>.md`. A consolidação roda a cada upgrade e
   gera backup novo em `.backups/copilot-rules/`.
6. Acontece quando o projeto mudou de pasta desde a geração.
7. Falsos positivos do validador; o upgrade em si está correto.

## Depois das correções (2 rodadas em cada cópia)
- 0 erros em todos; drift caiu de 5–17 para 1–10 arquivos por projeto.
- Nenhum README com bloco "Auto-Added".
- `sanitize.py` corrigido em 10 de 11. A exceção é o `personal-finance`, que editou o arquivo no próprio
  repositório e por isso continua drift.
- Nenhum original do usuário perdido.

## Também observado
- `scaffold_version` fica sempre `1.0.0` no `.scaffold-state.yaml`.
- Projetos antigos mantêm 2 a 4 arquivos com o nome antigo "Enterprise Scaffold".
- A flag `--upgrade` está obsoleta em favor do subcomando `upgrade` (DeprecationWarning).

## Reteste de 17/12/2026 (fase 3 concluída)

- Mesmo método: cópias de `speckup-sync`, `personal-finance`, `game-arrow-puzzle-web` e
  `enterprise-consultor-ai` (sem `.secrets/`, `.env*`, `.venv` e `node_modules`), `HOME` isolado, dois
  `--upgrade --ci --json` em cada uma e o hash de todos os arquivos (fora `.git/`) entre as rodadas.
- **Resultado: a 2ª rodada termina com 0 mudanças nos 4 projetos**, com 0 erros. O drift restante (1 a 10
  arquivos) é de arquivos editados pelo dono, que o upgrade preserva.
- `speckup-sync` (achado 4): os agents `speckit.*` foram copiados pelo próprio scaffold antigo, sem manifesto
  do `specify`. Com `--skills`, o `specify` instala as skills, e os 8 agents que duplicam uma skill foram para
  `.github/agents.bak-*`. O `speckit.taskstoissues.agent.md` fica, porque não tem skill equivalente.
- Backups do upgrade (`.backups/`, `.github/prompts.bak-*`, `.github/agents.bak-*`) não aparecem no
  `git status` (D4 do plano).
- `scaffold_version` passa a ser o `SCAFFOLD_VERSION`.
