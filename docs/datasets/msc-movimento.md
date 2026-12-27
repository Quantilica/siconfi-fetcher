---
dataset:
  id: msc-movimento
  fonte: siconfi
  titulo: "Matriz de Saldos Contábeis: movimento do mês"
  resumo: "Uma linha por conta, classe e detalhamento da MSC de um ente, com o movimento (débito ou crédito) do mês."
  orgao: Secretaria do Tesouro Nacional (STN/MF)
  pagina_oficial: https://siconfi.tesouro.gov.br
  licenca: "A API do Tesouro não declara licença nem termos de uso; os dados são públicos pela Lei 12.527/2011 (LAI) e o Decreto 8.777/2016 (conferido em 2026-12-09)"
  periodicidade: "mensal (entregas atrasadas e retransmissões de meses antigos acontecem)"
  cobertura: {inicio: "2019-01", fim: em-curso}
  unidade: "o movimento de uma conta (com detalhamento) de um ente num mês"
  granularidade: {espacial: "ente", temporal: "mês"}
  formato_bruto: "JSONL gzip (`.jsonl.gz`): uma linha por item da API, exatamente como veio (campos e valores sem alteração), ordenadas pelo texto da linha; o gzip não leva data, então o mesmo dado dá os mesmos bytes"
  lake: {estado: convertido, particoes: [ano, mes], chave: [codigo_ente_ibge, mes, classe_conta, codigo_conta_contabil, codigo_poder_orgao, natureza_conta, numero_entrada_msc], colunas: 21}
  unidades_de_medida: {valor: "R$", classe_conta: "classe (1 a 8)", numero_entrada_msc: "número de ordem", ano_inscricao: "ano"}
  dados_pessoais: nenhum
  eras: []
  revisado_em: 2026-12-17
  versao_fetcher: 0.1.0
---

# Matriz de Saldos Contábeis: movimento do mês

## Resumo

A MSC é o balancete mensal que cada ente envia ao Tesouro no plano de contas padrão. Este dataset guarda o **movimento do mês** (`period_change`) de cada conta, aberto por poder e órgão, fonte de recursos, função e subfunção e natureza de receita e de despesa. Só o movimento precisa ser baixado: o saldo inicial de um mês é o saldo final do anterior e o final é o inicial mais o movimento.

## Ficha técnica

<!-- gerado:ficha -->

| Campo | Valor |
|---|---|
| Dataset | `siconfi/msc-movimento` |
| Órgão | Secretaria do Tesouro Nacional (STN/MF) |
| Página oficial | https://siconfi.tesouro.gov.br |
| Licença | A API do Tesouro não declara licença nem termos de uso; os dados são públicos pela Lei 12.527/2011 (LAI) e o Decreto 8.777/2016 (conferido em 2026-12-09) |
| Periodicidade | mensal (entregas atrasadas e retransmissões de meses antigos acontecem) |
| Cobertura | 2019-01 a em-curso |
| Unidade (uma linha) | o movimento de uma conta (com detalhamento) de um ente num mês |
| Granularidade | espacial: ente; temporal: mês |
| Formato bruto | JSONL gzip (`.jsonl.gz`): uma linha por item da API, exatamente como veio (campos e valores sem alteração), ordenadas pelo texto da linha; o gzip não leva data, então o mesmo dado dá os mesmos bytes |
| Estado no lake | convertido |
| Partições | `ano`, `mes` |
| Chave | `codigo_ente_ibge`, `mes`, `classe_conta`, `codigo_conta_contabil`, `codigo_poder_orgao`, `natureza_conta`, `numero_entrada_msc` |
| Colunas | 21 |
| Unidades de medida | `valor`: R$; `classe_conta`: classe (1 a 8); `numero_entrada_msc`: número de ordem; `ano_inscricao`: ano |
| Dados pessoais | nenhum |
| Eras | nenhuma |
| Revisado em | 2026-12-17 |
| Versão do fetcher | 0.1.0 |

## Origem e coleta

