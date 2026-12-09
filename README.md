# siconfi-fetcher

[![CI](https://github.com/Quantilica/siconfi-fetcher/actions/workflows/test.yml/badge.svg)](https://github.com/Quantilica/siconfi-fetcher/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)

Coletor e conversor Lake Hive para dados abertos de **Tesouro Nacional - SICONFI (finanças de estados e municípios)** (`siconfi`), parte do ecossistema [Quantilica](https://quantilica.com).

## Instalação

### Via CLI Quantilica (recomendado)

```bash
quantilica install siconfi
```

Para instalar com suporte à conversão Parquet Lake:

```bash
quantilica install siconfi --extra analysis
```

### Como biblioteca Python

```bash
uv add siconfi-fetcher --index https://index.quantilica.com/simple/
```

Com o extra de análise analítica:

```bash
uv add 'siconfi-fetcher[analysis]' --index https://index.quantilica.com/simple/
```

### Verificar a procedência

Os wheels e sdists das releases têm atestação de build (SLSA, assinada pelo workflow de release deste repositório). Para conferir um arquivo baixado:

```bash
gh attestation verify <arquivo>.whl --repo Quantilica/siconfi-fetcher
```

## O que baixa

A fonte é a API do Tesouro Nacional (`apidatalake.tesouro.gov.br`), que limita o uso a uma requisição por segundo e a 5.000 itens por página. O pacote coleta a **fase 1** (estados, Distrito Federal e capitais, 54 entes) e a carga histórica da **MSC**:

| Dataset | O que é | Como sai |
|---|---|---|
| `entes` | Os 5.598 entes da Federação, com população e CNPJ | `sync` |
| `extrato-entregas` | O que cada ente entregou, com situação e data | `sync` |
| `dca` | Declaração de Contas Anuais | `sync` |
| `rreo` | Relatório Resumido da Execução Orçamentária, por bimestre | `sync` |
| `rgf` | Relatório de Gestão Fiscal, por quadrimestre e poder | `sync` |
| `msc-movimento` | Matriz de Saldos Contábeis: movimento de cada mês | `backfill --msc` |
| `msc-saldo-inicial` | Matriz de Saldos Contábeis: saldo inicial de janeiro | `backfill --msc` |

O dicionário de variáveis de cada dataset está em [`docs/`](docs/README.md).

## Uso via CLI

```bash
# Listar o que o pacote publica (com o baixável marcado)
quantilica siconfi list

# Verificar o que está desatualizado (sem requisição à fonte)
quantilica siconfi check

# Coletar a fase 1 (entes, extrato, DCA, RREO e RGF de estados, DF e capitais)
quantilica siconfi sync -o /data/siconfi

# Converter o acervo bruto para o Universal Hive Parquet Lake
quantilica siconfi convert -i /data/siconfi -o /data/lake
```

### Carga histórica da MSC

A MSC pede ~872 consultas por ente (de 2019 até hoje), ~4,9 milhões para os 5.598 entes: ao limite de uma por segundo, cerca de 57 dias. Por isso ela tem comando próprio, que roda em fatias e retoma de onde parou:

```bash
# Os 54 entes primeiro, depois os municípios do mais populoso ao menos populoso
quantilica siconfi backfill --msc -o /data/siconfi --max-minutos 120

# Até as 06:00 (horário local)
quantilica siconfi backfill --msc -o /data/siconfi --ate 06:00

# Só alguns entes e anos
quantilica siconfi backfill --msc -o /data/siconfi --ente 35 --ente 3550308 --ano-inicio 2024
```

- O estado fica em `<saída>/.backfill/`: um jornal por (ente, ano) com uma linha por consulta concluída (ente, ano, mês, classe e tipo de valor) e o `msc.json` com os (ente, ano) já fechados. Uma morte no meio da gravação deixa no máximo a consulta em andamento por refazer; nenhuma linha se repete.
- `SIGTERM` e `SIGINT` interrompem limpo. Saída 0 para carga completa, fatia terminada e `SIGTERM`; 130 para `SIGINT`; 1 se sobrou falha ou a fonte ficou fora do ar (cinco grupos seguidos falhando).
- Só baixa o movimento mensal (`period_change`) e o saldo inicial de janeiro; saldo inicial e final dos demais meses saem da soma acumulada do movimento.
- `SICONFI_API_URL` troca o endereço da API (usado nos testes).

## Licença

Distribuído sob licença MIT. Consulte [LICENSE](LICENSE) para mais detalhes.
