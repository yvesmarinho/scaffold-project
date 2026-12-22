<!-- Criado em: 15/05/2026 12:53 -->
<!-- Modificado em: 17/12/2026 15:23 -->

# Guia de Upgrade de Templates

Guia de referência para upgrades seguros de templates e scaffolds neste projeto.

---

## 📋 Visão Geral

### Sistema de Merge Automático

Este projeto implementa um **sistema de merge inteligente** para atualizações de scaffold/template que **preserva suas customizações** ao incorporar melhorias do template base.

**Antes do BUG-16**:
```
template upgrade → sobrescreve → ❌ perde customizações
```

**Depois do BUG-16**:
```
template upgrade → merge automático → ✅ preserva customizações + adiciona melhorias
```

---

## 🎯 Arquivos com Merge Automático

### JSON Files

| Arquivo | Estratégia de Merge | O que é preservado |
|---------|--------------------|--------------------|
| `.vscode/settings.json` | Deep merge (user-wins) | Todas suas configs de editor |
| `.vscode/mcp.json` | Deep merge (user-wins) | Servidores MCP customizados |
| `.vscode/extensions.json` | União de arrays | Extensões recomendadas (suas + template) |
| `package.json` | Deep merge dependencies | Pacotes instalados + novos do template |
| `tsconfig.json` | Deep merge | Configurações TypeScript customizadas |

**Exemplo de merge**: `.vscode/settings.json`
```json
// Seu arquivo atual
{
  "editor.rulers": [120],
  "python.linting.enabled": true
}

// Template novo
{
  "editor.rulers": [80],
  "editor.formatOnSave": true
}

// Resultado do merge (user-wins)
{
  "editor.rulers": [120],            // Sua customização preservada ✅
  "python.linting.enabled": true,    // Sua config preservada ✅
  "editor.formatOnSave": true        // Melhoria do template adicionada ✅
}
```

---

### Workspace Files

| Arquivo | Estratégia | O que é preservado |
|---------|-----------|-------------------|
| `*.code-workspace` | Merge folders + settings | Pastas abertas + configs + extensões |

**Exemplo de merge**: `scaffold-project.code-workspace`
```json
// Seu workspace
{
  "folders": [{"path": "."}, {"path": "../libs"}],
  "settings": {"editor.rulers": [120]}
}

// Template
{
  "folders": [{"path": "."}],
  "settings": {"editor.formatOnSave": true}
}

// Resultado (união)
{
  "folders": [{"path": "."}, {"path": "../libs"}],  // União ✅
  "settings": {
    "editor.rulers": [120],         // Preservado ✅
    "editor.formatOnSave": true     // Adicionado ✅
  }
}
```

---

### Copilot Rules Files

| Padrão de Arquivo | Consolidação Automática |
|------------------|------------------------|
| `.copilot-rules*.md` | ✅ Automática (exceto `.copilot-rules-<projeto>.md`) |
| `copilot-instructions.md` | ✅ Automática |

**Dois arquivos de regras (decisão D1, 17/12/2026)**: `.copilot-rules.md` traz as regras
genéricas (cópia do template) e `.copilot-rules-<projeto>.md`, as regras do projeto. A
consolidação **não** toca no arquivo do projeto; só junta variantes legadas
(`.copilot-strict-rules.md`, `.copilot-rules-<nome-antigo>.md`…). Se o `.copilot-rules.md`
tem o marcador `<!-- Consolidado de`, deixado por upgrades anteriores, o upgrade o devolve
ao template, guarda o conteúdo antigo em `.copilot-rules.md.backup` e avisa no resumo.

**Consolidação automática**:

Se você tem múltiplos arquivos de regras (ex: `.copilot-rules.md`, `.copilot-strict-rules.md`):

1. **Backup automático** em `.backups/copilot-rules/`
2. **Merge de seções** (por headers `##`)
3. **Priorização**: `.copilot-rules.md` > demais (ordem alfabética)
4. **Deduplicação**: seções duplicadas preservam conteúdo do primeiro arquivo
5. **Consolidação**: tudo vira `.copilot-rules.md`
6. **Limpeza**: arquivos antigos são removidos

**Exemplo**:
```
Antes:
  .copilot-rules.md
  .copilot-strict-rules.md
  copilot-instructions.md

Depois:
  .copilot-rules.md (consolidado)
  .backups/copilot-rules/.copilot-rules.md
  .backups/copilot-rules/.copilot-strict-rules.md
  .backups/copilot-rules/copilot-instructions.md
```

