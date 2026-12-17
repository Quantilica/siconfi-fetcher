---
dataset:
  id: dca
  fonte: siconfi
  titulo: "Declaração de Contas Anuais (DCA)"
  resumo: "Uma linha por conta e coluna dos anexos da DCA entregue pelo ente (balanços e execução anual)."
  orgao: Secretaria do Tesouro Nacional (STN/MF)
  pagina_oficial: https://siconfi.tesouro.gov.br
  licenca: "A API do Tesouro não declara licença nem termos de uso; os dados são públicos pela Lei 12.527/2011 (LAI) e o Decreto 8.777/2016 (conferido em 2026-12-09)"
  periodicidade: "anual (depois do fechamento do exercício; retificações podem chegar depois)"
  cobertura: {inicio: "2013", fim: em-curso}
  unidade: "um valor de (anexo, conta, coluna) de um ente num exercício"
  granularidade: {espacial: "ente (recorte de 54 entes na fase 1)", temporal: "exercício"}
  formato_bruto: "JSONL gzip (`.jsonl.gz`): uma linha por item da API, exatamente como veio (campos e valores sem alteração), ordenadas pelo texto da linha; o gzip não leva data, então o mesmo dado dá os mesmos bytes"
  lake: {estado: convertido, particoes: [ano], chave: [codigo_ente_ibge, anexo, rotulo_anexo, coluna_anexo, codigo_conta, nome_conta], colunas: 10}
  unidades_de_medida: {valor: "R$", populacao: "habitantes"}
  dados_pessoais: nenhum
  eras: []
  revisado_em: 2026-12-17
  versao_fetcher: 0.1.0
---

# Declaração de Contas Anuais (DCA)

## Resumo

A DCA reúne os balanços do ente no fim do exercício: ativo e passivo (Anexo I-AB), execução da receita e da despesa por natureza e função (I-C, I-D, I-E, I-G), restos a pagar (I-F) e variações patrimoniais (I-HI). Cada linha é um valor de uma conta numa coluna de um anexo.

## Ficha técnica

<!-- gerado:ficha -->

| Campo | Valor |
|---|---|
| Dataset | `siconfi/dca` |
| Órgão | Secretaria do Tesouro Nacional (STN/MF) |
| Página oficial | https://siconfi.tesouro.gov.br |
| Licença | A API do Tesouro não declara licença nem termos de uso; os dados são públicos pela Lei 12.527/2011 (LAI) e o Decreto 8.777/2016 (conferido em 2026-12-09) |
| Periodicidade | anual (depois do fechamento do exercício; retificações podem chegar depois) |
| Cobertura | 2013 a em-curso |
| Unidade (uma linha) | um valor de (anexo, conta, coluna) de um ente num exercício |
| Granularidade | espacial: ente (recorte de 54 entes na fase 1); temporal: exercício |
| Formato bruto | JSONL gzip (`.jsonl.gz`): uma linha por item da API, exatamente como veio (campos e valores sem alteração), ordenadas pelo texto da linha; o gzip não leva data, então o mesmo dado dá os mesmos bytes |
| Estado no lake | convertido |
| Partições | `ano` |
| Chave | `codigo_ente_ibge`, `anexo`, `rotulo_anexo`, `coluna_anexo`, `codigo_conta`, `nome_conta` |
| Colunas | 10 |
| Unidades de medida | `valor`: R$; `populacao`: habitantes |
| Dados pessoais | nenhum |
| Eras | nenhuma |
| Revisado em | 2026-12-17 |
| Versão do fetcher | 0.1.0 |

## Origem e coleta

- **Origem:** `https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca?an_exercicio=<ano>&id_ente=<ente>`, uma consulta por ente e ano.
- **No bruto:** `dca_<ano>_estados-capitais@<AAAAMMDD>.jsonl.gz`, com os 54 entes da fase 1.
- **Versões.** Carimbo é o dia da coleta; conteúdo idêntico ao da versão vigente não gera arquivo novo.
- **Frescor.** Exercício corrente e anterior: reconsultado depois de 7 dias; anos fechados: depois de 30 dias (a DCA pode ser retificada).

## Conteúdo

- Exercício 2024 coletado em 2026-12-09: 137.602 linhas de 53 entes (27 estados e DF, 26 capitais) em 7 anexos: `DCA-Anexo I-AB` (11.194), `I-C` (13.744), `I-D` (19.964), `I-E` (24.942), `I-F` (21.748), `I-G` (31.510) e `I-HI` (14.500).
- `rotulo_anexo` vale `Padrão` ou `Total Geral da Despesa por Função` (anexos I-E e I-G).
- A API devolve de 2013 em diante; a consulta de 2012 volta vazia.
- Há valores negativos (1.032 linhas) e zeros (20).

## Variáveis

