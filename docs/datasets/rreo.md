---
dataset:
  id: rreo
  fonte: siconfi
  titulo: "Relatório Resumido da Execução Orçamentária (RREO)"
  resumo: "Uma linha por conta e coluna dos anexos do RREO de um bimestre, por ente."
  orgao: Secretaria do Tesouro Nacional (STN/MF)
  pagina_oficial: https://siconfi.tesouro.gov.br
  licenca: "A API do Tesouro não declara licença nem termos de uso; os dados são públicos pela Lei 12.527/2011 (LAI) e o Decreto 8.777/2016 (conferido em 2026-12-09)"
  periodicidade: "bimestral (seis por ano; retificações podem chegar depois)"
  cobertura: {inicio: "2015", fim: em-curso}
  unidade: "um valor de (anexo, conta, coluna) de um ente num bimestre"
  granularidade: {espacial: "ente (recorte de 54 entes na fase 1)", temporal: "bimestre"}
  formato_bruto: "JSONL gzip (`.jsonl.gz`): uma linha por item da API, exatamente como veio (campos e valores sem alteração), ordenadas pelo texto da linha; o gzip não leva data, então o mesmo dado dá os mesmos bytes"
  lake: {estado: convertido, particoes: [ano, periodo], chave: [cod_ibge, anexo, rotulo, coluna, cod_conta, conta], colunas: 14}
  unidades_de_medida: {valor: "R$ (R$ e percentuais na mesma coluna: ver Cuidados de uso)", exercicio: "ano", populacao: "habitantes"}
  dados_pessoais: nenhum
  eras: []
  revisado_em: 2026-12-09
  versao_fetcher: 0.1.0
---

# Relatório Resumido da Execução Orçamentária (RREO)

## Resumo

O RREO acompanha a execução do orçamento a cada bimestre: balanço orçamentário (Anexo 01), despesa por função e subfunção (02), receita corrente líquida (03), resultado previdenciário (04), resultados nominal e primário (06), restos a pagar (07), manutenção e desenvolvimento do ensino (13) e ações e serviços de saúde (14).

## Ficha técnica

<!-- gerado:ficha -->

| Campo | Valor |
|---|---|
| Dataset | `siconfi/rreo` |
| Órgão | Secretaria do Tesouro Nacional (STN/MF) |
| Página oficial | https://siconfi.tesouro.gov.br |
| Licença | A API do Tesouro não declara licença nem termos de uso; os dados são públicos pela Lei 12.527/2011 (LAI) e o Decreto 8.777/2016 (conferido em 2026-12-09) |
| Periodicidade | bimestral (seis por ano; retificações podem chegar depois) |
| Cobertura | 2015 a em-curso |
| Unidade (uma linha) | um valor de (anexo, conta, coluna) de um ente num bimestre |
| Granularidade | espacial: ente (recorte de 54 entes na fase 1); temporal: bimestre |
| Formato bruto | JSONL gzip (`.jsonl.gz`): uma linha por item da API, exatamente como veio (campos e valores sem alteração), ordenadas pelo texto da linha; o gzip não leva data, então o mesmo dado dá os mesmos bytes |
| Estado no lake | convertido |
| Partições | `ano`, `periodo` |
| Chave | `cod_ibge`, `anexo`, `rotulo`, `coluna`, `cod_conta`, `conta` |
| Colunas | 14 |
| Unidades de medida | `valor`: R$ (R$ e percentuais na mesma coluna: ver Cuidados de uso); `exercicio`: ano; `populacao`: habitantes |
| Dados pessoais | nenhum |
| Eras | nenhuma |
| Revisado em | 2026-12-09 |
| Versão do fetcher | 0.1.0 |

## Origem e coleta

- **Origem:** `https://apidatalake.tesouro.gov.br/ords/siconfi/tt/rreo?an_exercicio=<ano>&nr_periodo=<bimestre>&co_tipo_demonstrativo=RREO&id_ente=<ente>`, uma consulta por ente, ano e bimestre.
- **No bruto:** `rreo_<ano>_bim<n>-estados-capitais@<AAAAMMDD>.jsonl.gz`, com os 54 entes da fase 1. O `RREO Simplificado` (municípios pequenos) não entra na fase 1.
- **Versões.** Carimbo é o dia da coleta; conteúdo idêntico ao da versão vigente não gera arquivo novo.
- **Frescor.** Exercício corrente e anterior: reconsultado depois de 7 dias; anos fechados: depois de 30 dias.

## Conteúdo

- Bimestre 3 de 2025 coletado em 2026-12-09: 157.122 linhas de 53 entes (27 estados e DF, 26 capitais; `esfera` `E` e `M`) em 8 anexos: `RREO-Anexo 01` (27.688), `02` (77.579), `03` (21.889), `04` (7.396), `06` (10.300), `07` (6.257), `13` (1.936) e `14` (4.077).
- A API devolve de 2015 em diante; 2013 e 2014 voltam vazios.
- Há valores negativos (1.376 linhas).

