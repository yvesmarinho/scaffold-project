---
name: session-end
description: "Ritual de encerramento de sessão. Execute ao finalizar o trabalho do dia."
---

<!-- Modificado em: 01/12/2026 16:17 — MCP do vault passa a ser o obsidian (ponte stdio, ADR-007) -->

# 🏁 Session End — Ritual de Encerramento de Sessão

> Use este ritual ao final da sessão. O registro da sessão é gravado no vault
> Obsidian `claude_memory` **via MCP `obsidian`** — nunca em `docs/` do projeto.

## Execução

1. Rode o encerramento determinístico (segurança + git):

```bash
python scripts/session-manager.py --json end
```

2. Interprete o retorno:
   - `workspace_security.clean`
   - `git` (branch, alterações pendentes, últimos commits)
   - `vault.session_note` e `vault.project_note` (destino do registro)

3. Se `workspace_security.clean == false`, pare e reporte antes de qualquer commit.

4. **Sanitize antes de gravar**: nenhum token, senha, chave, IP interno, hostname interno
   ou endpoint com credenciais no texto. Use placeholders (`<TOKEN>`, `<PRIVATE_IP>`).

5. Grave o registro da sessão **via MCP `obsidian`**:
   - `mcp__obsidian__vault_append` em `vault.session_note` (cria a nota se não existir).
     Na criação, inclua frontmatter YAML (`tags: [session, <projeto>]`, `created`, `updated`).
   - Conteúdo, em blocos `---` por atividade: título, horário (`DD/MM/AAAA HH:MM`,
     America/Sao_Paulo), status, objetivo, contexto, passos, resultado, decisões,
     arquivos modificados e commits.
   - Fatos **duráveis** (decisões arquiteturais, pendências) vão em `vault.project_note`
     com `mcp__obsidian__vault_patch` (edição pontual por heading). Atualize `updated` e
     `updated_at` no frontmatter com `targetType: frontmatter`, `operation: replace`,
     `value` e `createTargetIfMissing: true`.
   - **Não** use `within` em listas separadas por linha em branco: o patch trata tudo como
     um bloco só e pode apagar a lista. Para trocar uma linha, leia a seção
     (`mcp__obsidian__vault_read` com `targetType: heading`) e substitua a seção inteira
     (`operation: replace`), passando `ifMatch` com a `version` lida.
   - Nunca sobrescreva uma nota inteira (`mcp__obsidian__vault_write`) sem confirmar com o usuário.

6. Se o usuário quiser publicar alterações de código do repositório:

```bash
python scripts/session-manager.py --json end --commit --push
```

## Referências

- Scan isolado: `python scripts/session-manager.py --json security-scan`
- Status rápido: `python scripts/session-manager.py --json status`