| Coluna no lake | Na fonte | Tipo | Descrição | Unidade / códigos | Período |
|---|---|---|---|---|---|
| `ano` | `exercicio` | inteiro | Exercício (ano) de referência da entrega. É o mesmo valor da partição ano (o arquivo é por ano), por isso não é gravado dentro do Parquet. | ano | — |
| `nome_instituicao` | `instituicao` | texto | Nome da instituição que entregou o demonstrativo (governo, prefeitura, assembleia, câmara, tribunal e outras). | — | — |
| `codigo_ente_ibge` | `cod_ibge` | texto | Código IBGE do ente, como texto: 1 (União), 2 dígitos (estado ou Distrito Federal) ou 7 dígitos (município). A largura varia com a esfera; por isso a coluna não é o codigo_uf nem o codigo_municipio_ibge do glossário. | — | — |
| `sigla_uf` | `uf` | texto | Sigla da UF do ente. | — | — |
| `anexo` | `anexo` | texto | Anexo da DCA: DCA-Anexo I-AB, I-C, I-D, I-E, I-F, I-G ou I-HI (a fonte já trocou o rótulo do mesmo anexo entre anos, com e sem o prefixo DCA). | — | — |
| `rotulo_anexo` | `rotulo` | texto | Rótulo do bloco do anexo (Padrão ou o título de um bloco específico). | — | — |
| `coluna_anexo` | `coluna` | texto | Coluna do anexo: uma data de saldo (por exemplo 31/12/2024) ou um tipo de valor (por exemplo Despesas Empenhadas). Mistura os dois, por isso fica como texto. | — | — |
| `codigo_conta` | `cod_conta` | texto | Código da conta na DCA, como a fonte publica (por exemplo P1.0.0.0.0.00.00 nas contas padronizadas e DI3.1.91.00.00.00 na despesa). | — | — |
| `nome_conta` | `conta` | texto | Nome da conta, com o código à frente. | — | — |
| `valor` | `valor` | decimal | Valor da conta na coluna do anexo, em reais, com duas casas decimais. Pode ser negativo. | R$ | — |
| `populacao` | `populacao` | inteiro | População do ente usada pelo Tesouro no exercício. | habitantes | — |

## No lake

- Dataset `siconfi/dca`, particionado por `ano`; um Parquet por bruto vigente (por ano e recorte de entes).
- O conversor lê só a versão vigente de cada bruto (a de carimbo mais novo) e pula o que o lake já tem pelo sha256 do bruto e pela versão do contrato.
- O Parquet é tipado: nomes e tipos vêm do contrato de colunas do fetcher (`contratos/<dataset_id>.columns.toml`), que também guarda a chave de cada coluna na fonte. Os códigos ficam como texto, mesmo quando a API os manda como número (`codigo_ente_ibge`, `cnpj`, as contas). Uma chave nova na fonte faz a conversão do arquivo falhar até o contrato declará-la; um valor fora do tipo declarado também (só uma fração mínima, 0,1%, vira nulo, e a contagem fica no rodapé do Parquet, `quantilica.cast_nulls`).

## Cuidados de uso

- **O rótulo do anexo muda entre anos**: a fonte usa `Anexo I-AB` e `DCA-Anexo I-AB` para o mesmo anexo. Normalize antes de comparar anos.
- **`coluna_anexo` mistura datas e tipos de valor** (`31/12/2024` num anexo, `Despesas Pagas` em outro), por isso é texto; só some `valor` dentro do mesmo `anexo` e `coluna_anexo`.
- **`valor` é `decimal(18,2)`**: soma exata em reais. Se a fonte entregar um valor com mais de duas casas, ele vira nulo (e entra em `quantilica.cast_nulls`) quando raro e derruba a conversão do arquivo quando passa de 0,1% das linhas; na DCA de 2016 e de 2024 inteiras (370 mil linhas) nenhum falhou.
- **As contas são hierárquicas** (`P1.0.0.0.0.00.00` é o Ativo e as demais detalham-no; `TotalDespesas` e `DI3.1.91.00.00.00`, a despesa por elemento): escolha um nível antes de somar, ou as linhas se contam mais de uma vez.
- **Município sem DCA devolve vazio**, não erro; Brasília não tem linha (o DF é um ente só).
- Conferido em 2026-12-09 com o fetcher 0.1.0 (lake = bruto: 137.602 linhas).

## Exemplos

```python
import polars as pl

dca = pl.scan_parquet("lake/siconfi/dca/**/*.parquet", hive_partitioning=True)
# Despesas empenhadas dos estados e do DF em 2024 (anexo I-D, conta de total; os códigos de 2 dígitos)
dca.filter(
    (pl.col("anexo") == "DCA-Anexo I-D")
    & (pl.col("coluna_anexo") == "Despesas Empenhadas")
    & (pl.col("codigo_conta") == "TotalDespesas")
    & (pl.col("codigo_ente_ibge").str.len_chars() == 2)
).group_by("codigo_ente_ibge").agg(pl.col("valor").sum()).collect()
```

## Referências

- API do SICONFI: https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca
- SICONFI: https://siconfi.tesouro.gov.br
