<!-- Criado em: 16/12/2026 17:16 -->
<!-- Modificado em: 16/12/2026 17:13 -->

# BUG — template_diff: cabeçalho colado, linhas perdidas e "idênticos" falso

**Encontrado em:** 16/12/2026, na fase 2 (passo 4) do plano de conclusão, ao escrever os testes de `scripts/lib/template_diff.py` e `scripts/lib/flows/release.py`.
**Testes:** `tests/test_release_flow_e_template_diff.py` (29 testes).
**Status:** corrigido.

## 1. Cabeçalhos do diff colados na primeira linha

**Sintoma:** `generate_unified_diff` usava `lineterm=""` com linhas que mantinham a própria quebra (`keepends=True`) e juntava tudo com `""`. Os cabeçalhos saíam numa linha só:

```
--- local/x.md+++ upstream/x.md@@ -1,2 +1,2 @@-a
+A
```

A mudança da primeira linha ficava dentro da linha do cabeçalho e sumia das estatísticas: `a` → `A` contava "1 linha adicionada" em vez de "1 modificada".

**Correção:** `lineterm="\n"`, de modo que cada linha do diff termina em `\n`.

## 2. Última linha sem quebra colada na seguinte

**Sintoma:** se o arquivo não terminava em `\n`, a remoção e a adição da última linha saíam juntas (`-b+c`) e contavam como uma remoção só. Se só a quebra final mudava, o diff ficava ilegível.

**Correção:** a linha sem quebra recebe o marcador do git `\ No newline at end of file`.

## 3. Frontmatter removido dava "No differences found"

**Sintoma:** `calculate_diff_stats` ignorava qualquer linha começando com `---` ou `+++`. A remoção de uma linha `---` (delimitador do frontmatter) aparece no diff como `----` e era descartada, assim como linhas como `-- comentário` ou `++x`. Quando a única diferença era o frontmatter, `total_changes` dava 0, `has_differences` ficava `False` e o `--diff-template` respondia "Local and upstream templates are identical".

**Correção:** `_is_header()` trata `---`/`+++` como cabeçalho só antes do primeiro `@@`. A mesma regra vale para as cores em `format_diff_colored`, onde a remoção de `---` agora sai em vermelho.

## 4. `--release v1.1.0` mostrava "vv1.1.0"

**Sintoma:** o `run_release` aceita o prefixo `v`, mas o `flow_release` montava o título com `v{version}`.

**Correção:** o título usa `version.lstrip('v')`.

## Cobertura

| Módulo | Antes | Depois |
|---|---|---|
| `scripts/lib/flows/release.py` | 60,61% | 100% |
| `scripts/lib/template_diff.py` | ≈80% | 100% |
| Total `scripts/lib` | 89,30% | 89,62% |

A catraca continua em 89 (piso do valor medido).

## Observação (não alterado)

`detect_customizations` tem uma expressão sem efeito (`upstream_lines - local_lines`, linha solta). É código morto anterior a esta mudança; fica registrado, sem remoção.
