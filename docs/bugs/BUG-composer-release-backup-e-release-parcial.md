<!-- Criado em: 16/12/2026 16:53 -->
<!-- Modificado em: 16/12/2026 16:53 -->

# BUG — composer apagava backup anterior; release ficava pela metade

**Encontrado em:** 16/12/2026, na fase 2 (passo 4) do plano de conclusão, ao escrever os testes de falha de `scripts/lib/composer.py` e `scripts/lib/release.py`.
**Testes:** `tests/test_composer_release_falhas.py` (27 testes).
**Status:** corrigido.

## 1. `--update-profile-files` apagava um backup anterior

**Sintoma:** com `force=True`, o `ProfileComposer._apply_profile` copiava o arquivo do usuário sempre para `<arquivo>.backup`. Se já existisse um `<arquivo>.backup` diferente (de uma atualização anterior), ele era sobrescrito e perdido.

**Correção:** o backup usa `caminho_backup()` de `scripts/lib/backup.py`, que mantém o nome `<arquivo>.backup` quando é seguro e, se houver um backup diferente, grava `<arquivo>.<AAAAMMDD-HHMMSS>.backup`. O composer guarda o caminho real em `self._backups`, e o `_rollback` restaura desse caminho.

**Teste:** `test_force_nao_apaga_backup_anterior`.

## 2. `--release` fechava o CHANGELOG antes de validar o `config.py`

**Sintoma:** a etapa 3 gravava o `CHANGELOG.md` (fechando `[Unreleased]`) e só depois a etapa 4 verificava o `scripts/lib/config.py`. Sem o `config.py`, ou sem `SCAFFOLD_VERSION` nele, a release falhava com o CHANGELOG já alterado.

**Correção:** `run_release` valida antes de gravar qualquer arquivo: a estrutura do CHANGELOG (`_unreleased_body`), a existência do `config.py` e o padrão `SCAFFOLD_VERSION`. As validações do `--dry-run` e do fluxo real passam a ser as mesmas.

**Teste:** `test_release_config_invalido_nao_fecha_o_changelog` (4 casos).

## 3. Data da release vinha do relógio do sistema

**Sintoma:** `date.today()` usa o fuso do sistema, que é UTC no CI. Uma release feita depois das 21:00 em São Paulo saía com a data do dia seguinte.

**Correção:** `_data_release()` calcula a data em `America/Sao_Paulo`.

**Teste:** `test_data_da_release_usa_america_sao_paulo`.

## 4. Falha no `git tag` não dizia o que já tinha mudado

**Sintoma:** quando o `git tag` falhava, o CHANGELOG, o `config.py` e o tarball já tinham sido gerados, e a mensagem dizia só "git tag falhou: …". Também quebrava com `AttributeError` se o `stderr` viesse `None`.

**Correção:** a mensagem diz que o `CHANGELOG.md` e o `scripts/lib/config.py` já foram alterados e mostra o `git checkout -- …` para desfazer.

**Teste:** `test_release_falha_na_tag_avisa_que_os_arquivos_mudaram`.

## Cobertura

| Módulo | Antes | Depois |
|---|---|---|
| `scripts/lib/composer.py` | ≈82% | 98,45% |
| `scripts/lib/release.py` | ≈69% | 97,69% |
| Total `scripts/lib` | 88,25% | 89,30% |

Catraca (`COV_MIN` no `Makefile` e `--cov-fail-under` no CI): 88 → 89.

## Fica para depois

- `scripts/lib/flows/release.py` (60%) e `template_diff.py`: próximas lacunas para chegar aos 90%.
