<!-- Criado em: 24/11/2026 11:19 -->
<!-- Modificado em: 16/12/2026 12:47 -->

# ADR-003: Separação dos templates de distribuição dos arquivos do próprio repositório

- **Status**: Aceito (25/11/2026, pelo dono do projeto, sem ajustes); fatias 1–7 implementadas em 26/11/2026; a decisão 6 ficou pela metade e foi concluída a partir de 16/12/2026 (ver "Decisão 6" abaixo)
- **Data**: 2026-11-24
- **Decisores**: mantenedor do scaffold-project
- **Contexto relacionado**: [INVENTARIO-templates.md](../analysis/INVENTARIO-templates.md); item do backlog em `docs/planning/lembrete.md`

## Contexto

O scaffold copia ou renderiza arquivos de **quatro tipos de origem**:
1. `scaffold/templates/` (templates puros);
2. strings Python em `project.py`, `templates.py` e `infra.py` (cerca de 70 KB);
3. arquivos do próprio repositório reaproveitados: `scripts/*.py`, `scripts/lib/*`, `.claude/*`, `.github/copilot-instructions.md`, `.specify/templates/`;
4. um diretório externo (`~/Documentos/DevOps/.copilot-shared`).

Por isso:
- não há como saber, olhando a árvore, o que é distribuído;
- o `--publish` empacota por glob fixo e gera um tarball **que não roda** (faltam `scripts/lib/flows/` e `scripts/lib/ai/`);
- alterar um arquivo de uso do repositório muda sem querer todos os projetos gerados, e o inverso também acontece.

## Decisão

1. **`scaffold/` passa a ser a única fonte do que é distribuído.**
   - `scaffold/profiles/`: descritores.
   - `scaffold/templates/`, organizado por destino:
     - `base/`: arquivos que hoje são strings, como `README`, `Makefile`, `.gitignore`, `docs/*/README.md` e `.secrets/`;
     - `security/`, `copilot/`, `claude/`, `infra/`, `speckit/`, `objetivo/`, `project/<perfil>/` (já existente);
     - `runtime/`: scripts e libs copiados para o projeto gerado.
2. **Scripts de uso duplo** (session-manager, tracker, `mem_*`, `lib/memory` e afins) ficam em `scaffold/templates/runtime/` como fonte única. O repositório continua a usá-los por meio de wrapper ou symlink em `scripts/`, sem duplicar arquivos.
3. **Configs do repositório** (`.claude/`, `.github/agents`, `.github/copilot-instructions.md`, `.specify/`) deixam de ser fonte de template. Quando o conteúdo for o mesmo, a versão de distribuição fica em `scaffold/templates/` e o repositório pode apontar para ela.
4. **Um único estilo de placeholder:** `{{NOME}}`, renderizado por uma só função. Strings extraídas para arquivos `*.tmpl` precisam produzir saída **byte a byte igual**, garantida pelos snapshots existentes.
5. **`--publish` empacota a partir de `git ls-files`**, limitado a `scripts/` (o gerador, de forma recursiva) e `scaffold/`. Um teste verifica que o tarball extraído executa `scaffold.py --list-profiles`.
6. A dependência externa `.copilot-shared` vira um conteúdo versionado em `scaffold/templates/copilot/`.

## Consequências

### Positivas
- Fica explícito o que é distribuído.
- O tarball passa a ser instalável e testado.
- Mudanças no repositório deixam de vazar para os projetos gerados.

### Negativas
- A migração é grande: cerca de 15 caminhos fixos, descritores, Makefile, testes e allowlist do security-scan.
- Os symlinks ou wrappers dos scripts de uso duplo acrescentam uma indireção.
- Projetos já gerados só recebem as mudanças via upgrade, e o upgrade hoje não reaplica agents nem os templates GitHub.

## Alternativas consideradas
1. **Manter como está e só corrigir o glob do publish**
   - prós: mudança mínima.
   - contras: o acoplamento continua e o publish volta a quebrar sempre que surgir um diretório novo.
