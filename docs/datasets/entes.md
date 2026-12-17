---
dataset:
  id: entes
  fonte: siconfi
  titulo: "Entes da Federação"
  resumo: "Uma linha por ente da Federação (União, estados, DF e municípios), com população do exercício e CNPJ."
  orgao: Secretaria do Tesouro Nacional (STN/MF)
  pagina_oficial: https://siconfi.tesouro.gov.br
  licenca: "A API do Tesouro não declara licença nem termos de uso; os dados são públicos pela Lei 12.527/2011 (LAI) e o Decreto 8.777/2016 (conferido em 2026-12-09)"
  periodicidade: "retrato sobrescrito pela fonte (o fetcher o recoleta quando passam 20 horas da última conferência)"
  cobertura: {inicio: "2026", fim: em-curso}
  unidade: "um ente da Federação"
  granularidade: {espacial: "ente (União, estado, DF, município)", temporal: "exercício do retrato"}
  formato_bruto: "JSONL gzip (`.jsonl.gz`): uma linha por item da API, exatamente como veio (campos e valores sem alteração), ordenadas pelo texto da linha; o gzip não leva data, então o mesmo dado dá os mesmos bytes"
  lake: {estado: convertido, particoes: [], chave: [codigo_ente_ibge], colunas: 9}
  unidades_de_medida: {ano: "ano", populacao: "habitantes"}
  dados_pessoais: nenhum
  eras: []
  revisado_em: 2026-12-17
  versao_fetcher: 0.1.0
---

# Entes da Federação

## Resumo

Cadastro dos 5.598 entes que entregam contas ao Tesouro no SICONFI: a União, os 26 estados, o Distrito Federal e os 5.570 municípios. Traz a esfera, a região, a população do exercício e o CNPJ; é a lista de entes que as demais consultas da API pedem (`id_ente`).

## Ficha técnica

<!-- gerado:ficha -->

| Campo | Valor |
|---|---|
| Dataset | `siconfi/entes` |
| Órgão | Secretaria do Tesouro Nacional (STN/MF) |
| Página oficial | https://siconfi.tesouro.gov.br |
| Licença | A API do Tesouro não declara licença nem termos de uso; os dados são públicos pela Lei 12.527/2011 (LAI) e o Decreto 8.777/2016 (conferido em 2026-12-09) |
| Periodicidade | retrato sobrescrito pela fonte (o fetcher o recoleta quando passam 20 horas da última conferência) |
| Cobertura | 2026 a em-curso |
| Unidade (uma linha) | um ente da Federação |
| Granularidade | espacial: ente (União, estado, DF, município); temporal: exercício do retrato |
| Formato bruto | JSONL gzip (`.jsonl.gz`): uma linha por item da API, exatamente como veio (campos e valores sem alteração), ordenadas pelo texto da linha; o gzip não leva data, então o mesmo dado dá os mesmos bytes |
| Estado no lake | convertido |
| Partições | — |
| Chave | `codigo_ente_ibge` |
| Colunas | 9 |
| Unidades de medida | `ano`: ano; `populacao`: habitantes |
| Dados pessoais | nenhum |
| Eras | nenhuma |
| Revisado em | 2026-12-17 |
| Versão do fetcher | 0.1.0 |

## Origem e coleta

- **Origem:** `https://apidatalake.tesouro.gov.br/ords/siconfi/tt/entes`, uma consulta (a lista inteira, 5.598 entes, cabe numa página de até 6.000).
- **No bruto:** `entes@<AAAAMMDD>.jsonl.gz`, uma linha por ente, como a API devolveu.
- **Versões.** O carimbo `@AAAAMMDD` é o dia da coleta (a API não manda `Last-Modified` nem `ETag`). Se o conteúdo é idêntico ao da versão vigente, a cópia nova é descartada e o manifesto da vigente anota a conferência (`verificado_em`); se mudou (população nova, ente novo), as duas versões ficam lado a lado.
- **Frescor.** Conferido de novo depois de 20 horas.

## Conteúdo

- 5.598 entes em 2026-12-09: 5.570 municípios (`M`), 26 estados (`E`), o Distrito Federal (`D`) e a União (`U`); 27 capitais (`e_capital` verdadeiro, Brasília inclusa).
- Um só exercício (`2026`): o retrato traz a população do ano corrente, não uma série.
- População de 856 a 46.024.937 habitantes; todos os CNPJ têm 14 dígitos.
- Cobertura: o retrato vigente. As versões anteriores ficam no bruto.