---

### TOML Files

| Arquivo | Merger | O que é preservado |
|---------|--------|-------------------|
| `pyproject.toml` | PyprojectMerger | Dependencies + build-system + tool.* |

**Merge inteligente** de seções `[project]`, `[build-system]`, `[tool.*]`.

---

## 🔧 Processo de Upgrade

### Comando
```bash
make scaffold-upgrade
# ou
python scripts/scaffold.py upgrade
```

### Passos Automáticos

1. **Detecção de mudanças** (git diff template)
2. **Consolidação** de .copilot-rules (se múltiplos arquivos)
3. **Merge arquivo por arquivo**:
   - Verificar se arquivo aceita merge (via `can_merge()`)
   - Criar backup `.backup` do original
   - Executar merge com estratégia apropriada
   - Validar sintaxe do resultado
   - Rollback automático em caso de erro
4. **Logging** de todas as ações
5. **Relatório** de sucesso/erros

---

### Trocar a IA do projeto (17/12/2026)

`--ai-assistant` no upgrade troca a IA gravada no `.scaffold-state.yaml`. Sem a opção, o
upgrade mantém a IA do state.

```bash
uv run python scripts/scaffold.py --upgrade --ci --ai-assistant claude --target-dir <projeto>
```

1. O upgrade aplica a IA nova (arquivos do plugin e `specify init --integration <ia>`) e
   grava o novo valor no state.
2. No fim, ele **lista** os arquivos que só existiam por causa da IA anterior: os arquivos
   do plugin (ex.: `.copilot-rules*.md`, `.github/copilot-instructions.md`) e os registrados
   no manifesto do SpecKit dessa integração (`.specify/integrations/<ia>.manifest.json`).
   **Nada é apagado**; remova o que não quiser com `git rm`. Com `--json`, a lista vem em
   `ai_assistant.arquivos_ia_anterior`.
3. Trocar para `both` não deixa sobras: a IA anterior continua ativa.

### Aviso de core da sessão atrasado

No fim do resumo, o upgrade compara o core da sessão (`ocs`) instalado nesta máquina com a
tag fixada em `scaffold/core-version` e mostra **uma linha** quando ele precisa de update:

```
⚠️  Core da sessão (ocs) atrasado em relação ao v0.5.0 fixado no scaffold; rode `make update-core` na pasta do scaffold-project
```

- Avisa com o core **atrasado**, **divergente** ou com a tag fixada ainda fora do clone local.
- **Nunca instala** nem usa a rede: compara só com as tags do clone dedicado.
- Fica em silêncio com o core em dia, à frente, não instalado ou sem clone (ex.: CI).
- Com `--json`, o texto vem no campo `aviso_core` (ausente quando não há aviso).

### Cadastro no vault Obsidian

A criação interativa cadastra o projeto no vault com `ocs projeto cadastrar`, usando status `ativo`, a prioridade e o contexto escolhidos e a descrição. Um cadastro bem-sucedido grava a marca `vault` no `.scaffold-state.yaml`. O `--ci` não cadastra.

O `--upgrade` **não cadastra sozinho**. Quando o state não tem a marca (projeto criado com `--ci` ou antes dessa versão), ele mostra uma linha de aviso; com `--json`, o texto vem no campo `aviso_vault`. Para cadastrar:

```bash
scaffold --upgrade --registrar-vault --prioridade alta --contexto cliente:<nome>
```

- `--prioridade` e `--contexto` são opcionais: sem eles, valem os do state ou os padrões `media` e `pessoal`. Quando informados, também ficam gravados no state.
- O cadastro é idempotente: uma nota que já existe não é duplicada, e o upgrade só grava a marca. O aviso some depois disso.
- `ocs` ausente, vault fora do ar ou recusa do core só geram aviso, sem marca.

### graphify

O upgrade prepara o projeto para o graphify, mas **não extrai** o grafo:

1. Acrescenta a seção `## graphify` ao fim do `CLAUDE.md`, se ela faltar. Uma seção escrita à mão é respeitada. Sem `CLAUDE.md` (projeto só com Copilot), nada muda.
2. Se `graphify-out/graph.json` não existe, põe na seção "Pendente" do `docs/TODO.md` um item para rodar `graphify update .`. Isso acontece uma vez só.

