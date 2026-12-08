<!-- Criado em: 01/12/2026 16:18 -->
<!-- Modificado em: 08/12/2026 17:09 -->

# ADR-008 — MCP do vault passa de `obsidian-rest` para `obsidian` (ponte stdio)

**Status**: Aceito
**Data**: 01/12/2026
**Substitui**: o item 3 e as consequências sobre `obsidian_patch_content` da [ADR-001](ADR-001-sessao-no-vault-obsidian.md)

> **Nota (08/12/2026):** criada como ADR-007 e renumerada para ADR-008 ao entrar depois da
> [ADR-007](ADR-007-sessao-global.md) (sessão global). Com a ADR-007 os rituais de sessão saíram
> do projeto; o item 3 abaixo vale só como histórico. Continuam valendo o `.vscode/mcp.json`
> gerado e os textos de regras que citam o MCP `obsidian`.

## Contexto

A ADR-001 levou os registros de sessão para o vault Obsidian `claude_memory`, acessado
pelo servidor MCP `obsidian-rest` (`uvx mcp-obsidian`). Esse servidor tinha problemas:

- `obsidian_patch_content` falhava com erro 40084, e a saída era usar append com seção datada;
- dependia de `mcp==1.1.0` fixado e do protocolo e da porta passados no `mcp.json`;
- não verificava o TLS do plugin *Local REST API*.

Em 01/12/2026 o usuário aposentou o `obsidian-rest` nas configs do Claude Code e do Claude
Desktop. O vault passou para o MCP `obsidian`: uma ponte stdio própria em
`~/.claude/mcp/mcp_obsidian_bridge.py` que repassa as chamadas ao MCP nativo do plugin
(`/mcp/`), com TLS verificado pela CA do plugin. As tools são `mcp__obsidian__vault_*`.
O scaffold continuava exigindo `obsidian-rest`, então o `/session-start` dos projetos
acusava MCP ausente.

## Decisão

1. `VAULT_MCP_SERVER = "obsidian"`; `REQUIRED_MCP_SERVERS` exige `memory`,
   `sequential-thinking` e `obsidian`.
2. O `.vscode/mcp.json` gerado (todos os domínios) declara o servidor `obsidian`:
   `command: uv`, `args: ["run", "--quiet", "--script", "${userHome}/.claude/mcp/mcp_obsidian_bridge.py"]`,
   env `OBSIDIAN_API_KEY`, `OBSIDIAN_HOST` e `OBSIDIAN_CA_CERT` **somente** via `${env:...}`.
   `OBSIDIAN_PROTOCOL` sai (a ponte usa sempre HTTPS). `OBSIDIAN_PORT` não é declarado:
   a ponte usa 27124 por padrão e lê a variável do ambiente, se existir.
3. Os rituais (`session-start`, `session-start-first`, `session-end`, `session-manager`)
   e as regras do Copilot passam a citar `mcp__obsidian__vault_read`, `vault_list`,
   `vault_append`, `vault_patch` e `vault_write`.
4. Com o patch funcionando, os fatos duráveis voltam a ser editados pontualmente com
   `vault_patch`; o frontmatter `updated_at` usa `createTargetIfMissing: true`.

## Alternativas consideradas

- **Manter os dois servidores em paralelo**: rejeitada; o `obsidian-rest` já não existe
  nas configs do usuário e duas fontes de acesso ao vault confundem os rituais.
- **Caminho absoluto da ponte no `mcp.json`**: rejeitada; expõe o usuário da máquina no
  repositório. `${userHome}` é resolvido pelo VS Code.

## Consequências

- (+) Patch por heading e frontmatter funciona; some o fallback por append.
- (+) TLS verificado e nenhuma versão fixada de pacote de terceiros.
- (−) A ponte precisa existir em `~/.claude/mcp/` em cada máquina; sem ela, o MCP não sobe
  e o agente reporta, sem gravar no projeto.
- (−) `vault_patch` com `within` trata listas separadas por linha em branco como um bloco
  só e já apagou uma lista. Para trocar uma linha, ler a seção e substituí-la inteira.
- (−) Projetos já gerados continuam com `obsidian-rest` no `.vscode/mcp.json` e nos
  rituais até serem regenerados ou ajustados à mão. Um `upgrade` acrescenta o `obsidian`
  pelo merge, mas não remove o `obsidian-rest`.