## Variáveis

| Coluna no lake | Na fonte | Tipo | Descrição | Unidade / códigos | Período |
|---|---|---|---|---|---|
| `codigo_ente_ibge` | `cod_ibge` | texto | Código IBGE do ente, como texto: 1 (União), 2 dígitos (estado ou Distrito Federal) ou 7 dígitos (município). A largura varia com a esfera; por isso a coluna não é o codigo_uf nem o codigo_municipio_ibge do glossário. | — | — |
| `nome_ente` | `ente` | texto | Nome do ente (município, estado, Distrito Federal ou União), como a fonte publica. | — | — |
| `e_capital` | `capital` | lógico | Verdadeiro quando o ente é capital de estado (1 na fonte, que o grava com espaços à direita, como 1 seguido de dois espaços) e falso caso contrário (0). Brasília conta como capital. | — | — |
| `sigla_regiao` | `regiao` | texto | Sigla da região do ente: NO, NE, SE, SU ou CO; BR para a União. | — | — |
| `sigla_uf` | `uf` | texto | Sigla da UF do ente. Nos estados e no Distrito Federal a API manda BR (o ente é a própria UF, e o código de 2 dígitos o identifica); na União vem nulo. | — | — |
| `esfera` | `esfera` | texto | Esfera de governo do ente: U (União), E (estado), D (Distrito Federal) ou M (município). | — | — |
| `ano` | `exercicio` | inteiro | Exercício da população do retrato: o ano corrente, não uma série. | ano | — |
| `populacao` | `populacao` | inteiro | População do ente no exercício; a da União não é a do país. | habitantes | — |
| `cnpj` | `cnpj` | texto | CNPJ do ente, 14 dígitos, sem máscara. | — | — |

## No lake

- Dataset `siconfi/entes`, sem partição: é um retrato sobrescrito inteiro e sem data no dado, então fica sem `ano=` e o lake guarda só o retrato vigente; as versões anteriores continuam no bruto como acervo.
- O conversor lê só a versão vigente de cada bruto (a de carimbo mais novo) e pula o que o lake já tem pelo sha256 do bruto e pela versão do contrato.
- O Parquet é tipado: nomes e tipos vêm do contrato de colunas do fetcher (`contratos/<dataset_id>.columns.toml`), que também guarda a chave de cada coluna na fonte. Os códigos ficam como texto, mesmo quando a API os manda como número (`codigo_ente_ibge`, `cnpj`, as contas). Uma chave nova na fonte faz a conversão do arquivo falhar até o contrato declará-la; um valor fora do tipo declarado também (só uma fração mínima, 0,1%, vira nulo, e a contagem fica no rodapé do Parquet, `quantilica.cast_nulls`).

## Cuidados de uso

- **`sigla_uf` não identifica o estado nos estados e no DF.** A API manda `BR` para os 27; ligue pelo `codigo_ente_ibge` (os 2 primeiros dígitos do código de 7 dígitos de um município são os do estado). Os relatórios (`dca`, `rreo`, `rgf`) trazem a sigla (`SP`). Conferido em 2026-12-09 com o fetcher 0.1.0.
- **`e_capital` é lógico.** A fonte grava `'1  '` e `'0  '`, com espaços à direita; o lake já converte (verdadeiro para capital).
- **`codigo_ente_ibge` é texto de largura variável** (1, 2 ou 7 dígitos), não o `codigo_uf` nem o `codigo_municipio_ibge` do glossário; some e compare como texto.
- **`populacao` da União** (8.569.324) não é a população do Brasil; use a do IBGE para o país.
- **A lista é a do exercício corrente**: o retrato não traz a história da população nem dos entes.

## Exemplos

```python
import polars as pl

entes = pl.read_parquet("lake/siconfi/entes/*.parquet")
entes.filter(pl.col("esfera") == "M").sort("populacao", descending=True).head(10)
```

## Referências

- API do SICONFI (entes): https://apidatalake.tesouro.gov.br/ords/siconfi/tt/entes
- SICONFI: https://siconfi.tesouro.gov.br
