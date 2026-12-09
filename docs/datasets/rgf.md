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
  lake: {estado: convertido, particoes: [ano, periodo], chave: [cod_ibge, instituicao, co_poder, anexo, rotulo, coluna, cod_conta, conta], colunas: 14}
  unidades_de_medida: {valor: "R$ (R$ e percentuais na mesma coluna: ver Cuidados de uso)", exercicio: "ano", populacao: "habitantes"}
  dados_pessoais: nenhum
  eras: []
  revisado_em: 2026-12-09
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
| Chave | `cod_ibge`, `instituicao`, `co_poder`, `anexo`, `rotulo`, `coluna`, `cod_conta`, `conta` |
| Colunas | 14 |
| Unidades de medida | `valor`: R$ (R$ e percentuais na mesma coluna: ver Cuidados de uso); `exercicio`: ano; `populacao`: habitantes |
| Dados pessoais | nenhum |
| Eras | nenhuma |
| Revisado em | 2026-12-09 |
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
| `exercicio` | `exercicio` | inteiro | Exercício (ano) de referência | AAAA | todo |
| `periodicidade` | `periodicidade` | texto | Periodicidade do relatório | `Q` quadrimestral | todo |
| `instituicao` | `instituicao` | texto | Nome da instituição que entregou (governo, prefeitura, assembleia, câmara, tribunal...) | texto | todo |
| `cod_ibge` | `cod_ibge` | texto | Código IBGE do ente | 1 (União), 2 dígitos (estado ou DF) ou 7 dígitos (município) | todo |
| `uf` | `uf` | texto | Sigla da UF do ente | AC...TO | todo |
| `co_poder` | `co_poder` | texto | Poder ou órgão do relatório | `E` executivo, `L` legislativo, `J` judiciário, `M` ministério público, `D` defensoria | todo |
| `populacao` | `populacao` | inteiro | População do ente usada pelo Tesouro no exercício | habitantes | todo |
| `anexo` | `anexo` | texto | Anexo do RGF | `RGF-Anexo 01`...`RGF-Anexo 06` | todo |
| `esfera` | `esfera` | texto | Esfera do ente | `E` estado ou DF, `M` município | todo |
| `rotulo` | `rotulo` | texto | Rótulo do bloco do anexo | `Padrão` e outros | todo |
| `coluna` | `coluna` | texto | Coluna do anexo (mês relativo `<MR>`...`<MR-11>`, percentual, ano, quadrimestre...) | texto; `<MR>`, `<MR-1>`...`<MR-11>`, `% sobre a RCL Ajustada`, `2024`, `Até o 2º Quadrimestre`... | todo |
| `cod_conta` | `cod_conta` | texto | Código da conta do RGF | texto | todo |
| `conta` | `conta` | texto | Nome da conta | texto | todo |
| `valor` | `valor` | decimal | Valor da conta na coluna | R$, ou percentual nas colunas que começam com `%` | todo |
| `ano` | nome do arquivo bruto | inteiro | Ano do nome do arquivo bruto (igual a `exercicio`); é a partição | AAAA | todo |
| `periodo` | nome do arquivo bruto | texto | Quadrimestre do nome do arquivo bruto; é a partição. A coluna `periodo` da fonte tem o mesmo valor e não se repete dentro do arquivo | 1 a 3 | todo |

## No lake

- Dataset `siconfi/rgf`, particionado por `ano` e `periodo` (quadrimestre); um Parquet por bruto vigente.
- A coluna `periodo` da fonte coincide com a chave de partição em todas as linhas, então o lake a guarda só na pasta (`periodo=2`); `scan_dataset` a devolve como texto.
- O conversor lê só a versão vigente de cada bruto (a de carimbo mais novo) e pula o que o lake já tem pelo sha256 do bruto. Os campos numéricos da fonte (`valor`, `populacao`, `exercicio`, `periodo`) mantêm o tipo; os códigos e rótulos ficam como texto, inclusive os inteiros (`cod_ibge`, `cnpj`); a coluna só de nulos vira texto nulo. Nenhuma chave da fonte é descartada nem renomeada.

## Cuidados de uso

- **Um relatório por poder:** some os poderes só quando o limite for do ente inteiro; o limite de despesa com pessoal é por poder.
- **`valor` mistura reais e percentuais**: as colunas que começam com `%` trazem razões (`% sobre a RCL Ajustada`). Filtre por `coluna` antes de somar.
- **A `coluna` muda de natureza por anexo**: no Anexo 01 são os marcadores `<MR>`, `<MR-1>`...`<MR-11>` (12 colunas, que parecem o mês de referência e os 11 anteriores; a API não traz legenda), anos (`2021`...`2026`) e percentuais; nos demais, quadrimestres e `VALOR`. Leia o anexo e a coluna antes de interpretar.
- **O poder `L` reúne instituições diferentes** (a assembleia e o tribunal de contas, por exemplo): `instituicao` as distingue, e somar por `co_poder` as junta.
- **Semestre:** municípios com menos de 50 mil habitantes podem optar pela periodicidade semestral (`S`), que a fase 1 não coleta (Lei de Responsabilidade Fiscal, art. 63).
- Conferido em 2026-12-09 com o fetcher 0.1.0 (lake = bruto: 44.412 linhas).

## Exemplos

```python
import polars as pl

rgf = pl.scan_parquet("lake/siconfi/rgf/**/*.parquet", hive_partitioning=True)
# Despesa bruta com pessoal do poder executivo, por ente e coluna, no quadrimestre 2 de 2025
rgf.filter(
    (pl.col("co_poder") == "E")
    & (pl.col("cod_conta") == "DespesaComPessoalBruta")
    & (pl.col("anexo") == "RGF-Anexo 01")
).group_by("cod_ibge", "coluna").agg(pl.col("valor").sum()).collect()
```

## Referências

- API do SICONFI: https://apidatalake.tesouro.gov.br/ords/siconfi/tt/rgf
- Lei de Responsabilidade Fiscal (Lei Complementar 101/2000): https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp101.htm