Na criação interativa, o scaffold já roda `graphify update .`. Com `--ci`, com o graphify ausente ou se a extração falhar, fica só o item no TODO. A pasta `graphify-out/` não é versionada.

---

## 📦 Backups Automáticos

### Localização
```
.backups/
├── copilot-rules/          # Consolidação .copilot-rules
│   ├── .copilot-rules.md
│   └── .copilot-strict-rules.md
├── *.json.backup           # Backup de JSONs
└── *.code-workspace.backup # Backup de workspaces
```

### Quando são criados
- **Antes de cada merge** (automático)
- **Durante consolidação** .copilot-rules
- **Timestamp** no nome do arquivo (se configurado)

---

## 🚨 Troubleshooting

### Problema: Merge deu errado

**Solução 1**: Restaurar backup
```bash
# Backup está em .backups/ ou arquivo.backup
cp .backups/settings.json.backup .vscode/settings.json
```

**Solução 2**: Revisar log de merge
```bash
cat .backups/merge-2026-05-21-143022.log
```

---

### Problema: Perdi customização importante

**Solução**: Verificar backup antes do merge
```bash
# Comparar versões
diff .vscode/settings.json .vscode/settings.json.backup

# Recuperar campo específico
jq '.editor.rulers' .vscode/settings.json.backup
```

---

### Problema: Consolidação removeu seção importante

**Solução**: Restaurar de backup e consolidar manualmente
```bash
# Restaurar backup
cp .backups/copilot-rules/.copilot-strict-rules.md .

# Editar .copilot-rules.md para adicionar seção
# (seções são mergeadas por headers ##)
```

---

## 🔍 Validação Pós-Upgrade

### Checklist

- [ ] **JSON válido**: Abrir arquivos `.vscode/*.json` no editor (verificar erros)
- [ ] **Workspace funcional**: Fechar e reabrir workspace (verificar pastas)
- [ ] **Copilot rules**: Testar `@workspace /explain` (verificar se regras carregaram)
- [ ] **Dependencies**: `make install-deps` (verificar pyproject.toml)

### Comandos de validação

```bash
# Validar sintaxe JSON
jq empty .vscode/settings.json
jq empty .vscode/mcp.json

# Validar TOML
python -c "import tomllib; tomllib.loads(open('pyproject.toml').read())"

# Listar backups
ls -lh .backups/
```

---

## 📝 Referências

- **BUG-16**: Documentação completa em `docs/bugs/BUG-16-json-workspace-merge-strategy.md`
- **Código fonte**: `scripts/lib/json_merge.py`, `scripts/lib/copilot_rules_consolidate.py`
- **Testes**: `tests/test_json_merge.py` (12 cenários validados)

---

## ❓ FAQ

### 1. O merge é destrutivo?

**Não**. Todos os arquivos recebem backup automático antes do merge. Se algo der errado, você pode restaurar de `.backup` ou `.backups/`.

---

### 2. Posso desabilitar merge automático?

**Sim**. Edite `scripts/lib/file_merge.py` e remova o merger específico da lista `_MERGERS`.

---

### 3. Como funciona "user-wins"?

Suas customizações **sempre** têm prioridade sobre o template. Se você tem `editor.rulers: [120]` e o template tem `editor.rulers: [80]`, o resultado é `[120]` (seu valor).

---

### 4. Arrays são mergeados ou concatenados?

**União de valores**. Se você tem `["ext1"]` e template tem `["ext2"]`, resultado é `["ext1", "ext2"]`. Pode haver duplicatas se valores já existiam.

---

### 5. O que acontece com arquivos não listados?

Arquivos sem merger registrado em `file_merge.py` continuam com comportamento padrão (pode sobrescrever). Para adicionar merge a um tipo de arquivo, implemente um `FileMerger` e registre em `_MERGERS`.

---

### 6. Posso fazer merge manual?

**Sim**. Use as funções diretamente:

```python
from pathlib import Path
from scripts.lib.json_merge import JSONMerger

merger = JSONMerger()
result = merger.merge(
    existing_path=Path(".vscode/settings.json"),
    template_content='{"editor.formatOnSave": true}',
    interactive=False
)
print(result.status)  # "merged" ou "error"
```

---

**Última atualização**: 2026-05-21 (Sprint 2026-W21, BUG-16 Fase 4)