## Variáveis

| Coluna no lake | Na fonte | Tipo | Descrição | Unidade / códigos | Período |
|---|---|---|---|---|---|
| `exercicio` | `exercicio` | inteiro | Exercício (ano) de referência | AAAA | todo |
| `demonstrativo` | `demonstrativo` | texto | Tipo de demonstrativo; só `RREO` na fase 1 | `RREO` | todo |
| `periodicidade` | `periodicidade` | texto | Periodicidade do relatório | `B` bimestral | todo |
| `instituicao` | `instituicao` | texto | Nome da instituição que entregou (governo, prefeitura, assembleia, câmara, tribunal...) | texto | todo |
| `cod_ibge` | `cod_ibge` | texto | Código IBGE do ente | 1 (União), 2 dígitos (estado ou DF) ou 7 dígitos (município) | todo |
| `uf` | `uf` | texto | Sigla da UF do ente | AC...TO | todo |
| `populacao` | `populacao` | inteiro | População do ente usada pelo Tesouro no exercício | habitantes | todo |
| `anexo` | `anexo` | texto | Anexo do RREO | `RREO-Anexo 01`...`RREO-Anexo 14` | todo |
| `esfera` | `esfera` | texto | Esfera do ente | `E` estado ou DF, `M` município | todo |
| `rotulo` | `rotulo` | texto | Rótulo do bloco do anexo | `Padrão` e outros (12 valores em 2025-bim 3) | todo |
| `coluna` | `coluna` | texto | Coluna do anexo (previsão, realizado, percentual...) | texto; 104 valores no bimestre conferido | todo |
| `cod_conta` | `cod_conta` | texto | Código da conta do RREO | texto | todo |
| `conta` | `conta` | texto | Nome da conta | texto | todo |
| `valor` | `valor` | decimal | Valor da conta na coluna | R$, ou percentual nas colunas que começam com `%` | todo |
| `ano` | nome do arquivo bruto | inteiro | Ano do nome do arquivo bruto (igual a `exercicio`); é a partição | AAAA | todo |
| `periodo` | nome do arquivo bruto | texto | Bimestre do nome do arquivo bruto; é a partição. A coluna `periodo` da fonte tem o mesmo valor e não se repete dentro do arquivo | 1 a 6 | todo |

## No lake

- Dataset `siconfi/rreo`, particionado por `ano` e `periodo` (bimestre); um Parquet por bruto vigente.
- A coluna `periodo` da fonte coincide com a chave de partição em todas as linhas, então o lake a guarda só na pasta (`periodo=3`); `scan_dataset` a devolve como texto.
- O conversor lê só a versão vigente de cada bruto (a de carimbo mais novo) e pula o que o lake já tem pelo sha256 do bruto. Os campos numéricos da fonte (`valor`, `populacao`, `exercicio`, `periodo`) mantêm o tipo; os códigos e rótulos ficam como texto, inclusive os inteiros (`cod_ibge`, `cnpj`); a coluna só de nulos vira texto nulo. Nenhuma chave da fonte é descartada nem renomeada.

## Cuidados de uso

- **`valor` mistura reais e percentuais**: as colunas que começam com `%` (`% (b/a)`, `% Aplicado Até o Bimestre`) trazem razões; filtre por `coluna` antes de somar.
- **Há colunas acumuladas e colunas do período** (`Até o Bimestre (c)` e `No Bimestre (b)` na receita, `DESPESAS EMPENHADAS ATÉ O BIMESTRE (f)` e `DESPESAS EMPENHADAS NO BIMESTRE` na despesa): leia o nome da `coluna`.
- **Rótulos e colunas mudam entre anos** (anexos novos, colunas de ano como `2024` nas colunas do RGF e do RREO); compare anos só depois de conferir `anexo` e `coluna`.
- **Entes com `RREO Simplificado`** (municípios pequenos) não estão na fase 1.
- Conferido em 2026-12-09 com o fetcher 0.1.0 (lake = bruto: 157.122 linhas).

## Exemplos

```python
import polars as pl

rreo = pl.scan_parquet("lake/siconfi/rreo/**/*.parquet", hive_partitioning=True)
# Receita realizada até o bimestre 3 de 2025 (Anexo 01), por ente
rreo.filter(
    (pl.col("anexo") == "RREO-Anexo 01")
    & (pl.col("coluna") == "Até o Bimestre (c)")
    & (pl.col("cod_conta") == "TotalReceitas")
).group_by("cod_ibge").agg(pl.col("valor").sum()).collect()
```

## Referências

- API do SICONFI: https://apidatalake.tesouro.gov.br/ords/siconfi/tt/rreo
- Lei de Responsabilidade Fiscal (Lei Complementar 101/2000): https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp101.htm
