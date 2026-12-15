<!-- Criado em: 15/12/2026 15:18 -->
<!-- Modificado em: 15/12/2026 15:18 -->

# BUG: o `--upgrade` não levava a correção de segurança do `sanitize.py` aos projetos antigos

- **Data**: 15/12/2026
- **Contexto**: validação do `--upgrade` em projetos gerados por versões antigas
  ([relatório](VALIDACAO-upgrade-projetos-antigos-2026-12-15.md), achado 1).
- **Arquivos**: `scripts/lib/project.py` (`_copy_file`), `scaffold/templates/runtime/`.
- **Gravidade**: segurança (P0).
- **Status**: ✅ corrigido

## Sintoma
A versão de `scripts/lib/sanitize.py` que grava secrets no log ([BUG anterior](BUG-sanitize-report-vaza-secrets.md),
corrigido no PR #75) continuava nos projetos antigos depois do `--upgrade`:
- 3 de 5 versões antigas do scaffold testadas;
- 3 de 4 cópias de projetos reais.

O mesmo acontecia com os outros arquivos de runtime (`memory.py`, `git_validators.py`, `mem_*.py`,
`commit-msg`, `setup-branch-protection.py`...).

## Causa
`_copy_file` trata todo arquivo existente com conteúdo diferente do upstream como **drift**. Sem `--force`,
nada é atualizado. Ele não distingue "o usuário editou o arquivo" de "o arquivo é uma versão antiga que o
próprio scaffold publicou".

## Correção
- Manifesto novo `scaffold/templates/runtime/versoes-conhecidas.json`, com o sha256 de todas as versões já
  publicadas de cada arquivo de runtime (histórico do git, no caminho atual e no antigo `scripts/<rel>`).
- `_copy_file`: se o arquivo do projeto bate com uma versão publicada, ele é atualizado sozinho, com backup
  (`status=created`, mensagem "versão anterior do scaffold atualizada"). Se não bate, o usuário o editou e
  continua drift.
- Manifesto ausente ou ilegível → comportamento antigo (drift).
- Gerador `scripts/gerar_versoes_runtime.py` (`make runtime-hashes`). O manifesto só cresce.
- Testes em `tests/test_runtime_versoes_conhecidas.py`. Um deles exige que a versão atual de cada arquivo
  esteja no manifesto: quem mudar um arquivo de runtime precisa rodar `make runtime-hashes`.

## Validação
Nas cópias de teste, 10 de 11 projetos ficaram com o `sanitize.py` corrigido após o upgrade. A exceção é o
`personal-finance`, que editou o arquivo no próprio repositório (commit `43a060f`), então continua drift de
propósito.

## Ação recomendada
- Projetos com o `sanitize.py` editado à mão: aplicar a correção de `get_security_report` manualmente.
- Se algum log de projeto contém o relatório antigo, considere comprometidos os secrets que aparecem ali e
  rotacione as credenciais.
