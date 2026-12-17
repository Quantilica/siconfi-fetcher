---
dataset:
  id: extrato-entregas
  fonte: siconfi
  titulo: "Extrato de entregas"
  resumo: "Uma linha por (instituição, entregável, período) que o ente entregou, com situação e data da última transmissão."
  orgao: Secretaria do Tesouro Nacional (STN/MF)
  pagina_oficial: https://siconfi.tesouro.gov.br
  licenca: "A API do Tesouro não declara licença nem termos de uso; os dados são públicos pela Lei 12.527/2011 (LAI) e o Decreto 8.777/2016 (conferido em 2026-12-09)"
  periodicidade: "contínua (cada transmissão ou retificação atualiza a linha)"
  cobertura: {inicio: "2013", fim: em-curso}
  unidade: "uma entrega (instituição, entregável e período) de um ente"
  granularidade: {espacial: "ente (recorte de 54 entes na fase 1)", temporal: "período da entrega"}
  formato_bruto: "JSONL gzip (`.jsonl.gz`): uma linha por item da API, exatamente como veio (campos e valores sem alteração), ordenadas pelo texto da linha; o gzip não leva data, então o mesmo dado dá os mesmos bytes"
  lake: {estado: convertido, particoes: [ano], chave: [codigo_ente_ibge, nome_instituicao, entregavel, periodo], colunas: 10}
  unidades_de_medida: {populacao: "habitantes", periodo: "período (1 a 12)"}
  dados_pessoais: nenhum
  eras: []
  revisado_em: 2026-12-17
  versao_fetcher: 0.1.0
---

# Extrato de entregas

## Resumo

O que cada ente entregou ao Tesouro em um exercício: relatórios (RREO, RGF), balanço anual (DCA) e matrizes (MSC), por instituição e período, com a situação do relatório (homologado ou retificado) e a data da última transmissão. É o que diz quais entregas foram reenviadas depois da primeira.

## Ficha técnica

<!-- gerado:ficha -->

| Campo | Valor |
|---|---|
| Dataset | `siconfi/extrato-entregas` |
| Órgão | Secretaria do Tesouro Nacional (STN/MF) |
| Página oficial | https://siconfi.tesouro.gov.br |
| Licença | A API do Tesouro não declara licença nem termos de uso; os dados são públicos pela Lei 12.527/2011 (LAI) e o Decreto 8.777/2016 (conferido em 2026-12-09) |
| Periodicidade | contínua (cada transmissão ou retificação atualiza a linha) |
| Cobertura | 2013 a em-curso |
| Unidade (uma linha) | uma entrega (instituição, entregável e período) de um ente |
| Granularidade | espacial: ente (recorte de 54 entes na fase 1); temporal: período da entrega |
| Formato bruto | JSONL gzip (`.jsonl.gz`): uma linha por item da API, exatamente como veio (campos e valores sem alteração), ordenadas pelo texto da linha; o gzip não leva data, então o mesmo dado dá os mesmos bytes |
| Estado no lake | convertido |
| Partições | `ano` |
| Chave | `codigo_ente_ibge`, `nome_instituicao`, `entregavel`, `periodo` |
| Colunas | 10 |
| Unidades de medida | `populacao`: habitantes; `periodo`: período (1 a 12) |
| Dados pessoais | nenhum |
| Eras | nenhuma |
| Revisado em | 2026-12-17 |
| Versão do fetcher | 0.1.0 |

## Origem e coleta

- **Origem:** `https://apidatalake.tesouro.gov.br/ords/siconfi/tt/extrato_entregas?id_ente=<ente>&an_referencia=<ano>`, uma consulta por ente e ano (o servidor não filtra por data).
- **No bruto:** `extrato-entregas_<ano>_estados-capitais@<AAAAMMDD>.jsonl.gz`, com os 54 entes da fase 1 (estados, DF e capitais; Brasília não devolve linha).
- **Versões.** Carimbo é o dia da coleta; conteúdo idêntico ao da versão vigente não gera arquivo novo.
- **Frescor.** Conferido de novo depois de 20 horas.

## Conteúdo

- Exercício 2025 coletado em 2026-12-09: 3.923 entregas de 53 entes e 222 instituições.
- Entregáveis: `MSC Agregada` (2.664, periodicidade mensal), `Relatório de Gestão Fiscal` (666, `Q`), `Relatório Resumido de Execução Orçamentária` (318, `B`), `MSC Encerramento` (222, anual) e `Balanço Anual (DCA)` (53, anual).
- `status_relatorio`: `HO` homologado (905), `RE` retificado (132); nulo (2.886) nas MSC, que não têm situação.
- `data_status` vai de 2025-02-12 a 2026-12-07 no exercício 2025: a retransmissão de um período antigo muda a data.

