---
dataset:
  id: rgf
  fonte: siconfi
  titulo: "Relatório de Gestão Fiscal (RGF)"
  resumo: "Uma linha por conta e coluna dos anexos do RGF de um quadrimestre, por ente e poder."
  orgao: Secretaria do Tesouro Nacional (STN/MF)
  pagina_oficial: https://siconfi.tesouro.gov.br
  licenca: "A API do Tesouro não declara licença nem termos de uso; os dados são públicos pela Lei 12.527/2011 (LAI) e o Decreto 8.777/2016 (conferido em 2026-12-09)"
  periodicidade: "quadrimestral (três por ano; retificações podem chegar depois)"
  cobertura: {inicio: "2015", fim: em-curso}
  unidade: "um valor de (anexo, conta, coluna) de um ente e poder num quadrimestre"
  granularidade: {espacial: "ente e poder (recorte de 54 entes na fase 1)", temporal: "quadrimestre"}
  formato_bruto: "JSONL gzip (`.jsonl.gz`): uma linha por item da API, exatamente como veio (campos e valores sem alteração), ordenadas pelo texto da linha; o gzip não leva data, então o mesmo dado dá os mesmos bytes"
  lake: {estado: convertido, particoes: [ano, periodo], chave: [codigo_ente_ibge, nome_instituicao, poder, anexo, rotulo_anexo, coluna_anexo, codigo_conta, nome_conta], colunas: 13}
  unidades_de_medida: {valor: "R$ ou % (na mesma coluna: ver Cuidados de uso)", populacao: "habitantes"}
  dados_pessoais: nenhum
  eras: []
  revisado_em: 2026-12-17
  versao_fetcher: 0.1.0
---

# Relatório de Gestão Fiscal (RGF)

## Resumo

O RGF verifica os limites da Lei de Responsabilidade Fiscal a cada quadrimestre, por poder e órgão: despesa com pessoal (Anexo 01), dívida consolidada (02), garantias e contragarantias (03), operações de crédito (04) e disponibilidade de caixa e restos a pagar (06).

## Ficha técnica

<!-- gerado:ficha -->

| Campo | Valor |
|---|---|
| Dataset | `siconfi/rgf` |
| Órgão | Secretaria do Tesouro Nacional (STN/MF) |
| Página oficial | https://siconfi.tesouro.gov.br |
| Licença | A API do Tesouro não declara licença nem termos de uso; os dados são públicos pela Lei 12.527/2011 (LAI) e o Decreto 8.777/2016 (conferido em 2026-12-09) |
| Periodicidade | quadrimestral (três por ano; retificações podem chegar depois) |
| Cobertura | 2015 a em-curso |
| Unidade (uma linha) | um valor de (anexo, conta, coluna) de um ente e poder num quadrimestre |
| Granularidade | espacial: ente e poder (recorte de 54 entes na fase 1); temporal: quadrimestre |
| Formato bruto | JSONL gzip (`.jsonl.gz`): uma linha por item da API, exatamente como veio (campos e valores sem alteração), ordenadas pelo texto da linha; o gzip não leva data, então o mesmo dado dá os mesmos bytes |
| Estado no lake | convertido |
| Partições | `ano`, `periodo` |
| Chave | `codigo_ente_ibge`, `nome_instituicao`, `poder`, `anexo`, `rotulo_anexo`, `coluna_anexo`, `codigo_conta`, `nome_conta` |
| Colunas | 13 |
| Unidades de medida | `valor`: R$ ou % (na mesma coluna: ver Cuidados de uso); `populacao`: habitantes |
| Dados pessoais | nenhum |
| Eras | nenhuma |
| Revisado em | 2026-12-17 |
| Versão do fetcher | 0.1.0 |

## Origem e coleta

- **Origem:** `https://apidatalake.tesouro.gov.br/ords/siconfi/tt/rgf?an_exercicio=<ano>&in_periodicidade=Q&nr_periodo=<quadrimestre>&co_tipo_demonstrativo=RGF&co_poder=<poder>&id_ente=<ente>`, uma consulta por ente, poder, ano e quadrimestre. Estado e DF têm cinco poderes e órgãos (`E`, `L`, `J`, `M`, `D`); capital tem dois (`E`, `L`).
- **No bruto:** `rgf_<ano>_quad<n>-estados-capitais@<AAAAMMDD>.jsonl.gz`, com os 54 entes da fase 1. A periodicidade semestral (`S`) e o `RGF Simplificado` não entram na fase 1.
- **Versões.** Carimbo é o dia da coleta; conteúdo idêntico ao da versão vigente não gera arquivo novo.
- **Frescor.** Exercício corrente e anterior: reconsultado depois de 7 dias; anos fechados: depois de 30 dias.

## Conteúdo

- Quadrimestre 2 de 2025 coletado em 2026-12-09: 44.412 linhas de 53 entes: poder `E` (18.456, 53 entes), `L` (13.236, 53), `J` (4.795, 26), `M` (4.330, 26) e `D` (3.595, 27); 5 anexos: `RGF-Anexo 01` (36.884), `02` (4.292), `03` (958), `04` (1.058) e `06` (1.220).
- A API devolve de 2015 em diante; 2014 volta vazio.
- A consulta de um poder que o ente não tem (judiciário de município) volta vazia.

## Variáveis

