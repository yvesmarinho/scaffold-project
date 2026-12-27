<!-- Criado em: 27/12/2026 15:43 -->
<!-- Modificado em: 27/12/2026 15:43 -->

# BUG: o `--upgrade` com drift sugeria comandos que não funcionam

- **Data**: 27/12/2026
- **Contexto**: validação do pacote v2.0.0 com um projeto criado na v1.7.1.
- **Arquivo**: `scripts/lib/flows/upgrade.py`
- **Gravidade**: média. Todo projeto vindo da v1.7.1 vê a mensagem na primeira atualização.
- **Status**: ✅ mensagens corrigidas; drift do `mcp-questions.yaml` em aberto no `docs/TODO.md`

## Sintoma

Com drift, o upgrade oferecia 4 opções. Três falhavam:

| Sugestão | Resultado |
|---|---|
| `--check-templates` | código 2: templates SpecKit são do instalador oficial |
| `--diff-template .github/agents/debug.agent.md` | código 1: template não encontrado |
| `--merge-template .github/agents/debug.agent.md` | código 2: template não encontrado |

O `--force` repetia as mesmas sugestões e não resolvia o drift do `mcp-questions.yaml`.

## Causa

O ADR-006 passou os templates SpecKit para o instalador oficial, mas as mensagens do upgrade não foram atualizadas. Já o `mcp-questions.yaml` é copiado por `setup_project_docs`, que não recebe o `--force`.

## Correção

As mensagens citam só o que funciona: `--upgrade --force` em uma branch, com revisão pelo `git diff`, ou atualização à mão. A nota avisa que o `mcp-questions.yaml` não é sobrescrito.

## Prevenção

`tests/test_flow_upgrade_ramos.py` falha se uma mensagem de drift voltar a sugerir os comandos obsoletos.
