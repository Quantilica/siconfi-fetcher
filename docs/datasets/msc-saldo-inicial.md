---
dataset:
  id: msc-saldo-inicial
  fonte: siconfi
  titulo: "Matriz de Saldos Contábeis: saldo inicial de janeiro"
  resumo: "Uma linha por conta, classe e detalhamento da MSC de um ente, com o saldo inicial de janeiro."
  orgao: Secretaria do Tesouro Nacional (STN/MF)
  pagina_oficial: https://siconfi.tesouro.gov.br
  licenca: "A API do Tesouro não declara licença nem termos de uso; os dados são públicos pela Lei 12.527/2011 (LAI) e o Decreto 8.777/2016 (conferido em 2026-12-09)"
  periodicidade: "anual (uma vez por ano, com a MSC de janeiro; retransmissões podem trocá-lo)"
  cobertura: {inicio: "2019-01", fim: em-curso}
  unidade: "o saldo inicial de uma conta (com detalhamento) de um ente em janeiro"
  granularidade: {espacial: "ente", temporal: "ano (janeiro)"}
  formato_bruto: "JSONL gzip (`.jsonl.gz`): uma linha por item da API, exatamente como veio (campos e valores sem alteração), ordenadas pelo texto da linha; o gzip não leva data, então o mesmo dado dá os mesmos bytes"
  lake: {estado: convertido, particoes: [ano], chave: [codigo_ente_ibge, classe_conta, codigo_conta_contabil, codigo_poder_orgao, natureza_conta, numero_entrada_msc], colunas: 22}
  unidades_de_medida: {valor: "R$", classe_conta: "classe (1 a 8)", mes: "mês (1 a 12)", numero_entrada_msc: "número de ordem", ano_inscricao: "ano"}
  dados_pessoais: nenhum
  eras: []
  revisado_em: 2026-12-17
  versao_fetcher: 0.1.0
---

# Matriz de Saldos Contábeis: saldo inicial de janeiro

## Resumo

O saldo inicial de janeiro de cada ano (`beginning_balance`) da MSC. É o ponto de partida da soma acumulada do movimento mensal (`msc-movimento`) e é baixado porque os lançamentos de encerramento podem fazê-lo diferir do saldo final de dezembro do ano anterior.

## Ficha técnica

<!-- gerado:ficha -->

| Campo | Valor |
|---|---|
| Dataset | `siconfi/msc-saldo-inicial` |
| Órgão | Secretaria do Tesouro Nacional (STN/MF) |
| Página oficial | https://siconfi.tesouro.gov.br |
| Licença | A API do Tesouro não declara licença nem termos de uso; os dados são públicos pela Lei 12.527/2011 (LAI) e o Decreto 8.777/2016 (conferido em 2026-12-09) |
| Periodicidade | anual (uma vez por ano, com a MSC de janeiro; retransmissões podem trocá-lo) |
| Cobertura | 2019-01 a em-curso |
| Unidade (uma linha) | o saldo inicial de uma conta (com detalhamento) de um ente em janeiro |
| Granularidade | espacial: ente; temporal: ano (janeiro) |
| Formato bruto | JSONL gzip (`.jsonl.gz`): uma linha por item da API, exatamente como veio (campos e valores sem alteração), ordenadas pelo texto da linha; o gzip não leva data, então o mesmo dado dá os mesmos bytes |
| Estado no lake | convertido |
| Partições | `ano` |
| Chave | `codigo_ente_ibge`, `classe_conta`, `codigo_conta_contabil`, `codigo_poder_orgao`, `natureza_conta`, `numero_entrada_msc` |
| Colunas | 22 |
| Unidades de medida | `valor`: R$; `classe_conta`: classe (1 a 8); `mes`: mês (1 a 12); `numero_entrada_msc`: número de ordem; `ano_inscricao`: ano |
| Dados pessoais | nenhum |
| Eras | nenhuma |
| Revisado em | 2026-12-17 |
| Versão do fetcher | 0.1.0 |

## Origem e coleta