2. **Pacote Python separado (`scaffold-templates`)**
   - prós: distribuição via pip/uv.
   - contras: complexidade prematura para um único consumidor.

## Plano de migração (fatias verticais, um PR cada)
1. **Correção imediata do publish:** glob recursivo `scripts/lib/**/*.py` e um teste "o tarball roda". Independe deste ADR.
2. Remover órfãos e a definição duplicada de `_SECURITY_MD_WITHOUT_GITHUB`. Corrigir ou marcar os 9 descritores com `templates_path` inexistente.
3. Extrair as strings de `project.py` para `scaffold/templates/base/*.tmpl`, com snapshots iguais.
4. Mover os scripts de uso duplo para `scaffold/templates/runtime/`, com wrappers em `scripts/`, e ajustar Makefile, testes e `SCAN_ALLOWLIST`.
5. Separar as configs do repositório (`.claude`, `.github/copilot-instructions.md`, `.specify/templates`) das versões de distribuição.
6. Trocar o publish para `git ls-files` sobre `scripts/` e `scaffold/`, e fazer o upgrade reaplicar agents e templates GitHub.
7. Remover os symlinks de compatibilidade (`.github/templates/*`, `profile-descriptors`) depois de migrar os testes.

## Execução

| Fatia | Status |
|---|---|
| 1. Correção do publish | ✅ 24/11/2026 (`git ls-files`, teste "o tarball roda") |
| 2. Órfãos, constante duplicada, descritores quebrados | ✅ 25/11/2026 (ver abaixo) |
| 3. Strings de `project.py` → `scaffold/templates/base/*.tmpl` | ✅ 25/11/2026 (ver abaixo) |
| 4. Scripts de uso duplo → `scaffold/templates/runtime/` | ✅ 25/11/2026 (ver abaixo) |
| 5. Configs do repositório → versões de distribuição | ✅ 26/11/2026 (ver abaixo) |
| 6. Publish restrito + upgrade reaplica agents/templates GitHub | ✅ 26/11/2026 (ver abaixo) |
| 7. Remoção dos symlinks de compatibilidade | ✅ 26/11/2026 (ver abaixo) |

Fatia 2:
- **Constante**: removida a primeira definição de `_SECURITY_MD_WITHOUT_GITHUB`. Era idêntica à segunda, que é a que vale em runtime.
- **Docs internos e exemplos**: `scaffold/templates/docs/*.md` (4 docs internos) foi para `docs/reference/templates/`, e `objetivo/examples/` foi para `docs/reference/objetivo-examples/`.
- **Removidos**:
  - `speckit/specify-templates/`: cópias desatualizadas do `.specify/templates/`;
  - `project/ansible/` e o hook `ansible-lint`: nenhum perfil os declarava.
- **9 descritores** sem templates escritos foram marcados com `templates_status: pendente`:
  - o composer não tenta copiar esses templates;
  - o guia de perfil os mostra como "pendente";
  - `--validate` dá erro quando o `templates_path` não existe e a marca está ausente.
- **`typescript-next`**: saiu a entrada `sbom.json`, porque o arquivo é gerado por `make sbom`.

Fatia 3:
- **Extração**: 30 constantes de `project.py` (cerca de 1.670 linhas) viraram `scaffold/templates/base/**/*.tmpl`, carregadas por `lib/base_templates.py` (`load_base_template`).
  - Erros nomeados: `TemplateNotFoundError` (template ausente) e `InvalidTemplateNameError` (nome inválido).
  - Os nomes das constantes em `project.py` continuam os mesmos.
- **Placeholder único**: o estilo `{{NOME}}` é renderizado por `render()` em uma só passada. `@OWNER`/`OWNER` e `{profiles_section}`/`{git_remote_section}` foram convertidos.
- **Verificação byte a byte**: 3 projetos foram gerados antes e depois da mudança (programming/python/copilot com `--repo`, infrastructure/go/claude, analysis/other/both com `--repo`).
  - Os 441 arquivos ficaram idênticos, fora timestamps e `target_dir`.
  - As permissões também ficaram idênticas.
