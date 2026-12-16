<!-- Criado em: 16/12/2026 17:36 -->
<!-- Modificado em: 16/12/2026 17:37 -->

# BUG — flows `--list-profiles`, `--dry-run` e `--new-profile`: falhas de borda

**Encontrado em:** 16/12/2026, na fase 2 (passo 4) do plano de conclusão, ao escrever os testes de `scripts/lib/flows/list_profiles.py`, `dry_run.py` e `new_profile.py`.
**Testes:** `tests/test_flows_perfis_e_dry_run.py` (35 testes).
**Status:** corrigido.

## 1. `--list-profiles --json` com descritor ilegível quebrava o JSON

**Sintoma:** o aviso "⚠ Erro ao ler X.yaml" saía no stdout antes do JSON, e quem fazia parse da saída recebia erro.

**Correção:** em modo JSON o aviso vai para o stderr. O stdout fica só com o JSON.

## 2. `--dry-run --json` com entrada inválida respondia em texto

**Sintoma:** um `ValueError` do `collect_project_info` (nome inválido, por exemplo) era impresso como texto Rich mesmo com `--json`.

**Correção:** com `--json` sai `{"dry_run": true, "error": "..."}`, com código 1.

## 3. Manifesto do `--dry-run` prometia arquivos que não são gerados

**Sintoma:** o manifesto listava `.session-docs/`, que deixou de ser criado com o ADR-007 (sessões no vault global), e `pyproject.toml` / `package.json` / `go.mod` conforme a linguagem. Nenhum fluxo de criação gera esses arquivos. A comparação com um projeto gerado de verdade (`--new --ci`) mostrou os dois primeiros ausentes.

**Correção:** as entradas foram removidas. Um teste de contrato gera um projeto real e confere que tudo que o manifesto lista existe nele.

**Não alterado:** o manifesto continua sendo um resumo. Ele não lista tudo o que o gerador cria (`README.md`, `Makefile`, `CLAUDE.md`, `objetivo.yaml`, etc.).

## 4. `--new-profile` interativo: "1 — core" gravava `layer: 1`

**Sintoma:** o prompt descreve "1 — core", mas gravava `layer: 1`. O composer (`_LAYER_ORDER`) e o validator leem `"1"` como layer2, então o perfil "core" era ordenado depois do core real.

**Correção:** a opção 1 grava `layer: core`. A escolha `--profile-layer 1` do argparse não mudou.

## 5. `--new-profile` fora da raiz do scaffold quebrava

**Sintoma:** a mensagem "✅ Criado" usava `yaml_path.relative_to(Path.cwd())`. Rodando de outro diretório, isso levantava `ValueError` depois de os arquivos já terem sido gravados.

**Correção:** `_exibir()` mostra o caminho relativo quando possível e, senão, o absoluto.

## 6. EOF ou Ctrl+C nos prompts davam traceback

**Sintoma:** os `input()` de nome e camada não tratavam `EOFError` (sem terminal) nem `KeyboardInterrupt`.

**Correção:** o flow cancela com código 1, sem gravar nada, e indica o modo `--ci`.

## 7. `last_tested` usava o relógio do sistema

**Correção:** `_hoje()` usa America/Sao_Paulo.

## Cobertura

| Módulo | Antes | Depois |
|---|---|---|
| `scripts/lib/flows/list_profiles.py` | 34,18% | 98,81% |
| `scripts/lib/flows/dry_run.py` | 47,27% | 100% |
| `scripts/lib/flows/new_profile.py` | 49,58% | 99,28% |
| Total `scripts/lib` | 89,62% | 90,97% |

Catraca: 89 → 90. A meta da fase 2 foi atingida.
