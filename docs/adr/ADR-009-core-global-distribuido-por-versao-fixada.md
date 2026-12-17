<!-- Criado em: 15/12/2026 11:15 -->
<!-- Modificado em: 17/12/2026 12:34 -->

# ADR-009: O scaffold distribui o core global da sessão por versão fixada

- **Status**: Aceito (17/12/2026, depois da validação real; decisão D2 do plano de conclusão)
- **Data**: 2026-12-15
- **Decisores**: Yves Marinho (dono do projeto)
- **Complementa**: [ADR-007](ADR-007-sessao-global.md) (a sessão é global)
- **Contexto relacionado**: issue #98; [ADR-015 do obsidian-claude-system](https://github.com/yvesmarinho/obsidian-claude-system/blob/dev/docs/decisions/ADR-015-core-global-distribuido-pelo-scaffold.md)

## Contexto

Pelo ADR-007, a sessão é gerenciada fora dos projetos. Ela depende de um **core**
mantido no obsidian-claude-system, com quatro peças:
- o `ocs` em `~/.local/bin`;
- as skills `ocs-*` em `~/.claude/skills`;
- os hooks no `~/.claude/settings.json`;
- o timer `systemd --user` `ocs-dashboard`.

Até aqui, o core era instalado a partir do checkout de desenvolvimento do
obsidian-claude-system. Entre 08 e 09/12/2026, um checkout acidental da `main`
nesse diretório derrubou hooks, timer e skills por cerca de 14 horas, sem
nenhum aviso. O gatilho foi um `cd <dir> && …` que falhou e deixou o comando
seguinte rodar no diretório errado.

## Decisão

1. **Quem mantém o quê.**
   - O obsidian-claude-system mantém o core: código, testes, PRs e tags.
   - O scaffold só consome o core. Ele não guarda nenhuma cópia do código e
     nunca edita o `ocs`.
   - Quando o scaffold precisa de algo diferente no core, abre uma issue lá,
     nunca um patch aqui.
2. **Versão fixada.** A tag a instalar fica em `scaffold/core-version`, no
   formato `vX.Y.Z` e versionada no git. Para atualizar:
   1. o core publica uma tag nova;
   2. troca-se a tag em `scaffold/core-version`;
   3. roda-se `make update-core`.
3. **Clone dedicado.** O código vem de um clone usado só para isso:
   - fica em `~/.local/share/obsidian-claude-system/src`
     (`$OCS_CORE_CLONE_DIR` → `$XDG_DATA_HOME/…`);
   - nunca é o checkout de desenvolvimento;
   - é criado com `gh repo clone`;
   - fica na tag fixada, com `git -C <clone> checkout --detach`;
   - todo comando git usa `git -C`, nunca `cd`.
4. **Instalador do próprio core.** O scaffold só chama
   `uv run --frozen --project <clone> ocs-instalar --tudo --repo <clone>` e
   repassa o código de saída: 0 ok, 1 falha, 2 recusa da trava. O `--frozen`
   impede que o `uv.lock` do clone seja reescrito, o que a trava recusaria
   como árvore suja.
5. **Segredos.** O `update-core` não cria nem copia segredos. Sem
   `<clone>/.secrets/obsidian.json`, ele para antes de trocar a tag e mostra
   onde colocar o arquivo.
6. **`--dry-run`.** Compara o commit instalado
   (`~/.local/state/obsidian-claude-system/instalacao.json`) com o da tag
   fixada e mostra um destes estados: em dia, atrasada, à frente, divergente,
   não instalada ou indeterminada.
   - Nunca clona, troca a tag nem instala.
   - Com o clone presente, só busca as tags (sem rede, usa as tags locais).
   - Essa comparação é do scaffold, porque o `ocs` não lê a configuração do
     scaffold.
7. **Código.** O código fica em `scripts/lib/core_update/`, com as camadas
   domain, application e infrastructure, usa só a biblioteca padrão e é
   chamado por:
   - a CLI `scripts/update_core.py`;
   - o wrapper `scripts/bin/update-core`, que pode ser instalado em
     `~/.local/bin`;
   - o alvo `make update-core`.

## Consequências

### Positivas
- Todas as máquinas ficam na mesma versão do core, que é conhecida e passou
  por revisão.
- Uma troca de branch no checkout de desenvolvimento não afeta mais o core
  instalado.
- Atualizar o core vira mudar uma linha (`scaffold/core-version`) e rodar um
  comando.

### Negativas
- Máquina nova precisa de um passo manual: colocar
  `<clone>/.secrets/obsidian.json`.
- O `ocs-instalar` cria `~/.config/obsidian-claude-system/obsidian.json` como
  link para o arquivo dentro do clone, então apagar o clone quebra a
  configuração. Apontar esse link para um lugar fora do clone fica para
  avaliar no core.
- Ao trocar a origem da instalação (do checkout de desenvolvimento para o
  clone dedicado), o `--dry-run` pode mostrar "à frente" ou "divergente" até
  a primeira rodada do `update-core`.

## Alternativas consideradas
1. **Copiar ou empacotar o core dentro do scaffold.** Duplica o código e cria
   divergência. Descartada pela regra "quem mantém o quê".
2. **Instalar a partir do checkout de desenvolvimento.** É exatamente o
   cenário do incidente. Descartada.
3. **`uv tool install` direto do GitHub, sem clone.** O `ocs-instalar --tudo`
   precisa da árvore do repositório (`deploy/`, skills, unidades do systemd)
   e do `.secrets/`. Descartada.

## Pendências
- Decidir se o `--upgrade` de um projeto também deve avisar quando o core
  estiver atrás da versão fixada, reaproveitando o `DiagnosticarCore`, sem
  instalar nada sozinho.

## Validação real (17/12/2026)

Feita nesta máquina, com o core fixado em `v0.5.0` (fase 4, passo 1, do plano de conclusão):

1. `make update-core`: clonou o core em `~/.local/share/obsidian-claude-system/src` e parou pedindo
   `.secrets/obsidian.json`, como previsto.
2. Links do `obsidian.json` e do certificado para o checkout de desenvolvimento (procedimento no
   QUICKSTART).
3. `make update-core`: **falhou**. O `uv run` instalava o grupo `dev` do core, que depende da pasta
   vizinha `../portfolio-generator`, ausente ao lado do clone dedicado. A mensagem final ainda culpava a
   "trava do `ocs-instalar`", porque o `uv` também sai com 2. Correção no scaffold: o instalador passou
   a rodar em dois passos, `uv sync --frozen --no-dev` e depois `uv run --no-sync … ocs-instalar`.
   Uma falha no primeiro passo é reportada como erro do ambiente.
4. Depois da correção: `✅ Core v0.5.0 instalado (50e4d3a)`. `ocs sessao saude --json` com
   `"registrando": true`, `"erros_24h": 0` e sem problema de instalação. `make update-core ARGS=--dry-run`
   respondeu `✅ Instalação em dia`.

Observação para o core: instalado a partir do clone dedicado (tag, HEAD destacado), o `ocs` registra a
branch como `?`.
