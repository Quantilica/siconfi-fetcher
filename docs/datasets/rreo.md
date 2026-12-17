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
  lake: {estado: convertido, particoes: [ano, periodo], chave: [codigo_ente_ibge, anexo, rotulo_anexo, coluna_anexo, codigo_conta, nome_conta], colunas: 13}
  unidades_de_medida: {valor: "R$ ou % (na mesma coluna: ver Cuidados de uso)", populacao: "habitantes"}
  dados_pessoais: nenhum
  eras: []
  revisado_em: 2026-12-17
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
| Chave | `codigo_ente_ibge`, `anexo`, `rotulo_anexo`, `coluna_anexo`, `codigo_conta`, `nome_conta` |
| Colunas | 13 |
| Unidades de medida | `valor`: R$ ou % (na mesma coluna: ver Cuidados de uso); `populacao`: habitantes |
| Dados pessoais | nenhum |
| Eras | nenhuma |
| Revisado em | 2026-12-17 |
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
| `ano` | `exercicio` | inteiro | Exercício (ano) de referência da entrega. É o mesmo valor da partição ano (o arquivo é por ano), por isso não é gravado dentro do Parquet. | ano | — |
| `demonstrativo` | `demonstrativo` | texto | Tipo de demonstrativo; só RREO (Relatório Resumido de Execução Orçamentária). | — | — |
| `periodo` | `periodo` | inteiro | Bimestre do demonstrativo. É o mesmo valor da partição periodo (o arquivo é por período), por isso não é gravado dentro do Parquet. | período | — |
| `periodicidade` | `periodicidade` | texto | Periodicidade do relatório; B (bimestral). | — | — |
| `nome_instituicao` | `instituicao` | texto | Nome da instituição que entregou o demonstrativo (governo, prefeitura, assembleia, câmara, tribunal e outras). | — | — |
| `codigo_ente_ibge` | `cod_ibge` | texto | Código IBGE do ente, como texto: 1 (União), 2 dígitos (estado ou Distrito Federal) ou 7 dígitos (município). A largura varia com a esfera; por isso a coluna não é o codigo_uf nem o codigo_municipio_ibge do glossário. | — | — |
| `sigla_uf` | `uf` | texto | Sigla da UF do ente. | — | — |
| `populacao` | `populacao` | inteiro | População do ente usada pelo Tesouro no exercício. | habitantes | — |
| `anexo` | `anexo` | texto | Anexo do RREO: RREO-Anexo 01 a RREO-Anexo 14. | — | — |
| `esfera` | `esfera` | texto | Esfera do ente: E (estado ou Distrito Federal) ou M (município). | — | — |
| `rotulo_anexo` | `rotulo` | texto | Rótulo do bloco do anexo (Padrão ou o título de um bloco específico). | — | — |
| `coluna_anexo` | `coluna` | texto | Coluna do anexo (previsão, realização, percentual, mês relativo como <MR-3> e outras), como a fonte publica. | — | — |
| `codigo_conta` | `cod_conta` | texto | Código da conta do RREO, como a fonte publica (por exemplo RREO3ReceitaDeContribuicoes). | — | — |
| `nome_conta` | `conta` | texto | Nome da conta do RREO. | — | — |
| `valor` | `valor` | número | Valor da conta na coluna do anexo. É em reais, ou em percentual nas colunas cujo nome começa por % (por isso a coluna é float64, não decimal). Pode ser negativo. | R$ ou % | — |

## No lake

- Dataset `siconfi/rreo`, particionado por `ano` e `periodo` (bimestre); um Parquet por bruto vigente.
- A coluna `periodo` da fonte coincide com a chave de partição em todas as linhas, então o lake a guarda só na pasta (`periodo=3`); `scan_dataset` a devolve como texto.
- O conversor lê só a versão vigente de cada bruto (a de carimbo mais novo) e pula o que o lake já tem pelo sha256 do bruto e pela versão do contrato.
- O Parquet é tipado: nomes e tipos vêm do contrato de colunas do fetcher (`contratos/<dataset_id>.columns.toml`), que também guarda a chave de cada coluna na fonte. Os códigos ficam como texto, mesmo quando a API os manda como número (`codigo_ente_ibge`, `cnpj`, as contas). Uma chave nova na fonte faz a conversão do arquivo falhar até o contrato declará-la; um valor fora do tipo declarado também (só uma fração mínima, 0,1%, vira nulo, e a contagem fica no rodapé do Parquet, `quantilica.cast_nulls`).

## Cuidados de uso

- **`valor` mistura reais e percentuais** e por isso é `float64`, não `decimal`: as colunas cujo nome começa com `%` (`% (b/a)`, `% Aplicado Até o Bimestre`) trazem razões; filtre por `coluna_anexo` antes de somar.
- **Há colunas acumuladas e colunas do período** (`Até o Bimestre (c)` e `No Bimestre (b)` na receita, `DESPESAS EMPENHADAS ATÉ O BIMESTRE (f)` e `DESPESAS EMPENHADAS NO BIMESTRE` na despesa): leia o nome da `coluna_anexo`.
- **Rótulos e colunas mudam entre anos** (anexos novos, colunas de ano como `2024` nas colunas do RGF e do RREO); compare anos só depois de conferir `anexo` e `coluna_anexo`.
- **Entes com `RREO Simplificado`** (municípios pequenos) não estão na fase 1.
- Conferido em 2026-12-09 com o fetcher 0.1.0 (lake = bruto: 157.122 linhas).

## Exemplos

```python
import polars as pl

rreo = pl.scan_parquet("lake/siconfi/rreo/**/*.parquet", hive_partitioning=True)
# Receita realizada até o bimestre 3 de 2025 (Anexo 01), por ente
rreo.filter(
    (pl.col("anexo") == "RREO-Anexo 01")
    & (pl.col("coluna_anexo") == "Até o Bimestre (c)")
    & (pl.col("codigo_conta") == "TotalReceitas")
).group_by("codigo_ente_ibge").agg(pl.col("valor").sum()).collect()
```

## Referências

- API do SICONFI: https://apidatalake.tesouro.gov.br/ords/siconfi/tt/rreo
- Lei de Responsabilidade Fiscal (Lei Complementar 101/2000): https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp101.htm
