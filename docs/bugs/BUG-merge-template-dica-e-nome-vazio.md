<!-- Criado em: 16/12/2026 15:44 -->
<!-- Modificado em: 16/12/2026 15:44 -->

# BUG — `merge-template`: dica com `{template_name}` literal e nome vazio sem erro claro

**Status:** corrigido em 16/12/2026 · **Severidade:** baixa · **Achado por:** testes da fase 2, passo 4, do plano de conclusão

## Sintomas

1. Merge limpo sem `--auto`/`--force`: a dica "To apply this merge" imprimia
   `scaffold.py merge-template {template_name} --auto`, com o placeholder literal
   (faltava o `f` da f-string).
2. `flow_merge_template` com `template_name` ausente (`None`) levantava
   `AttributeError` (`None.endswith`); com string vazia, seguia como se fosse o template
   `.md` do SpecKit. O `flow_diff_template` já recusava os dois casos.

## Correção

- `scripts/lib/flows/merge_template.py`: f-string na dica; nome vazio ou ausente sai com
  código 2 e "Template name required".
- Testes: `tests/test_flow_merge_diff_template.py` (vermelhos antes da correção).