- **Origem:** `https://apidatalake.tesouro.gov.br/ords/siconfi/tt/msc_patrimonial` (classes 1 a 4), `msc_orcamentaria` (5 e 6) e `msc_controle` (7 e 8), com `id_ente`, `an_referencia`, `me_referencia`, `co_tipo_matriz=MSCC`, `classe_conta` e `id_tv`. **Todos os parâmetros são obrigatórios**: sem algum deles, ou com a classe de outro endpoint, a API responde 200 com `items` vazio. São 8 consultas por (ente, mês, tipo de valor), mais páginas (a orçamentária passa de 5.000 linhas nos entes grandes).
- **No bruto:** `msc-movimento_<ano>_<ente>@<AAAAMMDD>.jsonl.gz`, um arquivo por (ente, ano) com os meses encerrados e as 8 classes. Sai só pelo `siconfi backfill --msc` (carga de dias, com checkpoint por ente, ano, mês e classe), não pelo `sync`.
- **Versões.** O ano corrente ganha versão nova quando chega mês novo; ano fechado só ganha versão se o ente retransmitir. Conteúdo idêntico ao da versão vigente não gera arquivo novo.
- **Ordem da carga.** Os 54 entes primeiro, depois os municípios por população decrescente.

## Conteúdo

- Acre e São Paulo, 2025, coletados em 2026-12-09 pelo `backfill`: 882.385 linhas (302.526 do Acre e 579.859 de São Paulo) nos 12 meses de 2025.
- Linhas por classe: 1 (33.649), 2 (37.699), 3 (25.582), 4 (5.776), 5 (246.738), 6 (477.922), 7 (10.382) e 8 (44.637).
- 33,5% das linhas têm `valor` zero (295.623); nenhum é negativo (o sinal está em `natureza_conta`).
- `codigo_educacao_saude` só tem valor (`1` ou `2`) em parte das linhas (132.759 de 5.164.349 em 4 estados); `funcao`, `subfuncao` e `natureza_despesa` só existem nas classes 5 e 6; `financeiro_permanente` e `divida_consolidada` só nas classes 1 e 2.
- A API devolve de 2019 em diante; 2018 volta vazio.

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
| `mes` | `mes_referencia` | inteiro | Mês de referência da matriz. É o mesmo valor da partição mes (o arquivo é por mês), por isso não é gravado dentro do Parquet. | mês | — |
| `codigo_educacao_saude` | `educacao_saude` | texto | Indicador de educação e saúde: 1 ou 2; nulo na maior parte das linhas. A API não traz a legenda. | — | — |
| `data_fim_mes_referencia` | `data_referencia` | data | Último dia do mês de referência (por exemplo 2019-01-31). A fonte a grava como instante à meia-noite com Z (2019-01-31T00:00:00Z, hora sempre zero); o lake guarda a data. O mês também está em ano e mes. | — | — |
| `numero_entrada_msc` | `entrada_msc` | inteiro | Número de ordem da linha na matriz; a API não traz legenda. | ordem | — |
| `codigo_natureza_despesa` | `natureza_despesa` | texto | Código da natureza da despesa, 8 dígitos; só nas classes 5 e 6. | — | — |
| `ano_inscricao` | `ano_inscricao` | inteiro | Ano de inscrição (restos a pagar); nulo onde não se aplica. | ano | — |
| `codigo_natureza_receita` | `natureza_receita` | texto | Código da natureza da receita, 8 dígitos; só em parte das classes 5 e 6. | — | — |
| `valor` | `valor` | número | Valor da conta, em reais; o sinal vem de natureza_conta, mas há valores negativos (a fonte os entrega assim, sobretudo no saldo inicial). É float64 porque a fonte entrega double com ruído (por exemplo 9807075.55000001), que decimal(18,2) perderia. | R$ | — |
| `natureza_conta` | `natureza_conta` | texto | Natureza do saldo: D (devedora) ou C (credora). | — | — |
| `tipo_valor` | `tipo_valor` | texto | Tipo de valor da consulta: period_change (movimento do mês). | — | — |
| `codigo_complemento_fonte` | `complemento_fonte` | texto | Código do complemento da fonte de recursos (4 dígitos); nulo na maioria das linhas. | — | — |
| `financeiro_permanente` | `financeiro_permanente` | texto | Indicador financeiro ou permanente, só nas classes 1 e 2: 1 (financeiro) ou 2 (permanente); nulo nas demais. | — | — |
| `divida_consolidada` | `divida_consolidada` | texto | Marca de dívida consolidada, só nas classes 1 e 2: 1; nulo na maioria das linhas. | — | — |

## No lake