| Coluna no lake | Na fonte | Tipo | Descrição | Unidade / códigos | Período |
|---|---|---|---|---|---|
| `ano` | `exercicio` | inteiro | Exercício (ano) de referência da entrega. É o mesmo valor da partição ano (o arquivo é por ano), por isso não é gravado dentro do Parquet. | ano | — |
| `periodo` | `periodo` | inteiro | Quadrimestre do demonstrativo. É o mesmo valor da partição periodo (o arquivo é por período), por isso não é gravado dentro do Parquet. | período | — |
| `periodicidade` | `periodicidade` | texto | Periodicidade do relatório; Q (quadrimestral). | — | — |
| `nome_instituicao` | `instituicao` | texto | Nome da instituição que entregou o demonstrativo (governo, prefeitura, assembleia, câmara, tribunal e outras). | — | — |
| `codigo_ente_ibge` | `cod_ibge` | texto | Código IBGE do ente, como texto: 1 (União), 2 dígitos (estado ou Distrito Federal) ou 7 dígitos (município). A largura varia com a esfera; por isso a coluna não é o codigo_uf nem o codigo_municipio_ibge do glossário. | — | — |
| `sigla_uf` | `uf` | texto | Sigla da UF do ente. | — | — |
| `poder` | `co_poder` | texto | Poder ou órgão do relatório: E (executivo), L (legislativo), J (judiciário), M (ministério público) ou D (defensoria). | — | — |
| `populacao` | `populacao` | inteiro | População do ente usada pelo Tesouro no exercício. | habitantes | — |
| `anexo` | `anexo` | texto | Anexo do RGF: RGF-Anexo 01 a RGF-Anexo 06. | — | — |
| `esfera` | `esfera` | texto | Esfera do ente: E (estado ou Distrito Federal) ou M (município). | — | — |
| `rotulo_anexo` | `rotulo` | texto | Rótulo do bloco do anexo (Padrão ou o título de um bloco específico). | — | — |
| `coluna_anexo` | `coluna` | texto | Coluna do anexo (mês relativo como <MR> a <MR-11>, percentual, ano, quadrimestre e outras), como a fonte publica. | — | — |
| `codigo_conta` | `cod_conta` | texto | Código da conta do RGF, como a fonte publica (por exemplo DespesaComPessoalBruta). | — | — |
| `nome_conta` | `conta` | texto | Nome da conta do RGF. | — | — |
| `valor` | `valor` | número | Valor da conta na coluna do anexo. É em reais, ou em percentual nas colunas cujo nome começa por % (por isso a coluna é float64, não decimal). Pode ser negativo. | R$ ou % | — |

## No lake

- Dataset `siconfi/rgf`, particionado por `ano` e `periodo` (quadrimestre); um Parquet por bruto vigente.
- A coluna `periodo` da fonte coincide com a chave de partição em todas as linhas, então o lake a guarda só na pasta (`periodo=2`); `scan_dataset` a devolve como texto.
- O conversor lê só a versão vigente de cada bruto (a de carimbo mais novo) e pula o que o lake já tem pelo sha256 do bruto e pela versão do contrato.
- O Parquet é tipado: nomes e tipos vêm do contrato de colunas do fetcher (`contratos/<dataset_id>.columns.toml`), que também guarda a chave de cada coluna na fonte. Os códigos ficam como texto, mesmo quando a API os manda como número (`codigo_ente_ibge`, `cnpj`, as contas). Uma chave nova na fonte faz a conversão do arquivo falhar até o contrato declará-la; um valor fora do tipo declarado também (só uma fração mínima, 0,1%, vira nulo, e a contagem fica no rodapé do Parquet, `quantilica.cast_nulls`).

## Cuidados de uso

- **Um relatório por poder:** some os poderes só quando o limite for do ente inteiro; o limite de despesa com pessoal é por poder.
- **`valor` mistura reais e percentuais** e por isso é `float64`, não `decimal`: as colunas cujo nome começa com `%` trazem razões (`% sobre a RCL Ajustada`). Filtre por `coluna_anexo` antes de somar.
- **A `coluna_anexo` muda de natureza por anexo**: no Anexo 01 são os marcadores `<MR>`, `<MR-1>`...`<MR-11>` (12 colunas, que parecem o mês de referência e os 11 anteriores; a API não traz legenda), anos (`2021`...`2026`) e percentuais; nos demais, quadrimestres e `VALOR`. Leia o anexo e a coluna antes de interpretar.
- **O poder `L` reúne instituições diferentes** (a assembleia e o tribunal de contas, por exemplo): `nome_instituicao` as distingue, e somar por `poder` as junta.
- **Semestre:** municípios com menos de 50 mil habitantes podem optar pela periodicidade semestral (`S`), que a fase 1 não coleta (Lei de Responsabilidade Fiscal, art. 63).
- Conferido em 2026-12-09 com o fetcher 0.1.0 (lake = bruto: 44.412 linhas).

## Exemplos

```python
import polars as pl

rgf = pl.scan_parquet("lake/siconfi/rgf/**/*.parquet", hive_partitioning=True)
# Despesa bruta com pessoal do poder executivo, por ente e coluna, no quadrimestre 2 de 2025
rgf.filter(
    (pl.col("poder") == "E")
    & (pl.col("codigo_conta") == "DespesaComPessoalBruta")
    & (pl.col("anexo") == "RGF-Anexo 01")
).group_by("codigo_ente_ibge", "coluna_anexo").agg(pl.col("valor").sum()).collect()
```

## Referências

- API do SICONFI: https://apidatalake.tesouro.gov.br/ords/siconfi/tt/rgf
- Lei de Responsabilidade Fiscal (Lei Complementar 101/2000): https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp101.htm