- **Layout**: as pastas espelham o destino, sem o ponto inicial. O `.gitignore` ganhou `!scaffold/templates/base/*/`, porque `secrets/` e `logs/` eram ignorados. Um teste garante que nenhum template fique ignorado.
- **Hooks**: `trailing-whitespace`/`end-of-file-fixer` ignoram `scaffold/templates/base/`, porque os bytes são contrato (o `Makefile.tmpl` não tem newline final).

Fatia 4:
- **Movidos com `git mv`**: 21 arquivos de uso duplo agora ficam em `scaffold/templates/runtime/scripts/`:
  - 8 libs de sessão e memória;
  - `session-manager`, `session-time-tracker`, `mem_*`, `create_memory_structure`, `test_memory_smoke`;
  - 4 shell scripts, `git-hooks/commit-msg` e `setup-branch-protection.py`.
- **Uso pelo repositório**: `scripts/<rel>` virou **symlink relativo** para o arquivo real. Foi escolhido symlink, e não wrapper, porque `__file__` e `BASH_SOURCE` não são resolvidos, então a raiz continua correta.
- **Conjunto autocontido**: os arquivos só importam libs do próprio conjunto (verificado por AST).
- **Código**: `project.RUNTIME_SCRIPTS_DIR` e `RUNTIME_FILES` centralizam a lista. As funções de cópia leem do runtime.
- **Formatação**: black/ruff formataram 4 arquivos que nunca tinham passado pelo hook. O AST ficou idêntico, exceto `f"..."` sem placeholder que virou `"..."`, com a mesma saída.
- **Verificação**: os projetos gerados ficaram idênticos à linha de base, inclusive tipo e permissão de arquivo, sem nenhum symlink vazado. A exceção são esses 4 arquivos formatados.
- **Bug no publish**: a eliminação de duplicatas pelo caminho resolvido descartava o alvo dos symlinks. Ver `docs/bugs/BUG-publish-symlink-sem-alvo.md`.

Fatia 5:
- **Novas fontes de distribuição** (cópias independentes, sem symlink para o repo):

  | Antes (repositório) | Agora (`scaffold/templates/`) |
  |---|---|
  | `.claude/commands/*.md` | `claude/commands/` |
  | `.claude/skills/<dir>/**` | `claude/skills/` |
  | `.github/copilot-instructions.md` | `copilot/copilot-instructions.md` |
  | `.copilot-rules.md` | `copilot/copilot-rules.md` |
  | `.specify/templates/*.md` | `speckit/templates/` |
  | `.github/ISSUE_TEMPLATE/*.md` | `base-configs/common/ISSUE_TEMPLATE/` |
  | `docs/guides/BRANCH_PROTECTION_SETUP.md` | `base-configs/common/BRANCH_PROTECTION_SETUP.md` |

  As duas últimas linhas não estavam na lista original, mas eram do mesmo tipo (arquivo do repo usado como template).
