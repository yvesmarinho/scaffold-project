<!-- Criado em: 04/12/2026 16:54 -->
<!-- Modificado em: 04/12/2026 16:55 -->

# BUG — `session-time-tracker`: duração acima de 24 h e fim da sessão órfã

Encontrados na análise do histórico real (`cmdb-platform/.session-time/history.csv`, 13 sessões de maio a julho de 2026), no debate 2.1 da fase 11 do obsidian-claude-system.

## Sintoma

1. **Duração acima de 24 h some.** Uma sessão de 24/05/2026 12:09 a 25/05/2026 12:13 ficou gravada como `00:03:33`, e uma de 26/06 a 02/07 (6 dias) como `01:29:13`.
2. **Sessão esquecida fechada na hora errada.** Uma sessão sem `stop`, detectada como órfã no `start` de outro dia, era fechada com o fim igual ao momento desse novo `start`. Foi isso que gerou as sessões de mais de 24 h do item 1.

## Causa raiz

1. `_format_duration` usava `timedelta(...).seconds`, que é só a parte abaixo de um dia: os dias eram descartados.
2. `_force_finish_orphan` usava `_iso_now()` como fim da sessão e da pausa aberta.

## Correção

1. `_format_duration` calcula as horas a partir do total de segundos, então as horas passam de 24 (ex.: `26:03:33`, `145:29:13`). O formato `HH:MM:SS` da coluna do CSV se mantém. Duração negativa levanta `ValueError`.
2. `_orphan_end(state)` estima o fim, porque o rastreador não registra atividade. Decisão do usuário em 04/12/2026:
   - **com pausa aberta:** fim no início da pausa; a pausa não conta;
   - **sem pausa aberta:** 23:59:59 do dia, em America/Sao_Paulo, em que a sessão começou;
   - **retomada depois da meia-noite:** prevalece, porque a sessão evidentemente continuou.
   - O fim estimado é marcado com a entrada `fim_estimado` em `pause_details`, para não mudar o esquema do CSV, que o `stats` lê com `DictReader`. O estado ganha `end_estimated: true`.

`scripts/session-time-tracker.py` é um link simbólico para `scaffold/templates/runtime/scripts/session-time-tracker.py`, então a correção vale para o próprio repositório e para os projetos gerados. Os projetos já gerados recebem a correção no próximo `scaffold upgrade`.

## Compatibilidade

- Os históricos antigos não são reescritos. As durações erradas já gravadas continuam como estão (decisão 7.2 da fase 11: dados antigos ficam onde estão).
- `start_time` com `Z` legado continua aceito; o dia do fim estimado é o dia local de São Paulo.

## Verificação

`tests/test_bug_tracker_duracao_orfa.py` tem 13 testes, rodados contra os dois caminhos do rastreador (26 execuções). Cobrem:
- 24 h, 24 h 3 min 33 s e 6 dias;
- duração negativa;
- órfã sem pausa, com pausa aberta, com retomada depois da meia-noite e com início em UTC legado;
- remoção do estado;
- órfã sem início, que é recusada sem gravar no CSV.

Na fase vermelha, os 8 casos dos bugs falharam nos dois caminhos. A suíte completa tem 2.108 testes passando.
