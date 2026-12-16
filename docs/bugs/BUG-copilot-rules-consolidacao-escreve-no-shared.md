<!-- Criado em: 16/12/2026 10:04 -->
<!-- Modificado em: 16/12/2026 12:47 -->

# BUG: a consolidação do `--upgrade` gravava no `.copilot-shared` e misturava regras de vários projetos

- **Data**: 16/12/2026
- **Contexto**: análise da decisão 6 do [ADR-003](../adr/ADR-003-separacao-templates-distribuicao.md) (o `.copilot-shared` externo vira conteúdo versionado), que tinha ficado pela metade.
- **Arquivos**: `scripts/lib/copilot_rules_consolidate.py`, `scripts/lib/legacy_migrations.py`, `scripts/lib/flows/upgrade.py`, `scripts/lib/ai/plugins/copilot.py`, `scripts/lib/flows/dry_run.py`, `scaffold/templates/copilot/copilot-rules.md`, `scaffold/profiles/devops-programming.yaml`.
- **Gravidade**: alta (P1). Expõe dados de infraestrutura de um projeto nas regras de outros.
- **Status**: ✅ corrigido

## Sintoma

- O `.copilot-rules.md` gerado dependia da máquina:
  - onde existia `~/Documentos/DevOps/.copilot-shared/rules/.copilot-rules.md`, era um **symlink** para esse arquivo externo;
  - nas outras máquinas (e no tarball do `--publish`), era a cópia de `scaffold/templates/copilot/copilot-rules.md`.
- Os dois conteúdos divergiam:
  - o arquivo externo tinha 723 linhas, cabeçalho "Copilot Rules — test-workspace-fix" e o comentário "Consolidado de 4 arquivos";
  - as seções genéricas eram antigas (sessão em `docs/SESSIONS/`);
  - havia seções específicas de outros projetos: Ansible, SSH/SPA, servidores de produção, regras de deploy, backup de banco e observabilidade;
  - também havia nomes de servidor e um IP.

## Causa

1. `links.setup_symlinks` (chamado pelo plugin Copilot na criação e no upgrade) ligava `.copilot-rules.md` ao arquivo externo. A cópia do template vinha depois e era pulada porque o destino já existia.
2. No `--upgrade`, `consolidate_copilot_rules`:
   - descartava os symlinks na detecção (correção do BUG-16), mas ainda incluía `.copilot-rules.md` como base do merge, porque `exists()` segue o link;
   - gravava o resultado com `write_text`, que segue o symlink.
   - Com dois ou mais arquivos de regras não-symlink na raiz (por exemplo `.copilot-rules-<projeto>.md` e `.copilot-strict-rules.md`), as regras específicas do projeto iam parar no arquivo compartilhado e passavam a valer para todos os projetos ligados a ele.

## Correção

- **Criação e upgrade**: o plugin Copilot não cria mais o symlink. `.copilot-rules.md` é sempre a cópia do template versionado (`project.copy_copilot_instructions`).
- **Migração** `legacy_migrations.detach_shared_copilot_rules`, chamada pelo `--upgrade` antes dos plugins:
  - troca o symlink pela cópia do template;
  - guarda o conteúdo apontado em `.copilot-rules.md.backup` (`caminho_backup`, sem apagar backup anterior diferente) **só quando o alvo fica dentro do projeto**. Revisão de 16/12/2026: com o alvo externo, o backup só copiava o arquivo contaminado (nomes de servidor e IP de outros projetos) para mais um lugar, e o conteúdo continua no alvo, que não é alterado;
  - não altera o arquivo externo;
  - symlink quebrado vira cópia sem backup;
  - arquivo comum, mesmo editado, não é tocado;
  - qualquer falha deixa o symlink no lugar e vira item `error`.
- **Trava na consolidação**: se `.copilot-rules.md` for symlink, a consolidação não roda e não grava nada.
- O template deixou de dizer "compartilhado via `.copilot-shared/`". O descritor `devops-programming` deixou de apontar para o `.copilot-shared`. O `--dry-run` mostra a cópia, e não mais o symlink.

## Testes

`tests/test_copilot_rules_sem_shared.py` tem 14 testes, escritos antes da correção e vistos falhando:

- **criação e upgrade**: nunca geram symlink, mesmo com o `.copilot-shared` presente;
- **migração**: sem symlink não faz nada; o symlink vira cópia com backup; o arquivo externo não muda; symlink quebrado; idempotência; template ausente; falha de I/O;
- **consolidação**: com symlink, não grava no alvo e não apaga os arquivos do projeto.

## Pendências

- ~~Limpeza do resto do `.copilot-shared` no gerador (fatia B)~~: ✅ 16/12/2026, ver `docs/TODO.md` e o ADR-003.
- **Fora do repositório (decisão do usuário)**:
  - o arquivo `~/Documentos/DevOps/.copilot-shared/rules/.copilot-rules.md` continua com as regras misturadas de vários projetos, com dados de infraestrutura;
  - os projetos já gerados só deixam de apontar para ele quando passarem pelo `--upgrade`.