- **Por que cópia e não symlink**: o objetivo é que mudar `.claude/` ou `.specify/` do repo não altere os projetos gerados. Um symlink traria esse vazamento de volta. Além disso, o `.specify/` do repo é gerenciado pelo SpecKit.
- **Código**: `project.py` ganhou `_CLAUDE_TEMPLATES`, `_COPILOT_TEMPLATES` e `SPECKIT_UPSTREAM_TEMPLATES`. O `check-templates` e o `diff-template` (quando recebem só o nome) usam `SPECKIT_UPSTREAM_TEMPLATES` como upstream.
- **Publish**: as configs do repo saíram de `_INCLUDE_PATTERNS`.
- **Hooks**: `trailing-whitespace` e `end-of-file-fixer` também ignoram `scaffold/templates/claude/` e `scaffold/templates/speckit/templates/`. Cinco arquivos herdados do SpecKit têm espaços no fim de linha, e os bytes da saída são contrato (mesma regra de `base/` na fatia 3).
- **Teste novo** (`tests/test_templates_distribuicao_isolados.py`): uma árvore com só os arquivos versionados de `scripts/` e `scaffold/` gera o mesmo projeto que o repositório completo. Antes da mudança, a geração falhava nessa árvore.
- **Verificação**: os 3 projetos de referência (os mesmos da fatia 3) ficaram idênticos à linha de base: 438 arquivos com conteúdo, tipo e permissão iguais, fora timestamps e o diretório de destino.
- **Observação (comportamento que já existia)**: no plugin do Copilot (`ai/plugins/copilot.py`), `templates.generate_copilot_instructions` gera `.github/copilot-instructions.md` antes de `copy_copilot_instructions`.
  - Na criação, a cópia fica como `skipped`.
  - No upgrade com `--force`, a cópia sobrescreve o arquivo recém-gerado com a versão estática.

  Isso não foi alterado nesta fatia. Fica para avaliar na fatia 6, que trata do upgrade.
- **Revisão em 26/11/2026 ([ADR-006](ADR-006-speckit-somente-via-instalador.md))**: a parte do SpecKit
  desta fatia foi substituída. Os arquivos do SpecKit agora vêm só do `specify init`, e por isso:
  - foram removidos `claude/skills/`, `claude/commands/speckit.*` e `speckit/templates/`;
  - em `claude/commands/` ficam só os rituais `session-*`;
  - saiu `SPECKIT_UPSTREAM_TEMPLATES`;
  - a exclusão dos hooks voltou a valer só para `base/`.

Fatia 6:
- **Escopo do publish (ajuste à decisão 5, aprovado pelo dono do projeto em 26/11/2026)**: o tarball leva os arquivos versionados de `scripts/` e `scaffold/`, de forma recursiva, mais `pyproject.toml`, `uv.lock` e `README.md`.
  - Sem a declaração de dependências, quem extrai o pacote não tem como instalar `rich` e `pyyaml`. Com ela, `uv run --frozen scripts/scaffold.py` funciona direto no pacote extraído (verificado).
  - Saem tests, Makefile, pytest.ini, CHANGELOG, `.github/` (workflows e os prompts `speckit.*` obsoletos pelo ADR-005) e `scripts/tmp/`.
  - Entra `scaffold/setup/`, que fica sob `scaffold/`.
- **Upgrade**: passa a chamar `copy_custom_agents` e `copy_github_templates`, na mesma ordem da criação.
  - Arquivo ausente é recriado.
  - Arquivo editado não é tocado sem `--force`.
  - Nos agents vale o merge do BUG-16: as seções padrão são atualizadas e as seções customizadas são preservadas.
- **Bug corrigido**: no upgrade com `--force`, a cópia estática do `copilot-instructions.md` (as instruções do próprio scaffold) sobrescrevia o arquivo gerado para o projeto. A cópia e o template `copilot/copilot-instructions.md` foram removidos. Ver `docs/bugs/BUG-upgrade-force-sobrescreve-copilot-instructions.md`.
- **Testes novos**: `tests/test_publish_conteudo.py` e `tests/test_upgrade_reaplica_agents_github.py`. Os testes do IMP-30 que exigiam Makefile e prompts no tarball foram trocados por "inclui `uv.lock`" e "não inclui Makefile nem `.github/`".
- **Verificação**: os projetos gerados não mudaram (os 3 de referência ficaram idênticos à versão anterior). 2052 passed.

