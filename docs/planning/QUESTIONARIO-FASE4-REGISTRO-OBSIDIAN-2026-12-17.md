<!-- Criado em: 17/12/2026 12:56 -->
<!-- Modificado em: 17/12/2026 15:23 -->

# Questionário: registro do projeto no Obsidian e prioridade (Fase 4, itens 5 e 7)

✅ Respondido em 17/12/2026: D1–D5 na opção recomendada (D5 respondida no chat). Itens 7 e 5 implementados em 17/12/2026.

**Origem**: [PLANO-ACAO-CONCLUSAO-2026-12-16.md](PLANO-ACAO-CONCLUSAO-2026-12-16.md), seção 3, Fase 4, itens 5 e 7.

**Como responder**: marque uma opção com `[x]` e, se quiser, complete "Observações". Também vale responder só com o número (ex.: "D1: opção 1"). A coluna "Bloqueia" diz qual etapa cada questão trava.

| # | Tema | Bloqueia |
|---|---|---|
| D1 | Onde a prioridade é definida | Itens 7 e 5 |
| D2 | Contexto do projeto (`pessoal` ou `cliente:<nome>`) | Item 5 |
| D3 | Status inicial e descrição da nota | Item 5 |
| D4 | O `--upgrade` também cadastra? | Item 5 |
| D5 | Como o `--upgrade` sabe se a nota existe (acrescentada em 17/12/2026) | Item 5 (só o aviso do upgrade) |

---

## D1. Onde a prioridade (`alta`/`media`/`baixa`) é definida

**Contexto** (fatos verificados em 17/12/2026, core v0.5.0):

- O registro usa `ocs projeto cadastrar --caminho <pasta> --status {ativo,pausado,concluido,descartado} --prioridade {alta,media,baixa} --contexto <pessoal|cliente:nome> [--slug] [--descricao] [--json]`. **`--prioridade` é obrigatória.**
- O `cadastrar` é idempotente. Se a nota `projects/<slug>.md` já existe para a mesma pasta, ele **não a reescreve** e só garante o link no `00-index.md`. Por isso, uma prioridade escolhida **depois** do cadastro não chega à nota sem edição manual.
- O plano diz "prioridade no `objetivo-init`". Mas hoje o `objetivo-init` (wizard → `objetivo-init.yaml`) **não se liga à criação**: o `--new` lê só flags/prompts (`collect_project_info`), e o `objetivo-generate` gera um `objetivo-spec.yaml` que a criação não consome.
- O cadastro acontece na criação (item 5). Então a prioridade precisa estar disponível nesse momento.

- [x] 1. **Na criação**: o wizard do `--new` pergunta a prioridade (padrão `media`), a flag `--prioridade` serve para o modo não interativo, e o valor fica gravado no `.scaffold-state.yaml`. O `objetivo-init` também ganha a pergunta e grava o campo no YAML, mas só como informação. **(recomendado)**
- [ ] 2. **Só no `objetivo-init`**, como está no plano: a criação cadastra sempre com `media`, e a prioridade do `objetivo-init` exige editar a nota à mão (ou um futuro `ocs projeto atualizar` no core).
- [ ] 3. Ligar o `objetivo-init.yaml` à criação: o `--new` lê a prioridade do `objetivo-init.yaml` se ele existir na pasta. É mais trabalho e cria um acoplamento novo.

**Observações:**

---

## D2. Contexto do projeto

**Contexto**: o `ocs` exige `--contexto`, com o valor `pessoal` ou `cliente:<nome>`. O scaffold não tem esse dado hoje. O campo `domain` (programming, infra…) não diz de quem é o projeto.

- [x] 1. Pergunta na criação com padrão `pessoal`, flag `--contexto` (aceita `pessoal` ou `cliente:<nome>`, validado), gravado no `.scaffold-state.yaml` **(recomendado)**
- [ ] 2. Sempre `pessoal`; mudar à mão na nota quando for de cliente
- [ ] 3. Deduzir pela pasta (ex.: `~/Documentos/DevOps/Vya-Jobs/*` → `cliente:vya`), com regra configurável

**Observações:**

---

## D3. Status inicial e descrição da nota

**Contexto**: o `--status` é obrigatório. O `--descricao` é opcional e aceita até 200 caracteres (vai para a nota e para o `00-index.md`). A criação já tem a `description` do projeto.

| Item | O que é | Recomendação |
|---|---|---|
| Status | Estado inicial na nota | `ativo`: o projeto acabou de ser criado para ser trabalhado |
| Descrição | Frase da nota e do índice | a `description` da criação, cortada em 200 caracteres no limite de palavra |
| Slug | Nome da nota | o padrão do `ocs` (nome da pasta em kebab-case), que é o `project_name` |

- [x] 1. Seguir as recomendações da tabela **(recomendado)**
- [ ] 2. Status `pausado` (só fica ativo quando eu começar a trabalhar)
- [ ] 3. Decidir item a item (descrever em Observações)

**Observações:**

---

## D4. O `--upgrade` também cadastra o projeto?

**Contexto**: o plano prevê o cadastro **só na criação**. Os projetos antigos (speckup-sync, personal-finance…) não passam pela criação de novo. Como o `cadastrar` é idempotente, rodá-lo no `--upgrade` não duplica a nota. Mas faltam a prioridade e o contexto desses projetos no `.scaffold-state.yaml`, e o upgrade usaria os padrões (`media`, `pessoal`).

- [x] 1. Só na criação, como no plano. No `--upgrade`, uma linha de aviso se a nota não existir, com o comando `ocs projeto cadastrar …` pronto para copiar. **(recomendado)**
- [ ] 2. O `--upgrade` também cadastra, com os padrões, quando a nota não existe
- [ ] 3. Só na criação, sem aviso no `--upgrade`

**Observações:**

---

## D5. Como o `--upgrade` sabe que a nota não existe (acrescentada em 17/12/2026 15:13)

**Contexto**: a D4 pede um aviso no `--upgrade` "se a nota não existir". Só que o core v0.5.0 não tem comando de consulta: `ocs projeto` oferece apenas `cadastrar` (que grava), sem `--dry-run`. Ler o vault direto pelo scaffold duplicaria a configuração e a chave da API do core.

- [x] 1. **Marca no state + opt-in**. Na criação, um cadastro bem-sucedido grava `vault.cadastrado_em` no `.scaffold-state.yaml`. No `--upgrade`, sem a marca, aparece uma linha: "projeto sem registro conhecido no vault: rode `scaffold --upgrade --registrar-vault`". Essa flag roda o `cadastrar`, que é idempotente: se a nota já existe, só grava a marca. Assim o aviso some depois da primeira vez. **(recomendado)**
- [ ] 2. Pedir ao core um `ocs projeto consultar` (issue no obsidian-claude-system). Até ele existir, o upgrade não avisa.
- [ ] 3. Sem aviso no `--upgrade` (D4 opção 3).

**Observações:**

---

## Depois de responder

As respostas vão para a Fase 4 do [plano](PLANO-ACAO-CONCLUSAO-2026-12-16.md) (itens 5 e 7) e para o `docs/TODO.md`. A implementação segue o TDD, com um PR por item: 7 → 5. O item 6 (graphify) não depende deste questionário e pode andar em paralelo.