- **Origem:** `https://apidatalake.tesouro.gov.br/ords/siconfi/tt/msc_patrimonial` (classes 1 a 4), `msc_orcamentaria` (5 e 6) e `msc_controle` (7 e 8), com `id_ente`, `an_referencia`, `me_referencia`, `co_tipo_matriz=MSCC`, `classe_conta` e `id_tv`. **Todos os parâmetros são obrigatórios**: sem algum deles, ou com a classe de outro endpoint, a API responde 200 com `items` vazio. São 8 consultas por (ente, mês, tipo de valor), mais páginas (a orçamentária passa de 5.000 linhas nos entes grandes).
- **No bruto:** `msc-saldo-inicial_<ano>_<ente>@<AAAAMMDD>.jsonl.gz`, um arquivo por (ente, ano) com as 8 classes de janeiro. Sai só pelo `siconfi backfill --msc`, junto do movimento.
- **Versões.** Conteúdo idêntico ao da versão vigente não gera arquivo novo.

## Conteúdo

- Acre e São Paulo, 2025, coletados em 2026-12-09: 51.388 linhas (15.833 do Acre e 35.555 de São Paulo), todas de janeiro (`mes` = 1).
- Linhas por classe: 1 (4.090), 2 (2.087), 3 (377), 4 (150), 5 (17.064), 6 (24.945), 7 (671) e 8 (2.004).
- `natureza_conta`: `D` (35.879) e `C` (15.509); nenhum valor negativo nessa amostra (mas veja Cuidados de uso).

## Variáveis

| Coluna no lake | Na fonte | Tipo | Descrição | Unidade / códigos | Período |
|---|---|---|---|---|---|
| `tipo_matriz` | `tipo_matriz` | texto | Tipo da matriz; a coleta cobre só a matriz mensal (MSCC). | — | — |
| `codigo_ente_ibge` | `cod_ibge` | texto | Código IBGE do ente, como texto: 2 dígitos (estado ou Distrito Federal) ou 7 dígitos (município). A largura varia com a esfera; por isso a coluna não é o codigo_uf nem o codigo_municipio_ibge do glossário. | — | — |
| `classe_conta` | `classe_conta` | inteiro | Classe da conta contábil, o primeiro dígito da conta: 1 a 4 patrimoniais, 5 e 6 orçamentárias, 7 e 8 de controle. | classe (1 a 8) | — |
| `codigo_conta_contabil` | `conta_contabil` | texto | Conta contábil do plano de contas padrão (PCASP), 9 dígitos, como texto. | — | — |
| `codigo_poder_orgao` | `poder_orgao` | texto | Código do poder e órgão que escritura a conta, 5 dígitos (10111 é o mais comum). | — | — |
| `codigo_ano_fonte_recursos` | `ano_fonte_recursos` | texto | Ano de origem da fonte de recursos: 1 ou 2; nulo onde não se aplica. | — | — |
| `codigo_fonte_recursos` | `fonte_recursos` | texto | Código da fonte ou destinação de recursos (4 ou 8 dígitos); nulo onde não se aplica. | — | — |
| `codigo_funcao` | `funcao` | texto | Código da função de governo, 2 dígitos; só nas classes 5 e 6. | — | — |
| `codigo_subfuncao` | `subfuncao` | texto | Código da subfunção de governo, 3 dígitos; só nas classes 5 e 6. | — | — |
| `ano` | `exercicio` | inteiro | Exercício de referência da matriz. É o mesmo valor da partição ano (o arquivo é por ano), por isso não é gravado dentro do Parquet. | ano | — |
| `mes` | `mes_referencia` | inteiro | Mês de referência da matriz (1 a 12); o saldo inicial coletado é o de janeiro. | mês | — |
| `codigo_educacao_saude` | `educacao_saude` | texto | Indicador de educação e saúde: 1 ou 2; nulo na maior parte das linhas. A API não traz a legenda. | — | — |
| `data_fim_mes_referencia` | `data_referencia` | data | Último dia do mês de referência (por exemplo 2019-01-31). A fonte a grava como instante à meia-noite com Z (2019-01-31T00:00:00Z, hora sempre zero); o lake guarda a data. O mês também está em ano e mes. | — | — |
| `numero_entrada_msc` | `entrada_msc` | inteiro | Número de ordem da linha na matriz; a API não traz legenda. | ordem | — |
| `codigo_natureza_despesa` | `natureza_despesa` | texto | Código da natureza da despesa, 8 dígitos; só nas classes 5 e 6. | — | — |
| `ano_inscricao` | `ano_inscricao` | inteiro | Ano de inscrição (restos a pagar); nulo onde não se aplica. | ano | — |
| `codigo_natureza_receita` | `natureza_receita` | texto | Código da natureza da receita, 8 dígitos; só em parte das classes 5 e 6. | — | — |
| `valor` | `valor` | número | Valor da conta, em reais; o sinal vem de natureza_conta, mas há valores negativos (a fonte os entrega assim, sobretudo no saldo inicial). É float64 porque a fonte entrega double com ruído (por exemplo 9807075.55000001), que decimal(18,2) perderia. | R$ | — |
| `natureza_conta` | `natureza_conta` | texto | Natureza do saldo: D (devedora) ou C (credora). | — | — |
| `tipo_valor` | `tipo_valor` | texto | Tipo de valor da consulta: beginning_balance (saldo inicial). | — | — |
| `codigo_complemento_fonte` | `complemento_fonte` | texto | Código do complemento da fonte de recursos (4 dígitos); nulo na maioria das linhas. | — | — |
| `financeiro_permanente` | `financeiro_permanente` | texto | Indicador financeiro ou permanente, só nas classes 1 e 2: 1 (financeiro) ou 2 (permanente); nulo nas demais. | — | — |
| `divida_consolidada` | `divida_consolidada` | texto | Marca de dívida consolidada, só nas classes 1 e 2: 1; nulo na maioria das linhas. | — | — |

