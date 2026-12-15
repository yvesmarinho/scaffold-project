<!-- Criado em: 15/12/2026 15:18 -->
<!-- Modificado em: 15/12/2026 15:18 -->

# BUG: o `--upgrade` inseria um bloco vazio "Auto-Added" em todo README, a cada rodada

- **Data**: 15/12/2026
- **Contexto**: validação do `--upgrade` em projetos gerados por versões antigas
  ([relatório](VALIDACAO-upgrade-projetos-antigos-2026-12-15.md), achado 2).
- **Arquivos**: `scripts/lib/file_merge.py` (`ReadmeMerger`), `scripts/lib/legacy_migrations.py`.
- **Gravidade**: alta (P1).
- **Status**: ✅ corrigido

## Sintoma
Cada `--upgrade` acrescentava a todo `README.md` do projeto o bloco abaixo, sem nada dentro:

```markdown
---

<!-- Enterprise Template Sections (Auto-Added) -->

---

<!-- Original Sections Below -->
```

Ele aparecia na raiz, em `docs/*/`, `.secrets/`, `logs/`, `tmp/` e `.memory/`, com de 10 a 24 blocos por
projeto. O log dizia "Added 5 essential sections", sem ter acrescentado nenhuma.

## Causa
O `ReadmeMerger` procura 5 seções em inglês ("Project Status", "Stack", "Features", "Installation",
"Usage"). Nenhum template de README as tem: os títulos são em pt-BR, com emoji. As seções "ausentes" nunca
eram encontradas no template, mas o merger escrevia o bloco assim mesmo. Como elas continuavam ausentes, o
bloco voltava na rodada seguinte.

## Correção
- `ReadmeMerger`: sem seção para acrescentar → `skipped`, e o arquivo não é tocado. A mensagem conta só as
  seções acrescentadas. O marcador passou a "Scaffold Template Sections".
- `legacy_migrations.remove_empty_readme_blocks` (chamada no `--upgrade`):
  - remove os blocos vazios já gravados, com o nome antigo ou o novo;
  - preserva blocos com conteúdo;
  - ignora `.git`, `node_modules` e `.venv`;
  - falha de escrita vira `error` e o lote continua.
- Testes em `tests/test_readme_merge_sem_bloco_vazio.py`.

## Validação
Nas 11 cópias de teste, nenhum README ficou com bloco depois de 2 rodadas. Uma cópia que já tinha o bloco
ficou limpa.