## Variáveis

| Coluna no lake | Na fonte | Tipo | Descrição | Unidade / códigos | Período |
|---|---|---|---|---|---|
| `ano` | `exercicio` | inteiro | Exercício (ano) de referência da entrega. É o mesmo valor da partição ano (o arquivo é por ano), por isso não é gravado dentro do Parquet. | ano | — |
| `codigo_ente_ibge` | `cod_ibge` | texto | Código IBGE do ente, como texto: 1 (União), 2 dígitos (estado ou Distrito Federal) ou 7 dígitos (município). A largura varia com a esfera; por isso a coluna não é o codigo_uf nem o codigo_municipio_ibge do glossário. | — | — |
| `populacao` | `populacao` | inteiro | População do ente usada pelo Tesouro no exercício. | habitantes | — |
| `nome_instituicao` | `instituicao` | texto | Nome da instituição que entregou o demonstrativo (governo, prefeitura, assembleia, câmara, tribunal e outras). | — | — |
| `entregavel` | `entregavel` | texto | O que foi entregue: Relatório Resumido de Execução Orçamentária, Relatório de Gestão Fiscal, Balanço Anual (DCA), MSC Agregada ou MSC Encerramento. | — | — |
| `periodo` | `periodo` | inteiro | Período da entrega, na periodicidade do entregável: 1 a 6 (bimestre), 1 a 3 (quadrimestre), 1 a 12 (mês da MSC) ou 1 (anual). | período | — |
| `periodicidade` | `periodicidade` | texto | Periodicidade do entregável: B (bimestral), Q (quadrimestral), M (mensal) ou A (anual). | — | — |
| `status_relatorio` | `status_relatorio` | texto | Situação do relatório: HO (homologado) ou RE (retificado); nulo nas MSC, que não têm situação. | — | — |
| `data_hora_status` | `data_status` | data e hora | Instante da última transmissão da entrega, em UTC (a fonte grava com o sufixo Z). | — | — |
| `forma_envio` | `forma_envio` | texto | Forma de envio da entrega: CSV, XML, M, P ou F. A API não traz a legenda das letras. | — | — |
| `tipo_relatorio` | `tipo_relatorio` | texto | Tipo do relatório: só P aparece; nos demais é nulo. | — | — |

## No lake

- Dataset `siconfi/extrato-entregas`, particionado por `ano`; um Parquet por bruto vigente (por ano e recorte de entes).
- O conversor lê só a versão vigente de cada bruto (a de carimbo mais novo) e pula o que o lake já tem pelo sha256 do bruto e pela versão do contrato.
- O Parquet é tipado: nomes e tipos vêm do contrato de colunas do fetcher (`contratos/<dataset_id>.columns.toml`), que também guarda a chave de cada coluna na fonte. Os códigos ficam como texto, mesmo quando a API os manda como número (`codigo_ente_ibge`, `cnpj`, as contas). Uma chave nova na fonte faz a conversão do arquivo falhar até o contrato declará-la; um valor fora do tipo declarado também (só uma fração mínima, 0,1%, vira nulo, e a contagem fica no rodapé do Parquet, `quantilica.cast_nulls`).

## Cuidados de uso

- **`data_hora_status` é a última transmissão, não a primeira**, e é um instante em UTC (`timestamp`). Um período antigo com data recente foi retransmitido (o Acre retransmitiu a MSC de set/2025 em 28/10/2026). Compare com a versão anterior do bruto para achar o que mudou.
- **`forma_envio` e `tipo_relatorio` não têm legenda na API**; as letras `M`, `P` e `F` ficam como vêm.
- **`periodo` significa coisas diferentes por entregável** (bimestre, quadrimestre, mês); leia junto com `periodicidade`.
- **Brasília (município 5300108) não tem entrega**: o Distrito Federal entrega como um só ente (`codigo_ente_ibge` 53). Conferido em 2026-12-09 com o fetcher 0.1.0.

## Exemplos

```python
import datetime as dt

import polars as pl

ex = pl.scan_parquet(
    "lake/siconfi/extrato-entregas/**/*.parquet", hive_partitioning=True
)
# MSC de 2025 retransmitidas depois de 31/12/2025
ex.filter(
    (pl.col("entregavel") == "MSC Agregada")
    & (pl.col("data_hora_status") > dt.datetime(2026, 1, 1, tzinfo=dt.UTC))
).group_by("codigo_ente_ibge").len().collect()
```

## Referências

- API do SICONFI: https://apidatalake.tesouro.gov.br/ords/siconfi/tt/extrato_entregas
- SICONFI: https://siconfi.tesouro.gov.br