Fatia 7:
- **Removidos** os 11 symlinks de compatibilidade: `.github/templates/{common,<10 perfis>}` e `profile-descriptors`. O código de produção já lia `scaffold/profiles` e `scaffold/templates/project`; só testes, CI e docs usavam os caminhos antigos.
- **Migrados para os caminhos reais**:
  - 17 arquivos de teste e `tests/helpers/fake_project.py`: `scaffold/profiles`, `scaffold/templates/project/<perfil>` e `scaffold/templates/base-configs/common`;
  - `ci-template.yml` (validação dos descritores e checagem de SBOM), `Makefile` (`lint-yaml`) e `dependabot.yml` (npm do `typescript-next`);
  - docstrings de `composer.py`, `ui.py` e `list_profiles.py`; `README.md`, `QUICKSTART.md`, `PROFILE-DESCRIPTOR-SCHEMA.md`;
  - chaves `paths.*` de `.scaffold-config*.json`, que nenhum código lê, mas documentam o layout.
- **SKILL.md** de `python-fastapi`, `python-flask` e `typescript-next`: o link `../../profile-descriptors/<perfil>.yaml` estava quebrado tanto no repo quanto no projeto gerado (`.github/skills/<perfil>/`). Virou a referência em texto `scaffold/profiles/<perfil>.yaml`. É a única mudança na saída, e só nesses três perfis da camada 2.
- **Mantido**: a entrada `^\.github/templates/` da allowlist do `.gitleaks.toml`, porque a varredura do histórico (`make secrets-scan`) ainda passa por commits em que os templates moravam lá.
- **Teste novo** (`tests/test_sem_symlinks_compat.py`): os caminhos antigos não existem e nenhum arquivo ativo os cita. Documentos históricos (CHANGELOG, TODO, bugs, debates, ADRs) ficam fora da checagem.
- **Verificação**: os 3 projetos de referência ficaram idênticos à saída da fatia 6. 2055 passed.

Decisão 6 (`.copilot-shared` → conteúdo versionado), revisão de 16/12/2026:
- **O que faltava**: a fatia 5 criou `scaffold/templates/copilot/copilot-rules.md`, mas o plugin Copilot continuou chamando `links.setup_symlinks`. Onde o `.copilot-shared` existia, o projeto recebia um symlink para o arquivo externo, e a cópia versionada era pulada. A saída dependia da máquina.
- **Bug achado junto**: a consolidação do `--upgrade` gravava através desse symlink e misturava, no arquivo compartilhado, as regras específicas de vários projetos. Ver `docs/bugs/BUG-copilot-rules-consolidacao-escreve-no-shared.md`.
- **Decisão do dono do projeto (16/12/2026)**: concluir a decisão 6. A versão do repositório é a única fonte. O conteúdo externo foi comparado antes: as seções genéricas eram mais antigas que as do repositório, e o resto eram regras de outros projetos. Nada dele entrou no template.
- **Fatia A** (correção): sem symlink na criação nem no upgrade. A migração `detach_shared_copilot_rules` troca o symlink pela cópia (backup só se o alvo estiver dentro do projeto; o alvo externo não é alterado nem copiado — revisão de 16/12/2026). A consolidação não grava mais através de symlink.
- **Fatia B** (limpeza, ✅ 16/12/2026): `ProjectConfig.shared_dir`, `links.py`, o flow de verificação de links, a pergunta interativa e os ganchos de configuração dos plugins, a opção "[2] Verificar Links" do menu, `paths.shared_dir` no estado gravado, os 4 alvos do Makefile e os scripts de `scaffold/setup/` foram removidos. Para não quebrar quem já usa, `--shared-dir`, `shared_dir` no `--config` e o comando `check` continuam aceitos, sem efeito e com aviso de obsoleto no stderr. Estados antigos com `paths.shared_dir` continuam legíveis.

## Pontos para decisão do usuário (resolvidos em 25/11/2026)
- Aprovar a estrutura-alvo, em especial `runtime/` e o uso de wrappers no lugar de duplicação.
- Confirmar `{{NOME}}` como o placeholder único.
- Confirmar que a fatia 1 (correção do publish) pode ser feita antes da aprovação deste ADR.
