# Changelog

Todas as alterações notáveis neste projeto serão documentadas neste arquivo.

O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/),
e este projeto adere ao [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Não lançado]

## [0.1.3] - 2026-12-14

### Corrigido
- `convert` sem o extra `analysis` sai com código 1 e a instrução de instalação, sem traceback: a falta do extra volta a ser `ImportError`, que o `convert` e o `pipeline` do SDK tratam.

## [0.1.2] - 2026-12-11

### Alterado
- Pisos das dependências corrigidos para as menores versões com as quais a suíte passa (`duckdb>=1.4.2`, `polars>=1.34.0`). O CI passa a testar também o piso (`lowest-direct`).

## [0.1.1] - 2026-12-11

### Corrigido
- A reconferência semanal deixava de acontecer: a conferência era carimbada ao fim da coleta e a comparação com a janela de 7 dias não perdoava a duração da coleta nem o atraso do agendador. Agora o carimbo é o instante em que a consulta da entrada começou e toda janela tem folga de 6 horas.
- A conferência de um período do ano corrente que a fonte ainda não publicou (sem nenhuma linha) se repetia, com as 54 consultas, a cada execução. Agora ela fica anotada em um arquivo oculto e pequeno ao lado do bruto (sem dado e sem arquivo vazio no lake) e a janela de frescor vale para ela; a entrada segue pendente de publicação e é reconferida quando a janela vence.
- As reconferências dos anos fechados (janela de 30 dias) venciam todas juntas depois da primeira carga, concentrando a coleta numa só execução. Cada entrada agora soma à janela um deslocamento fixo, derivado do seu identificador, de até 15% para mais ou para menos.

## [0.1.0] - 2026-12-09

### Adicionado
- Versão inicial do pacote `siconfi-fetcher` (`quantilica siconfi`).
- Coleta pela API do Tesouro Nacional, a uma requisição por segundo (política de host do `quantilica-core`, sem disjuntor), com paginação de 5.000 itens, nova tentativa em queda de conexão e 502 e pausa do host inteiro em 429.
- Fase 1, em `sync`: `entes`, `extrato-entregas`, `dca`, `rreo` (por bimestre) e `rgf` (por quadrimestre e poder) de estados, Distrito Federal e capitais (54 entes).
- `backfill --msc`: carga histórica da Matriz de Saldos Contábeis (`msc-movimento` e `msc-saldo-inicial`), com checkpoint por (ente, ano, mês, classe), retomada sem repetir nem duplicar linha, parada limpa em `SIGTERM` e `SIGINT`, fatias com `--ate` e `--max-minutos` e ordem dos 54 entes primeiro e depois dos municípios por população.
- O bruto é o JSONL que a API devolveu, sem tirar campo; uma versão nova só é gravada quando o conteúdo muda, e a conferência sem mudança fica anotada no manifesto da versão vigente.
- Conversor do lake Hive Parquet (extra `analysis`) com `inventory()` para os sete datasets; `entes` fica sem `ano=` (retrato sobrescrito).
- Documentação dos dados em `docs/` (uma página por dataset).