- Dataset `siconfi/msc-movimento`, particionado por `ano` e `mes`. Um bruto por (ente, ano) vira um Parquet por mês (`ano=2025/mes=06/msc-movimento_2025_<ente>.parquet`).
- As chaves `financeiro_permanente` e `divida_consolidada` só vêm nas classes patrimoniais; o contrato as declara como opcionais, e o lake não grava a coluna que o bruto não traz: ela fica fora do Parquet e listada em `quantilica.missing_columns` no rodapé, então os Parquets de um mesmo dataset podem ter colunas diferentes (leia com união por nome, por exemplo `union_by_name` no DuckDB). As demais colunas só da MSC (função, natureza, fonte de recursos) também são opcionais no contrato e seguem a mesma regra.
- `ano` e `mes` são as partições (o `exercicio` e o `mes_referencia` da fonte, que coincidem com elas em todas as linhas) e não se repetem dentro do arquivo.
- O conversor lê só a versão vigente de cada bruto (a de carimbo mais novo) e pula o que o lake já tem pelo sha256 do bruto e pela versão do contrato.
- O Parquet é tipado: nomes e tipos vêm do contrato de colunas do fetcher (`contratos/<dataset_id>.columns.toml`), que também guarda a chave de cada coluna na fonte. Os códigos ficam como texto, mesmo quando a API os manda como número (`codigo_ente_ibge`, `cnpj`, as contas). Uma chave nova na fonte faz a conversão do arquivo falhar até o contrato declará-la; um valor fora do tipo declarado também (só uma fração mínima, 0,1%, vira nulo, e a contagem fica no rodapé do Parquet, `quantilica.cast_nulls`).

## Cuidados de uso

- **Só o movimento está aqui.** Para o saldo de um mês some o movimento acumulado do ano ao saldo inicial de janeiro (`msc-saldo-inicial`), débito positivo e crédito negativo. A identidade saldo inicial + movimento = saldo final fechou em 16.574 de 16.574 combinações de conta numa verificação de jun/2025 (2 entes, 2 classes, 2026-10-29). O saldo inicial de janeiro pode diferir do saldo final de dezembro por causa dos lançamentos de encerramento.
- **Mês não entregue vem vazio**, sem erro; o fetcher refaz as unidades vazias dos últimos 90 dias e só dá o ano por encerrado depois que dezembro passou desses 90 dias (o ano que acabou de virar fica em aberto até lá). Em 2026-10-29 o Acre havia retransmitido a MSC de set/2025 (em 28/10/2026): o bruto de um ano fechado pode mudar.
- **`valor` não tem sinal**: use `natureza_conta` (`D` positivo, `C` negativo). É `float64` porque a fonte entrega double com ruído (por exemplo `9807075.55000001`), que `decimal(18,2)` perderia; em 5,16 milhões de linhas de 4 estados nenhuma é negativa.
- **`data_fim_mes_referencia` é uma data** (o último dia do mês de referência, `2019-01-31`). A fonte a grava como instante à meia-noite com `Z` (hora sempre zero, conferido nos 5.386.807 registros do bruto de MSC); o lake guarda só a data. Não é a `competencia` (primeiro dia do mês): use `ano` e `mes` para o período.
- **Volume.** São Paulo tem 579.859 linhas só em 2025; o conjunto dos 5.598 entes de 2019 a hoje passa de um bilhão de linhas.
- Conferido em 2026-12-09 com o fetcher 0.1.0: contagem de linhas do lake igual à do bruto (882.385) e 12 unidades pedidas de novo à API, linha a linha, iguais às do bruto.

## Exemplos

```python
import polars as pl

msc = pl.scan_parquet("lake/siconfi/msc-movimento/**/*.parquet", hive_partitioning=True)
# Movimento líquido (débito menos crédito) das contas de classe 5, por mês, de um ente
(
    msc.filter((pl.col("codigo_ente_ibge") == "35") & (pl.col("classe_conta") == 5))
    .with_columns(
        pl.when(pl.col("natureza_conta") == "D")
        .then(pl.col("valor"))
        .otherwise(-pl.col("valor"))
        .alias("sinal")
    )
    .group_by("mes")
    .agg(pl.col("sinal").sum())
    .sort("mes")
    .collect()
)
```

## Referências

- API do SICONFI (MSC): https://apidatalake.tesouro.gov.br/ords/siconfi/tt/msc_orcamentaria
- Manual da MSC (Tesouro Nacional): https://www.tesourotransparente.gov.br/ckan/dataset/matriz-de-saldos-contabeis-msc
