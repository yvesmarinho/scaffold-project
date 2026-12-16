<!-- Criado em: 16/12/2026 16:02 -->
<!-- Modificado em: 16/12/2026 16:02 -->

# BUG — upgrade/project: quatro falhas de borda achadas pelos testes da fase 2

**Status:** 4 corrigidos e 1 registrado para a fase 3 (16/12/2026) · **Achado por:** testes da fase 2, passo 4, do plano de conclusão (`tests/test_flow_upgrade_ramos.py`, `tests/test_project_falhas_io.py`)

## Corrigidos (cada um com teste vermelho antes da correção)

1. **Prompt de divergência de path sem terminal** (`flows/upgrade.py`): sem `--ci` e com o
   stdin fechado, o `Prompt.ask` quebrava com traceback de `EOFError` (visto no
   `python-n8n-collector` em 16/12/2026). Agora `EOFError`/`KeyboardInterrupt` cancelam o
   upgrade sem gravar, com mensagem que indica o `--ci`.
2. **`upgrade --json` com divergência de path** (`flows/upgrade.py`): o aviso
   "DIVERGÊNCIA DE PATHS" saía no stdout antes do JSON e quebrava o parse. Em `--json` o
   aviso não é impresso; o path segue sendo atualizado automaticamente.
3. **`_copy_file` com `--force`** (`project.py`): a cópia de backup ficava fora do
   `try`; uma falha (disco cheio, permissão) levantava `OSError` e derrubava o upgrade
   inteiro. Agora devolve status `error` e não sobrescreve o arquivo.
4. **`_patch_objetivo_yaml`** (`project.py`): com `success_statement` em bloco (`|`/`>`),
   o `docstyle` era inserido logo após a primeira linha, no meio do bloco, e o
   `objetivo.yaml` ficava inválido. Agora entra depois das linhas de continuação.

## Registrado para a fase 3 (teste `xfail` estrito)

5. **Upgrade não idempotente:** dois upgrades seguidos do mesmo projeto ainda "criam/atualizam"
   arquivos no segundo: `.git-hooks/pre-commit.secrets` sai como `updated` em todo upgrade e
   o `.copilot-rules-<projeto>.md` é recriado depois da consolidação (que o remove), gerando
   nova consolidação e novo backup no upgrade seguinte.
   `test_segundo_upgrade_diz_que_esta_atualizado` passa a acusar quando for corrigido.
