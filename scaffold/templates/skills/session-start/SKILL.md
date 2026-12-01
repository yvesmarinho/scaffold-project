---
name: session-start
description: "Ritual de início de sessão recorrente. Execute no começo de cada sessão de trabalho."
---

<!-- Modificado em: 01/12/2026 16:17 — MCP do vault passa a ser o obsidian (ponte stdio, ADR-007) -->

# 🚀 Session Start — Ritual de Início de Sessão

> Use este ritual no início de cada sessão recorrente.
> Os registros de sessão **não ficam no repositório**: vivem no vault Obsidian
> `claude_memory` e são lidos/gravados **somente** via MCP `obsidian` (tools `mcp__obsidian__vault_*`).

## Execução

1. Rode os passos determinísticos (MCP, segurança, git, TODO):

```bash
python scripts/session-manager.py --json start
```

2. Interprete o retorno:
   - `mcp.ok == true` → `memory`, `sequential-thinking` e `obsidian` configurados
   - `security.clean == true` → sem arquivos sensíveis fora de `.secrets/`
   - `context.pending_todos` → prioridades imediatas de `docs/TODO.md`
   - `vault.project_note` / `vault.sessions_dir` / `vault.session_note` → caminhos no vault

3. Se `security.clean == false`, pare e reporte.

4. Recupere o contexto da última sessão **via MCP `obsidian`**:
   - `mcp__obsidian__vault_read` em `vault.project_note` (decisões e pendências duráveis);
     em notas longas, use `mcp__obsidian__vault_get_document_map` e leia só a seção
     necessária (`targetType: heading`, `target: [...]`)
   - `mcp__obsidian__vault_list` em `vault.sessions_dir` → leia a nota mais recente
     anterior a hoje com `mcp__obsidian__vault_read`
   - Se a pasta não existir, é a primeira sessão registrada no vault — siga em frente.

5. Se o MCP `obsidian` não responder, **não** crie arquivos de sessão no projeto:
   reporte ao usuário e confira `OBSIDIAN_API_KEY`/`OBSIDIAN_HOST`/`OBSIDIAN_CA_CERT` no ambiente, a ponte
   `~/.claude/mcp/mcp_obsidian_bridge.py` e o plugin *Local REST API* ativo no Obsidian.

6. Depois do resumo, peça ao usuário apenas:
   - modo da sessão: `PROGRAMMING | INFRASTRUCTURE | ANALYSIS`
   - objetivo da sessão em 1 frase

## Referências

- Status rápido: `python scripts/session-manager.py --json status`
- Recuperação isolada: `python scripts/session-manager.py --json recover`
- Encerramento: `/session-end`
