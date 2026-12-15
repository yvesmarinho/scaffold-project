<!-- Criado em: 15/12/2026 15:18 -->
<!-- Modificado em: 15/12/2026 16:50 -->

# BUG: o `--upgrade` sobrescrevia o `.backup` e o original do usuário se perdia

- **Data**: 15/12/2026
- **Contexto**: validação do `--upgrade` em projetos gerados por versões antigas
  ([relatório](VALIDACAO-upgrade-projetos-antigos-2026-12-15.md), achado 3).
- **Arquivos**: `scripts/lib/backup.py` (novo), `json_merge.py` e os demais mergers, `project.py`,
  `scripts/validate_workspace_upgrade.py`.
- **Gravidade**: alta (P1).
- **Status**: ✅ corrigido

## Sintoma
Os arquivos `.vscode/*.json.backup`, `ISSUE_TEMPLATE/*.md.backup` e `.claude/settings.json.backup`
eram reescritos a cada `--upgrade`. Na 2ª rodada, o backup passava a guardar a versão mesclada pela 1ª, e o
arquivo original do usuário não estava mais em nenhum backup.

## Causa
- Cada merger gravava em `<nome>.backup` com `rename` ou `copy2`, sem olhar se já existia um backup.
- O `JSONMerger` e o `WorkspaceMerger` faziam backup e reescreviam o arquivo **sempre**, mesmo quando o
  merge não mudava nada.

## Correção
- `scripts/lib/backup.py` → `caminho_backup(arquivo)`:
  - devolve `<nome>.backup` se estiver livre ou já guardar o mesmo conteúdo;
  - senão, devolve `<nome>.<AAAAMMDD-HHMMSS>.backup` (America/Sao_Paulo), com `-N` se o nome já existir.
  - O nome continua casando com `*.backup`.
- Os 14 pontos que gravavam backup nos mergers e no `project.py` usam o helper.
- `JSONMerger` e `WorkspaceMerger`:
  - mesclam antes de tocar no disco;
  - sem mudança → `skipped`, sem backup e sem reescrever o arquivo;
  - JSON inválido → `error`, com o arquivo intacto.
- `_copy_file`: o `skipped` de um merger existente é a palavra final. Antes, ele caía na detecção de drift, e
  com `--force` o arquivo inteiro era sobrescrito em vez de mesclado.
- Validador `validate_workspace_upgrade.py`: o check "backups created" reprovava upgrade sem mudança. Passou a
  "backups valid": os backups que existirem precisam ser JSON válido.
- Testes em `tests/test_backup_nao_sobrescreve.py`. Ajustados `tests/test_json_merge.py` e
  `tests/test_scaffold_upgrade.py`, que exigiam backup mesmo sem mudança.

## Validação
Nas 11 cópias de teste, depois de 2 rodadas, nenhum arquivo original do usuário ficou sem cópia (no próprio
arquivo ou num backup).

## `.gitignore` dos projetos
Os backups apareciam no `git status` dos projetos gerados e entravam num `git add .`.
- `scaffold/templates/base/gitignore.tmpl` ganhou `*.backup` (projetos novos).
- `GitignoreMerger` acrescenta `*.backup` aos projetos existentes, **no fim** do `.gitignore`, numa seção
  própria, sem repetir o cabeçalho de segurança do topo. Idempotente.
- Testes em `tests/test_gitignore_backups.py`, incluindo `git check-ignore` no nome com carimbo.
- Nas 11 cópias, nenhum `.backup` no `git status` depois de 2 rodadas.

## Fora do escopo
Outros backups do upgrade não terminam em `.backup` e seguem visíveis no `git status`:
`.backups/copilot-rules/` (consolidação das regras do Copilot) e `.github/prompts.bak-*` (ADR-005).
Registrado no `docs/TODO.md`.
