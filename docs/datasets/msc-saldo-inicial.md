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
  lake: {estado: convertido, particoes: [ano], chave: [cod_ibge, classe_conta, conta_contabil, poder_orgao, natureza_conta, entrada_msc], colunas: 23}
  unidades_de_medida: {valor: "R$", exercicio: "ano", classe_conta: "classe (1 a 8)", mes_referencia: "mês (1 a 12)", entrada_msc: "número de ordem"}
  dados_pessoais: nenhum
  eras: []
  revisado_em: 2026-12-09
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
| Chave | `cod_ibge`, `classe_conta`, `conta_contabil`, `poder_orgao`, `natureza_conta`, `entrada_msc` |
| Colunas | 23 |
| Unidades de medida | `valor`: R$; `exercicio`: ano; `classe_conta`: classe (1 a 8); `mes_referencia`: mês (1 a 12); `entrada_msc`: número de ordem |
| Dados pessoais | nenhum |
| Eras | nenhuma |
| Revisado em | 2026-12-09 |
| Versão do fetcher | 0.1.0 |

## Origem e coleta

- **Origem:** `https://apidatalake.tesouro.gov.br/ords/siconfi/tt/msc_patrimonial` (classes 1 a 4), `msc_orcamentaria` (5 e 6) e `msc_controle` (7 e 8), com `id_ente`, `an_referencia`, `me_referencia`, `co_tipo_matriz=MSCC`, `classe_conta` e `id_tv`. **Todos os parâmetros são obrigatórios**: sem algum deles, ou com a classe de outro endpoint, a API responde 200 com `items` vazio. São 8 consultas por (ente, mês, tipo de valor), mais páginas (a orçamentária passa de 5.000 linhas nos entes grandes).
- **No bruto:** `msc-saldo-inicial_<ano>_<ente>@<AAAAMMDD>.jsonl.gz`, um arquivo por (ente, ano) com as 8 classes de janeiro. Sai só pelo `siconfi backfill --msc`, junto do movimento.
- **Versões.** Conteúdo idêntico ao da versão vigente não gera arquivo novo.

## Conteúdo

- Acre e São Paulo, 2025, coletados em 2026-12-09: 51.388 linhas (15.833 do Acre e 35.555 de São Paulo), todas de janeiro (`mes_referencia = 1`).
- Linhas por classe: 1 (4.090), 2 (2.087), 3 (377), 4 (150), 5 (17.064), 6 (24.945), 7 (671) e 8 (2.004).
- `natureza_conta`: `D` (35.879) e `C` (15.509); nenhum valor negativo.

## Variáveis

