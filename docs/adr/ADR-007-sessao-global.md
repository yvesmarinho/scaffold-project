<!-- Criado em: 08/12/2026 16:05 -->
<!-- Modificado em: 17/12/2026 12:40 -->

# ADR-007: Sessão é global — o scaffold não instala mais gerenciamento de sessão

- **Status**: Aceito
- **Data**: 2026-12-08
- **Decisores**: Yves Marinho (dono do projeto)
- **Substitui**: o mecanismo do [ADR-001](ADR-001-sessao-no-vault-obsidian.md), que previa rituais e scripts por projeto, e o item 2 do [ADR-005](ADR-005-copilot-somente-skills.md), que tratava os rituais de sessão como skills do Copilot

## Contexto

O gerenciamento de sessão já roda no nível global do Claude Code, pelo projeto
obsidian-claude-system:
- `ocs hook` mede o tempo;
- `ocs sessao contexto` injeta no início da sessão o security scan do workspace e as pendências de `docs/TODO.md`;
- `/close-session`, `/today` e `/close-day` gravam no vault `claude_memory`. No core v0.4.0 elas passaram
  a se chamar `/ocs-close-session`, `/ocs-today` e `/ocs-close-day`; há também `/ocs-start-session`,
  `/ocs-pause-session`, `/ocs-resume-session`, `/ocs-session-status`, `/ocs-backlog` e `/ocs-dashboard`.

Mesmo assim, o scaffold continuava instalando em cada projeto um ritual concorrente:
- `.claude/commands/session-*`;
- `scripts/session-manager.py` e `scripts/session-time-tracker.py`;
- 4 libs em `scripts/lib/`;
- skills e agente de sessão do Copilot;
- `.session-time/`.

Na prática:
- havia dois fechamentos, gravando no vault por MCPs diferentes, e duas medições de tempo;
- as cópias nos projetos divergiam, com até 9 versões do mesmo comando;
- nenhuma cópia recebia as correções, por exemplo a do PR #90.

## Decisão

1. O scaffold deixa de gerar:
   - comandos `.claude/commands/session-*`;
   - os scripts `session-manager.py` e `session-time-tracker.py`;
   - as libs `session_context`, `session_security`, `git_session` e `session_workflow`;
   - as skills `session-start`, `session-end` e `session-start-first`;
   - o agente `session-manager.agent.md`;
   - a pasta `.session-time/`.

   Os templates correspondentes saem do repositório. `copy_session_scripts` sai; `copy_session_libs` vira `copy_support_libs`, que copia só `__init__`, `memory`, `git_validators` e `sanitize`.
2. O `--upgrade` chama `legacy_migrations.remove_legacy_session_files`, que remove esses arquivos de projetos antigos, inclusive os nomes com ponto simples ou duplo, os scripts de versões antigas do scaffold (`session-validate`, `session-search`, `session-index`, `session-chat` e `lib/session_docs`), os prompts `session-*.prompt.md` e `.claude/commands-removed-backup/`. Pastas de dados ignoradas pelo git (`.session-index/` e `.session-docs/`) e guias em `docs/` não são tocados. A remoção:
   - pode rodar mais de uma vez sem efeito extra;
   - remove o symlink sem tocar no alvo;
   - não age quando a pasta aponta para fora do projeto: o item fica `skipped` e o arquivo é removido à mão;
   - em caso de falha, registra o item como `error` e segue com o resto.
3. **Ficam** `docs/SESSIONS/` e `.session-time/history.csv`, que são registro do projeto e não mecanismo. O `.gitignore` gerado continua ignorando `.session-time/`, para que o histórico local não entre em commit.
4. O Copilot também perde os rituais. As regras do Copilot passam a dizer que a sessão é gerenciada fora do projeto.
5. `validate_workspace_upgrade.py` troca as validações BUG-11 e BUG-17, que exigiam os scripts, por `validate_sessao_global`, que exige que eles não existam.

## Consequências

### Positivas
- Uma fonte da verdade para a sessão, e uma correção vale para todos os projetos.
- Menos código distribuído: os templates de sessão somavam cerca de 2.000 linhas, sem contar os testes.

### Negativas
- Quem usa só o Copilot fica sem ritual de sessão no projeto.
- Projetos já gerados só ficam limpos depois de um `--upgrade` ou da limpeza em lote, que é a etapa 2 do plano no obsidian-claude-system.

## Alternativas consideradas
1. **Manter os arquivos e só parar de atualizar**: as duas superfícies continuam concorrendo. Descartada.
2. **Apagar também `docs/SESSIONS/` e `history.csv`**: perde histórico. Descartada pelo usuário em 08/12/2026.
