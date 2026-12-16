<!-- Criado em: 16/12/2026 17:45 -->
<!-- Modificado em: 16/12/2026 18:00 -->

# Questionário: pendências para fechar a Fase 2 (wizard q9 e `--extra-profiles`)

**Origem**: [docs/TODO.md](../TODO.md), Fase 2 do plano de conclusão (v2.0.0). Os dois itens foram encontrados nos testes do PR #119 e estão descritos em [BUG-objetivo-wizard-voltar-listas-draft.md](../bugs/BUG-objetivo-wizard-voltar-listas-draft.md), item 5.

**Como responder**: marque uma opção com `[x]` e, se quiser, complete "Observações". Também serve responder só com o número (ex.: "D1: opção 1"). As duas questões bloqueiam o fechamento da Fase 2; as metas de cobertura já foram atingidas (90,97%, catraca 90).

| # | Tema | Bloqueia |
|---|---|---|
| D1 | Pergunta q9 do wizard (perfis/roles), cuja resposta é sempre descartada | Fechamento da Fase 2 — ✅ opção 2, seção 1️⃣2️⃣ |
| D2 | `--ci --extra-profiles` com nome de perfil desconhecido | Fechamento da Fase 2 — ✅ falha cedo; perfil do domínio aceito |

---

## D1. Pergunta q9 do wizard do `--objetivo-init`

**Contexto**:

- O wizard (`scripts/lib/objetivo_wizard.py`, linha ~310) faz a pergunta q9, de prioridade P1 e opcional: "Perfis/roles necessários (dba, devops, etc)". O exemplo de resposta é `dba_architect (expert)`, `python_developer (senior)`, `devops_engineer (intermediate)`.
- A resposta deveria ir para o placeholder `{{PROFILE_ROLE_1}}`, que **não existe** no `scaffold/templates/objetivo/objetivo-v2-template.yaml`. Por isso a resposta é sempre descartada, sem aviso.
- A seção 9 do template é "Workflow de Desenvolvimento", que não tem relação com a pergunta.
- A pergunta é sobre **papéis da equipe**, não sobre os perfis do scaffold. Os perfis do scaffold são definidos pelo domínio, por `--extra-profiles` e por `generation.profiles_auto_detect: true` no próprio `objetivo.yaml`.
- Nenhum consumidor do `objetivo.yaml` (validator, migrator, spec) lê papéis de equipe hoje.
- O wizard já sabe expandir placeholders de lista em vagas numeradas, desde o PR #119. Se a opção 2 for escolhida, basta acrescentar `PROFILE_ROLE` à lista e criar a seção no template.

- [ ] 1. Remover a pergunta q9 do wizard. Ela pede algo que nenhum consumidor usa, e o usuário perde tempo respondendo. O teste passa a garantir que toda pergunta do wizard tem placeholder no template. **(recomendado)**
- [x] 2. Manter a pergunta e criar no template uma seção "Equipe e papéis" com as vagas `{{PROFILE_ROLE_n}}`, para registrar o contexto da equipe para quem lê o `objetivo.yaml` (pessoas e IA).
- [ ] 3. Manter como está e só documentar que a resposta não é gravada.

**D1.a — Só se escolher a opção 2: onde entra a seção nova?**

- [ ] 1. Dentro da seção 4 ("Restrições e Requisitos Não-Funcionais"), como subseção "### Equipe e papéis", sem renumerar as demais. **(recomendado)**
- [x] 2. Como seção própria, depois da 11 ("1️⃣2️⃣ Equipe e Papéis").
- [ ] 3. Outro lugar (descrever em Observações).

**Observações:**

---

## D2. `--ci --extra-profiles` com nome de perfil desconhecido

**Contexto**:

- No modo `--ci`, `ui._parse_extra_profiles` aceita `domain-only`, `none`, `all` ou uma lista separada por vírgulas. Da lista, só ficam os nomes que estão em `ALL_SELECTABLE_PROFILES` (`devops-programming`, `devops-infrastructure`, `devops-analysis`) e que não são o perfil do próprio domínio.
- Um nome desconhecido (erro de digitação como `devops-infra`, ou um perfil de layer 2 como `python-fastapi`) é **descartado sem aviso**. O projeto é gerado sem o perfil pedido, e o código de saída é 0.
- Os demais campos do `--ci` (`--domain`, `--language`, `--ai-assistant`, nome) já falham cedo com `ValueError`: mensagem com os valores válidos, código 1 e nada gravado.
- O modo interativo (`_collect_extra_profiles`) oferece uma lista fechada e não tem esse problema.

**D2.a — O que fazer com um nome desconhecido?**

- [x] 1. Falhar cedo com `ValueError` ("`--extra-profiles`: perfil desconhecido 'x'. Válidos: …"), código 1, antes de gravar qualquer coisa. Fica consistente com os outros campos do `--ci`. **(recomendado)**
- [ ] 2. Avisar (no stderr, para não quebrar o `--json`) e seguir gerando o projeto sem o perfil.
- [ ] 3. Manter o descarte silencioso.

**D2.b — E o nome do perfil do próprio domínio (ex.: `--domain programming --extra-profiles devops-programming`)?**

- [x] 1. Aceitar sem aviso: o perfil já entra pelo domínio, e o resultado é o pedido. **(recomendado)**
- [ ] 2. Avisar que é redundante.
- [ ] 3. Tratar como erro.

**Observações:**

---

## Achado na validação das respostas (16/12/2026 18:00)

O parser do `objetivo.yaml` (`ObjetivoV2Parser.SECTION_PATTERN`, `scripts/lib/objetivo_parser.py`) só reconhece as seções 1️⃣ a 9️⃣. As seções 🔟 e 1️⃣1️⃣ do template atual, e a nova 1️⃣2️⃣, são lidas como parte do conteúdo da seção 9. Esse problema já existia e não muda a decisão D1.a: a seção nova funciona para quem lê o arquivo. Fica registrado no `docs/TODO.md` como item separado.

## Depois de responder

> ✅ Respondido em 16/12/2026; respostas levadas a `docs/TODO.md` e ao BUG-objetivo-wizard-voltar-listas-draft.md (item 5). D2.b respondida no chat.
<!-- Ao concluir, trocar a linha acima por: > ✅ Respondido em DD/MM/AAAA; respostas levadas a <destino>. -->

As respostas vão para o `docs/TODO.md` (itens da Fase 2) e para o [BUG-objetivo-wizard-voltar-listas-draft.md](../bugs/BUG-objetivo-wizard-voltar-listas-draft.md), item 5. A implementação segue o TDD (teste vermelho primeiro) num PR único que fecha a Fase 2. Em seguida vem a Fase 3 (`--upgrade` confiável).
