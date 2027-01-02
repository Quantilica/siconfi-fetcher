# Changelog

Todas as alterações notáveis neste projeto serão documentadas neste arquivo.

O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/),
e este projeto adere ao [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [0.4.0] - 2027-01-01

### Descontinuado

- **`bruto.comprimir` emite `DeprecationWarning` quando usado** (importar não avisa) e será removido na próxima versão MAJOR. Use `gzip.GzipFile(mode="wb", mtime=0, compresslevel=6)`, que dá os mesmos bytes.

## [0.3.1] - 2027-01-01

### Alterado

- **O que era cópia local passa a vir do `quantilica-core` e do `quantilica-analytics` (kit do fetcher).** `cli.py` usa `load_host_app`/`standalone_main`; o `convert` do plugin vem de `lazy_lake_convert`; `contrato()` e a mensagem de erro em uma linha usam `load_packaged_contract` e `one_line` do `quantilica-analytics`. Os testes de molde (identidade, CLI autônoma, `convert` sem o extra e documentação) viram uma classe de `quantilica.core.testing`; o que é próprio da fonte continua nos testes daqui. Nada muda na saída dos comandos; a CLI autônoma deixa de alterar `sys.argv`. Os pisos sobem para `quantilica-core>=0.45.0` e `quantilica-analytics>=0.25.0`.

## [0.3.0] - 2026-12-27

### Corrigido
- **`backfill --msc`: o ano só é dado por encerrado depois da janela de reenvio dos últimos meses.** A carga fechava o ano (apagava o jornal e o punha no `msc.json`) assim que ele terminava no calendário. Rodada em janeiro, fechava o ano anterior com novembro e dezembro ainda vazios e nunca mais os consultava, embora o vazio de um mês com menos de 90 dias seja tratado como "ainda não entregue". Agora o ano só fecha depois que dezembro passou de 90 dias (`ano_encerrado`: mais de 90 dias depois de 31 de dezembro); até lá o grupo fica em aberto e só as consultas vazias recentes voltam a ser feitas. Os 90 dias são o padrão do coletor, ajustável por `--dias-de-reenvio`, e não um prazo normativo de entrega.
  - Cada registro do jornal passa a guardar o instante da consulta (chave `d`), e um vazio só é definitivo se foi consultado mais de 90 dias depois do fim do mês: uma consulta feita cedo demais não encerra a unidade só porque o tempo passou. Registro sem `d` (jornal da versão anterior) vale como definitivo apenas em ano já encerrado, então os anos antigos não geram consulta nova. O formato do `msc.json` não muda e a versão anterior ainda lê os jornais (ignora a chave extra).
  - Unidade vazia consultada há menos de 24 horas não é consultada de novo (`--intervalo-reconsulta-horas`), e o grupo em aberto só é consolidado de novo se ganhou linha (uma marca `<ente>_<ano>.consolidado` fica ao lado do jornal e some com ele).
  - Novo `--dias-de-reenvio` (padrão 90). Valor abaixo de 60 exige `--aceitar-prazo-curto`, porque o grupo fechado não reabre. O valor em uso aparece na linha de início e no `metadata` do bruto consolidado.
- **Virada de ano: o período do ano que acabou de fechar e que a fonte ainda não publicou não é mais erro.** O RREO do 6º bimestre e o RGF do 3º quadrimestre de 2026 só aparecem na API em fins de janeiro de 2027 (prazo legal de 30 dias; em 2025 as primeiras entregas entraram em 27 e 30/01/2026 e parte chegou até maio), e a DCA de 2026 em abril de 2027 (prazo de 30 de abril; primeiras entregas de 2025 em 17/04/2026). Antes, a regra `ano >= ano corrente` deixava esses períodos de fora da lista de "a publicar" na virada, e a resposta com zero linhas fazia o `sync` falhar com "zero linhas para um período já fechado". Agora o catálogo marca `pending_publication` até o prazo legal mais 30 dias de folga (`catalog.a_publicar`), e o `sync` usa a mesma regra: zero linhas dentro desse prazo fica anotado como "sem-linhas" e é reconferido pela janela de 7 dias; passada a folga, volta a ser erro. O catálogo não muda de entradas nem de identificadores; só a marca `pending_publication` aparece mais tempo. Nada é reconvertido.
- **O catálogo e o `sync` passam a contar o mesmo dia.** O `sync` usa o relógio UTC e `list_datasets` (sem `hoje=`) usava a data local; entre 21h e 24h (Brasília) de 31/12 um dizia 2027 e o outro 2026. `list_datasets` e `ano_corrente` usam agora o mesmo relógio UTC (`constants.hoje_utc`). O `backfill --msc` mantém a data local de propósito: ela entra nos nomes dos arquivos do bruto e não deve mudar entre execuções de uma mesma carga.

## [0.2.0] - 2026-12-23

### Adicionado
- **Contrato de colunas por dataset** (`src/siconfi_fetcher/contratos/<dataset_id>.columns.toml`, empacotado com o fetcher e lido por `siconfi_fetcher.lake.contrato()`): nomes descritivos, chave na fonte, tipo, formato, descrição e unidade de cada coluna dos sete datasets. A tabela Variáveis das páginas em `docs/datasets/` passa a derivar dele.

### Alterado
- Colunas opcionais da MSC que o bruto não traz (`financeiro_permanente`, `divida_consolidada`, função, natureza, fonte de recursos) deixam de ser gravadas como coluna nula: ficam fora do Parquet e listadas em `quantilica.missing_columns` no rodapé (comportamento do `quantilica-analytics` 0.24.0, piso do extra `analysis`). Os Parquets de um mesmo dataset podem passar a ter colunas diferentes; leia com união por nome.
- **BREAKING (para quem lê o lake): o Parquet passa a ser tipado e os nomes das colunas mudam** (`contract_version` 2, `quantilica.schema_version` 2). Exemplos: `cod_ibge` → `codigo_ente_ibge` (texto), `exercicio` → `ano` (`int32`; nos datasets particionados a coluna sai do arquivo e vem da partição), `instituicao` → `nome_instituicao`, `conta` → `nome_conta`, `cod_conta` → `codigo_conta`, `rotulo` → `rotulo_anexo`, `coluna` → `coluna_anexo`, `co_poder` → `poder`, `uf` → `sigla_uf`, `regiao` → `sigla_regiao`, `capital` → `e_capital` (lógico), `data_status` → `data_hora_status` (instante em UTC) e `data_referencia` → `data_fim_mes_referencia` (`date`: o último dia do mês de referência), `mes_referencia` → `mes`, `entrada_msc` → `numero_entrada_msc`, `conta_contabil` → `codigo_conta_contabil`, `poder_orgao` → `codigo_poder_orgao` e `funcao`, `subfuncao`, `fonte_recursos`, `natureza_despesa` e `natureza_receita` ganham o prefixo `codigo_`. Os inteiros viram `int32`, `valor` vira `decimal(18,2)` na DCA e `float64` no RREO, no RGF e na MSC, e `ano_inscricao` vira inteiro. O mapa completo de nomes, antigo para novo, está em `docs/datasets/<dataset>.md` (tabela Variáveis, colunas *Coluna no lake* e *Na fonte*). **Para quem atualiza:** um lake gerado por versões anteriores precisa ser reconstruído (`convert --force` não basta: misturaria colunas antigas e novas); apague os Parquet do dataset no lake e rode `quantilica siconfi convert -i <diretório do bruto> -o <diretório do lake>`. Consultas, visões e tabelas derivadas sobre as colunas e os tipos antigos precisam ser migradas.
- Uma chave do JSON que o contrato não declara faz a conversão do arquivo falhar, com o nome da coluna na mensagem; antes ela entrava como coluna de texto. As colunas da MSC que só alguns endpoints trazem passam a ser opcionais no contrato (nulas quando faltam), no lugar da lista `COLUNAS_DECLARADAS`.
- `data_referencia` da MSC (`msc-movimento` e `msc-saldo-inicial`) é lida como `date` com o formato `ymd_zero` do contrato, no lugar de `timestamp_utc`: a fonte a grava como `2019-01-31T00:00:00Z` e a hora é sempre zero nos 5.386.807 registros do bruto; uma hora diferente de zero derruba o arquivo, em vez de ser truncada. O nome passa a `data_fim_mes_referencia` (`data_referencia` é nome de fonte no glossário, e a data é o último dia do mês, não a `competencia`). `contract_version` desses dois contratos sobe para 3.
- A mensagem de erro de conversão de um arquivo passa a ter todas as linhas do erro do motor (antes, só a primeira), para que a coluna que falhou apareça.

### Removido
- `INT_COLUMNS`, `FLOAT_COLUMNS`, `MSC_COLUNAS`, `COLUNAS_DECLARADAS` e o parâmetro `dataset` de `quadro()` de `siconfi_fetcher.lake`: o contrato substitui as listas.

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
