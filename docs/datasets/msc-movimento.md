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
  lake: {estado: convertido, particoes: [ano, mes], chave: [cod_ibge, mes_referencia, classe_conta, conta_contabil, poder_orgao, natureza_conta, entrada_msc], colunas: 23}
  unidades_de_medida: {valor: "R$", exercicio: "ano", classe_conta: "classe (1 a 8)", mes_referencia: "mês (1 a 12)", entrada_msc: "número de ordem"}
  dados_pessoais: nenhum
  eras: []
  revisado_em: 2026-12-09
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
| Chave | `cod_ibge`, `mes_referencia`, `classe_conta`, `conta_contabil`, `poder_orgao`, `natureza_conta`, `entrada_msc` |
| Colunas | 23 |
| Unidades de medida | `valor`: R$; `exercicio`: ano; `classe_conta`: classe (1 a 8); `mes_referencia`: mês (1 a 12); `entrada_msc`: número de ordem |
| Dados pessoais | nenhum |
| Eras | nenhuma |
| Revisado em | 2026-12-09 |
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
- `educacao_saude` é nulo em todas as linhas; `funcao`, `subfuncao` e `natureza_despesa` só existem nas classes 5 e 6; `financeiro_permanente` e `divida_consolidada` só nas classes 1 e 2.
- A API devolve de 2019 em diante; 2018 volta vazio.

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
| `tipo_valor` | `tipo_valor` | texto | Tipo de valor da consulta | `period_change` (movimento do mês) | todo |
| `complemento_fonte` | `complemento_fonte` | texto | Complemento da fonte de recursos | código; nulo na maioria das linhas | todo |
| `financeiro_permanente` | `financeiro_permanente` | texto | Indicador financeiro/permanente; só nas classes 1 e 2 | `1` financeiro, `2` permanente; nulo nas demais | todo |
| `divida_consolidada` | `divida_consolidada` | texto | Marca de dívida consolidada; só nas classes 1 e 2 | `1`; nulo na maioria das linhas | todo |
| `ano` | nome do arquivo bruto | inteiro | Ano do nome do arquivo bruto (igual a `exercicio`); é a partição | AAAA | todo |
| `mes` | nome do arquivo bruto | texto | Mês da linha (`mes_referencia` com dois dígitos); é a partição | 01 a 12 | todo |

## No lake

- Dataset `siconfi/msc-movimento`, particionado por `ano` e `mes`. Um bruto por (ente, ano) vira um Parquet por mês (`ano=2025/mes=06/msc-movimento_2025_<ente>.parquet`).
- As chaves `financeiro_permanente` e `divida_consolidada` só vêm nas classes patrimoniais; o lake as declara em todos os arquivos (nulas onde o bruto não as traz), para que todos os Parquets tenham o mesmo esquema. Chave nova da fonte entra como coluna de texto.
- `mes` é a partição; `mes_referencia` fica dentro do arquivo como inteiro.
- O conversor lê só a versão vigente de cada bruto (a de carimbo mais novo) e pula o que o lake já tem pelo sha256 do bruto. Os campos numéricos da fonte (`valor`, `populacao`, `exercicio`, `periodo`) mantêm o tipo; os códigos e rótulos ficam como texto, inclusive os inteiros (`cod_ibge`, `cnpj`); a coluna só de nulos vira texto nulo. Nenhuma chave da fonte é descartada nem renomeada.

## Cuidados de uso

- **Só o movimento está aqui.** Para o saldo de um mês some o movimento acumulado do ano ao saldo inicial de janeiro (`msc-saldo-inicial`), débito positivo e crédito negativo. A identidade saldo inicial + movimento = saldo final fechou em 16.574 de 16.574 combinações de conta numa verificação de jun/2025 (2 entes, 2 classes, 2026-10-29). O saldo inicial de janeiro pode diferir do saldo final de dezembro por causa dos lançamentos de encerramento.
- **Mês não entregue vem vazio**, sem erro; o fetcher refaz as unidades vazias dos últimos 90 dias. Em 2026-10-29 o Acre havia retransmitido a MSC de set/2025 (em 28/10/2026): o bruto de um ano fechado pode mudar.
- **`valor` não tem sinal**: use `natureza_conta` (`D` positivo, `C` negativo).
- **Volume.** São Paulo tem 579.859 linhas só em 2025; o conjunto dos 5.598 entes de 2019 a hoje passa de um bilhão de linhas.
- Conferido em 2026-12-09 com o fetcher 0.1.0: contagem de linhas do lake igual à do bruto (882.385) e 12 unidades pedidas de novo à API, linha a linha, iguais às do bruto.

## Exemplos

```python
import polars as pl

msc = pl.scan_parquet("lake/siconfi/msc-movimento/**/*.parquet", hive_partitioning=True)
# Movimento líquido (débito menos crédito) das contas de classe 5, por mês, de um ente
(
    msc.filter((pl.col("cod_ibge") == "35") & (pl.col("classe_conta") == 5))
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
