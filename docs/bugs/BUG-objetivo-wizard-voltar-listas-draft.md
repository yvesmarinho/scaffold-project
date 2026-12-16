<!-- Criado em: 16/12/2026 16:28 -->
<!-- Modificado em: 16/12/2026 18:35 -->

# BUG — wizard do objetivo-init: "voltar" pulava perguntas, listas perdiam itens, draft no lugar errado

**Status:** 4 corrigidos e 1 registrado (16/12/2026) · **Achado por:** testes da fase 2, passo 4, do plano de conclusão (`tests/test_objetivo_wizard_fluxo.py`)

## Corrigidos (cada um com teste vermelho antes da correção)

1. **"Voltar" (Ctrl+Z/EOF) não voltava:** o `run` tirava a resposta anterior da pilha, mas não
   repetia a pergunta anterior e **pulava a atual**. Uma pergunta P0 obrigatória ficava sem
   resposta, sem aviso. Agora a pergunta anterior é repetida (a resposta antiga sai) e a atual
   vem em seguida.
2. **EOF na primeira pergunta P0** (sem anterior): também pulava a pergunta. Agora sai como o
   Ctrl+C: salva o draft e devolve 1, sem gerar arquivo incompleto.
3. **Listas perdiam itens** (`_render_template`): respostas de lista (escopo incluído,
   restrições, regras, infraestrutura, resultados esperados) só eram expandidas para as vagas
   `{{X_1}}`, `{{X_2}}`... quando tinham mais de uma linha. **Com um item só**, o valor ia para
   `{{X}}`, que não existe no template, e sumia. Itens além das vagas do template (3, ou 2 na
   infraestrutura) também eram descartados. Agora todos entram; os excedentes ficam na última
   vaga, um por linha.
4. **Draft do Ctrl+C no diretório atual:** ia para `./objetivo-draft.yaml` mesmo com o arquivo de
   saída em outra pasta. Agora fica junto do arquivo de saída.

## Registrado (não corrigido)

5. **Pergunta q9 (perfis) sempre descartada:** o placeholder `{{PROFILE_ROLE_1}}` não existe em
   `scaffold/templates/objetivo/objetivo-v2-template.yaml`. Corrigir exige decidir onde a seção
   entra no template (TODO).

## Decisões sobre o item 5 (16/12/2026)

Respondidas no [questionário](../planning/QUESTIONARIO-FASE2-PENDENCIAS-2026-12-16.md):

- **q9 (D1 opção 2, D1.a opção 2):** a pergunta fica, e o template ganha a seção própria `## 1️⃣2️⃣ Equipe e Papéis` com as vagas `{{PROFILE_ROLE_n}}`.
- **`--ci --extra-profiles` (D2.a opção 1, D2.b opção 1):** um nome desconhecido falha cedo com `ValueError` listando os válidos (código 1, nada gravado). O perfil do próprio domínio é aceito sem aviso.

**Implementado em 16/12/2026** (testes em `tests/test_fase2_q9_extra_profiles.py`):

- `scaffold/templates/objetivo/objetivo-v2-template.yaml`: a seção `## 1️⃣2️⃣ Equipe e Papéis` com as vagas `{{PROFILE_ROLE_1..3}}`. Os excedentes entram na última vaga, como nas demais listas.
- `objetivo_wizard.py`: a q9 usa `{{PROFILE_ROLE}}`, que se expande em vagas, e `section=12`.
- `ui._parse_extra_profiles`: um nome desconhecido levanta `ValueError` com os válidos; o perfil do domínio é ignorado sem aviso.
