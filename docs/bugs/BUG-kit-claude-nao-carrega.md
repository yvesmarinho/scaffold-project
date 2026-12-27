<!-- Criado em: 27/12/2026 13:56 -->
<!-- Modificado em: 27/12/2026 13:56 -->

# BUG: parte do kit `.claude/` não era carregada pelo Claude Code

- **Data**: 27/12/2026
- **Contexto**: análise do impacto das atualizações do Claude Code (até a 2.1.358) neste repositório.
- **Arquivos**: `.claude/skills/`, `.claude/agents/`, `.claude/commands/`, `.claude/settings.json`.
- **Gravidade**: média. O fluxo obrigatório do `CLAUDE.md` citava skills indisponíveis. Projetos gerados não são afetados: o scaffold não copia esses arquivos.
- **Status**: ✅ corrigido

## Sintomas e causas

| Item | Causa |
|---|---|
| 6 skills do fluxo (`grill-with-docs`, `to-prd`, `to-issues`, `tdd`, `diagnose`, `handoff`) ausentes da sessão | Arquivos soltos `.claude/skills/<nome>.md`; o formato é `.claude/skills/<nome>/SKILL.md` |
| 6 agentes ausentes da sessão | Sem cabeçalho YAML; `name` e `description` são obrigatórios |
| 14 comandos `speckit.*..md` sem efeito | Só o cabeçalho `agent:`, sem instruções; restos anteriores ao ADR-006 |
| Regra `Bash(gh api -X POST:*` ignorada | Sem o `)` final; o `claude doctor` a lista em "Invalid settings" |

Nada disso veio das versões novas do Claude Code.

## Correção

- Skills movidas para o formato de pasta, com `name` e `description`; conteúdo preservado.
- Cabeçalho acrescentado aos agentes; conteúdo preservado.
- Comandos removidos. As skills `speckit-*` continuam; os 5 `speckit.git.*` não têm skill equivalente, mas os comandos removidos também não executavam nada.
- Regra de permissão removida, e não corrigida: válida, ela liberaria qualquer POST na API do GitHub sem confirmação.

## Prevenção

`tests/test_kit_claude_carregavel.py` valida o formato de skills, agentes, comandos e regras de permissão.

## Referências

- <https://code.claude.com/docs/en/skills>
- <https://code.claude.com/docs/en/sub-agents>