## No lake

- Dataset `siconfi/msc-saldo-inicial`, particionado por `ano`; um Parquet por (ente, ano).
- As chaves `financeiro_permanente` e `divida_consolidada` seguem a regra do `msc-movimento` (opcionais no contrato, não gravadas quando o bruto não as traz e listadas em `quantilica.missing_columns`).
- `ano` é a partição (o `exercicio` da fonte, igual a ela em todas as linhas); `mes` (o `mes_referencia` da fonte) fica dentro do arquivo.
- O conversor lê só a versão vigente de cada bruto (a de carimbo mais novo) e pula o que o lake já tem pelo sha256 do bruto e pela versão do contrato.
- O Parquet é tipado: nomes e tipos vêm do contrato de colunas do fetcher (`contratos/<dataset_id>.columns.toml`), que também guarda a chave de cada coluna na fonte. Os códigos ficam como texto, mesmo quando a API os manda como número (`codigo_ente_ibge`, `cnpj`, as contas). Uma chave nova na fonte faz a conversão do arquivo falhar até o contrato declará-la; um valor fora do tipo declarado também (só uma fração mínima, 0,1%, vira nulo, e a contagem fica no rodapé do Parquet, `quantilica.cast_nulls`).

## Cuidados de uso

- **É só o saldo de janeiro.** Os saldos dos demais meses saem da soma acumulada do movimento (`msc-movimento`); a visão derivada não faz parte desta versão.
- **`valor` quase não tem sinal**: use `natureza_conta`. Em 222.458 linhas de 4 estados (2019 a 2026) há 49 valores negativos, que a fonte entrega assim (o saldo de uma conta pode vir com sinal trocado). É `float64` porque a fonte entrega double com ruído (por exemplo `9807075.55000001`).
- **`data_fim_mes_referencia` é uma data** (o último dia do mês de referência, `2019-01-31`). A fonte a grava como instante à meia-noite com `Z` (hora sempre zero, conferido nos 5.386.807 registros do bruto de MSC); o lake guarda só a data. Não é a `competencia` (primeiro dia do mês): use `ano` e `mes` para o período.
- **Pode diferir do saldo final de dezembro anterior** pelos lançamentos de encerramento (não verificado em dados reais nesta versão).
- Conferido em 2026-12-09 com o fetcher 0.1.0: contagem de linhas do lake igual à do bruto (51.388).

## Exemplos

```python
import polars as pl

saldo = pl.scan_parquet(
    "lake/siconfi/msc-saldo-inicial/**/*.parquet", hive_partitioning=True
)
# Saldo inicial de 2025 das contas do ativo (classe 1), por ente
saldo.filter(pl.col("classe_conta") == 1).group_by(
    "codigo_ente_ibge", "natureza_conta"
).agg(pl.col("valor").sum()).collect()
```

## Referências

- API do SICONFI (MSC): https://apidatalake.tesouro.gov.br/ords/siconfi/tt/msc_patrimonial
- Manual da MSC (Tesouro Nacional): https://www.tesourotransparente.gov.br/ckan/dataset/matriz-de-saldos-contabeis-msc