| Coluna no lake | Na fonte | Tipo | Descrição | Unidade / códigos | Período |
|---|---|---|---|---|---|
| `tipo_matriz` | `tipo_matriz` | texto | Tipo da matriz; a fase coleta só a mensal | `MSCC` | todo |
| `cod_ibge` | `cod_ibge` | texto | Código IBGE do ente | 2 dígitos (estado) ou 7 (município) | todo |
| `classe_conta` | `classe_conta` | inteiro | Classe da conta contábil (primeiro dígito da conta) | 1 a 4 patrimoniais, 5 e 6 orçamentárias, 7 e 8 de controle | todo |
| `conta_contabil` | `conta_contabil` | texto | Conta contábil do plano de contas padrão (PCASP) | 9 dígitos | todo |
| `poder_orgao` | `poder_orgao` | texto | Poder e órgão que escritura a conta | 5 dígitos; `10111` é o mais comum (768.455 de 882.385 linhas) | todo |
| `ano_fonte_recursos` | `ano_fonte_recursos` | texto | Ano de origem da fonte de recursos | `1` ou `2`; nulo onde não se aplica | todo |
| `fonte_recursos` | `fonte_recursos` | texto | Fonte ou destinação de recursos | código; nulo onde não se aplica | todo |
| `funcao` | `funcao` | texto | Função de governo; só nas classes 5 e 6 | 2 dígitos; nulo nas demais | todo |
| `subfuncao` | `subfuncao` | texto | Subfunção de governo; só nas classes 5 e 6 | 3 dígitos; nulo nas demais | todo |
| `exercicio` | `exercicio` | inteiro | Exercício de referência | AAAA | todo |
| `mes_referencia` | `mes_referencia` | inteiro | Mês de referência da matriz | 1 a 12 | todo |
| `educacao_saude` | `educacao_saude` | texto | Indicador de educação e saúde; vazio em todas as linhas conferidas (2026-12-09) | nulo | todo |
| `data_referencia` | `data_referencia` | texto | Último dia do mês de referência, às 00:00 UTC | AAAA-MM-DDT00:00:00Z | todo |
| `entrada_msc` | `entrada_msc` | inteiro | Número de ordem da linha na matriz (sem legenda na API) | inteiro | todo |
| `natureza_despesa` | `natureza_despesa` | texto | Natureza da despesa; só nas classes 5 e 6 | 8 dígitos; nulo nas demais | todo |
| `ano_inscricao` | `ano_inscricao` | texto | Ano de inscrição (restos a pagar) | AAAA; nulo onde não se aplica | todo |
| `natureza_receita` | `natureza_receita` | texto | Natureza da receita; só em parte das classes 5 e 6 | 8 dígitos; nulo nas demais | todo |
| `valor` | `valor` | decimal | Valor da conta; o sinal vem de `natureza_conta`, o valor é não negativo | R$ | todo |
| `natureza_conta` | `natureza_conta` | texto | Natureza do saldo | `D` devedora, `C` credora | todo |
| `tipo_valor` | `tipo_valor` | texto | Tipo de valor da consulta | `beginning_balance` (saldo inicial) | todo |
| `complemento_fonte` | `complemento_fonte` | texto | Complemento da fonte de recursos | código; nulo na maioria das linhas | todo |
| `financeiro_permanente` | `financeiro_permanente` | texto | Indicador financeiro/permanente; só nas classes 1 e 2 | `1` financeiro, `2` permanente; nulo nas demais | todo |
| `divida_consolidada` | `divida_consolidada` | texto | Marca de dívida consolidada; só nas classes 1 e 2 | `1`; nulo na maioria das linhas | todo |
| `ano` | nome do arquivo bruto | inteiro | Ano do nome do arquivo bruto (igual a `exercicio`); é a partição | AAAA | todo |

## No lake

- Dataset `siconfi/msc-saldo-inicial`, particionado por `ano`; um Parquet por (ente, ano).
- As chaves `financeiro_permanente` e `divida_consolidada` seguem a regra do `msc-movimento`.
- O conversor lê só a versão vigente de cada bruto (a de carimbo mais novo) e pula o que o lake já tem pelo sha256 do bruto. Os campos numéricos da fonte (`valor`, `populacao`, `exercicio`, `periodo`) mantêm o tipo; os códigos e rótulos ficam como texto, inclusive os inteiros (`cod_ibge`, `cnpj`); a coluna só de nulos vira texto nulo. Nenhuma chave da fonte é descartada nem renomeada.

## Cuidados de uso

- **É só o saldo de janeiro.** Os saldos dos demais meses saem da soma acumulada do movimento (`msc-movimento`); a visão derivada não faz parte desta versão.
- **`valor` não tem sinal**: use `natureza_conta`.
- **Pode diferir do saldo final de dezembro anterior** pelos lançamentos de encerramento (não verificado em dados reais nesta versão).
- Conferido em 2026-12-09 com o fetcher 0.1.0: contagem de linhas do lake igual à do bruto (51.388).

## Exemplos

```python
import polars as pl

saldo = pl.scan_parquet(
    "lake/siconfi/msc-saldo-inicial/**/*.parquet", hive_partitioning=True
)
# Saldo inicial de 2025 das contas do ativo (classe 1), por ente
saldo.filter(pl.col("classe_conta") == 1).group_by("cod_ibge", "natureza_conta").agg(
    pl.col("valor").sum()
).collect()
```

## Referências

- API do SICONFI (MSC): https://apidatalake.tesouro.gov.br/ords/siconfi/tt/msc_patrimonial
- Manual da MSC (Tesouro Nacional): https://www.tesourotransparente.gov.br/ckan/dataset/matriz-de-saldos-contabeis-msc
