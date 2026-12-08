<!-- Criado em: 01/12/2026 16:18 -->
<!-- Modificado em: 01/12/2026 16:18 -->

# BUG — `/session-start` acusa MCP ausente após aposentadoria do `obsidian-rest`

Decisão registrada em `docs/adr/ADR-008-mcp-obsidian-ponte-stdio.md`.

## Sintoma

Depois de 01/12/2026, com o `obsidian-rest` removido das configs do Claude Code e do
Claude Desktop, `python scripts/session-manager.py --json start` devolve `mcp.ok == false`
e `missing_servers == ["obsidian-rest"]` em projetos cujo `.vscode/mcp.json` foi
atualizado para o novo servidor `obsidian`. Os rituais mandavam o agente usar
`obsidian_get_file_contents`/`obsidian_append_content`/`obsidian_patch_content`, tools
que não existem mais na sessão.

## Causa raiz

O nome do servidor estava fixo no scaffold:

- `scaffold/templates/runtime/scripts/lib/session_context.py`: `VAULT_MCP_SERVER = "obsidian-rest"`
  (e, por consequência, `REQUIRED_MCP_SERVERS`);
- `scripts/lib/vscode.py`: `_ALL_MCP_SERVERS["obsidian-rest"]` (`uvx mcp-obsidian`) e as
  listas `_MCP_BY_DOMAIN`;
- rituais, regras do Copilot e templates base citando o servidor e as tools antigas.

## Correção

- `VAULT_MCP_SERVER = "obsidian"`; mensagem de status do `session-manager.py` e docstring
  do `session_workflow.py` atualizadas.
- `vscode.py`: servidor `obsidian` com `uv run --quiet --script ${userHome}/.claude/mcp/mcp_obsidian_bridge.py`
  e env `OBSIDIAN_API_KEY`, `OBSIDIAN_HOST`, `OBSIDIAN_CA_CERT` só via `${env:...}`;
  `OBSIDIAN_PROTOCOL` e `OBSIDIAN_PORT` saem. Listas por domínio atualizadas.
- Rituais (templates e `.claude/commands/`) e regras do Copilot com
  `mcp__obsidian__vault_read`/`vault_list`/`vault_append`/`vault_patch`/`vault_write`,
  orientando `createTargetIfMissing: true` no frontmatter `updated_at` e a não usar
  `within` em listas separadas por linha em branco.
- `.vscode/mcp.json` do próprio repositório regenerado.

## Testes (TDD)

Ajustados antes do código e confirmados em vermelho (17 falhas):

- `tests/test_vscode_obsidian_mcp.py`: `obsidian` em todos os domínios, `obsidian-rest`
  ausente, comando `uv` com a ponte, env só com as três chaves via `${env:...}`, sem
  `OBSIDIAN_PROTOCOL`;
- `tests/test_session_manager_workflow.py`: `REQUIRED_MCP_SERVERS` e `vault.mcp_server`;
- `tests/test_scaffold_new.py`: `mcp.json` gerado com `obsidian` e sem `obsidian-rest`;
- snapshot `tests/snapshots/copilot_instructions__programming__python.md`.

## Pendente

Projetos já gerados continuam com `obsidian-rest`: regenerar ou ajustar à mão, com
confirmação do usuário.
