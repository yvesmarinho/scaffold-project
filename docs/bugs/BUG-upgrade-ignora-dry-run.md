<!-- Criado em: 16/12/2026 14:02 -->
<!-- Modificado em: 16/12/2026 14:24 -->

# BUG — `--upgrade --dry-run` aplica o upgrade de verdade

**Status:** corrigido em 16/12/2026 · **Severidade:** alta (altera o projeto quando o usuário pediu só uma simulação)

## Sintoma

`scaffold.py --upgrade --dry-run --target-dir <projeto>` (ou `upgrade --dry-run`) mostra "N criado(s)" e grava
no projeto. Em 16/12/2026 14:01, no `cmdb-platform`, o comando alterou 52 arquivos
rastreados (19 removidos pelas migrações legadas), criou `.backups/` e
`.github/prompts.bak-*` e trocou o symlink `.copilot-rules.md` pela cópia do template.

## Causa

Em `scripts/scaffold.py`, `main()` despacha o `--upgrade` **antes**
de olhar o `--dry-run`, e `flow_upgrade` (`scripts/lib/flows/upgrade.py`) não lê
`args.dry_run`. O `--dry-run` só funciona no fluxo de projeto novo (`flow_dry_run`) e no `--adopt`, que tem simulação própria desde 15/07.
Nada avisa que a flag foi ignorada.

## Impacto

- Quem usa `--dry-run` para conferir o upgrade antes acaba aplicando o upgrade sem querer.
- O `docs/guides/MIGRATION-GUIDE.md` recomendava o comando ("Simular upgrade sem gravar").
- As mudanças podem ser desfeitas com git (`git restore` + remoção dos não versionados),
  mas só se o projeto não tinha alterações pendentes.

## Correção (16/12/2026)

- `flow_upgrade` (`scripts/lib/flows/upgrade.py`) recusa `dry_run` logo no início, antes de ler o
  state ou gravar qualquer coisa: saída 2 e mensagem dizendo que nada foi alterado e como conferir o
  upgrade (branch nova + `git diff`); com `--json`, o erro sai em JSON. A recusa fica no flow, não só
  no `main()`, para valer também em chamadas diretas.
- `--adopt --dry-run` não mudou: já simula e sai antes de delegar ao upgrade.
- MIGRATION-GUIDE: a receita "Simular upgrade sem gravar" virou "conferir numa branch nova".
- Testes: `tests/test_upgrade_dry_run.py` (subcomando, flag legada, sem `--ci`, `--json`, chamada
  direta ao flow e o upgrade sem `--dry-run` continua aplicando). Vermelhos antes da correção.
- Pendente (TODO, fase 3): simulação real do upgrade, para o `--dry-run` voltar a ser aceito.
