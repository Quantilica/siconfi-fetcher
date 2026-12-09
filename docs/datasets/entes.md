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
  lake: {estado: convertido, particoes: [], chave: [cod_ibge], colunas: 9}
  unidades_de_medida: {exercicio: "ano", populacao: "habitantes"}
  dados_pessoais: nenhum
  eras: []
  revisado_em: 2026-12-09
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
| Chave | `cod_ibge` |
| Colunas | 9 |
| Unidades de medida | `exercicio`: ano; `populacao`: habitantes |
| Dados pessoais | nenhum |
| Eras | nenhuma |
| Revisado em | 2026-12-09 |
| Versão do fetcher | 0.1.0 |

## Origem e coleta

- **Origem:** `https://apidatalake.tesouro.gov.br/ords/siconfi/tt/entes`, uma consulta (a lista inteira, 5.598 entes, cabe numa página de até 6.000).
- **No bruto:** `entes@<AAAAMMDD>.jsonl.gz`, uma linha por ente, como a API devolveu.
- **Versões.** O carimbo `@AAAAMMDD` é o dia da coleta (a API não manda `Last-Modified` nem `ETag`). Se o conteúdo é idêntico ao da versão vigente, a cópia nova é descartada e o manifesto da vigente anota a conferência (`verificado_em`); se mudou (população nova, ente novo), as duas versões ficam lado a lado.
- **Frescor.** Conferido de novo depois de 20 horas.

## Conteúdo

- 5.598 entes em 2026-12-09: 5.570 municípios (`M`), 26 estados (`E`), o Distrito Federal (`D`) e a União (`U`); 27 capitais (`capital = '1  '`, Brasília inclusa).
- Um só exercício (`2026`): o retrato traz a população do ano corrente, não uma série.
- População de 856 a 46.024.937 habitantes; todos os CNPJ têm 14 dígitos.
- Cobertura: o retrato vigente. As versões anteriores ficam no bruto.

## Variáveis

| Coluna no lake | Na fonte | Tipo | Descrição | Unidade / códigos | Período |
|---|---|---|---|---|---|
| `cod_ibge` | `cod_ibge` | texto | Código IBGE do ente | `1` (União), 2 dígitos (estado e DF: `35`, `53`) ou 7 dígitos (município) | todo |
| `ente` | `ente` | texto | Nome do ente | texto | todo |
| `capital` | `capital` | texto | Marca de capital; vem com espaços à direita | `'1  '` capital (27), `'0  '` não | todo |
| `regiao` | `regiao` | texto | Região do ente | `NO`, `NE`, `SE`, `SU`, `CO`; `BR` para a União | todo |
| `uf` | `uf` | texto | Sigla da UF; nos estados e no DF a API manda `BR`, e na União vem nulo | AC...TO, `BR`, nulo | todo |
| `esfera` | `esfera` | texto | Esfera de governo | `U` União, `E` estado, `D` Distrito Federal, `M` município | todo |
| `exercicio` | `exercicio` | inteiro | Exercício da população | AAAA (`2026`) | todo |
| `populacao` | `populacao` | inteiro | População do ente no exercício; a da União não é a do país (8.569.324 em 2026-12-09) | habitantes | todo |
| `cnpj` | `cnpj` | texto | CNPJ do ente | 14 dígitos | todo |

## No lake

- Dataset `siconfi/entes`, sem partição: é um retrato sobrescrito inteiro e sem data no dado, então fica sem `ano=` e o lake guarda só o retrato vigente; as versões anteriores continuam no bruto como acervo.
- O conversor lê só a versão vigente de cada bruto (a de carimbo mais novo) e pula o que o lake já tem pelo sha256 do bruto. Os campos numéricos da fonte (`valor`, `populacao`, `exercicio`, `periodo`) mantêm o tipo; os códigos e rótulos ficam como texto, inclusive os inteiros (`cod_ibge`, `cnpj`); a coluna só de nulos vira texto nulo. Nenhuma chave da fonte é descartada nem renomeada.

## Cuidados de uso

- **`uf` não identifica o estado nos estados e no DF.** A API manda `BR` para os 27; ligue pelo `cod_ibge` (os 2 primeiros dígitos do código de 7 dígitos de um município são os do estado). Os relatórios (`dca`, `rreo`, `rgf`) trazem a sigla (`SP`). Conferido em 2026-12-09 com o fetcher 0.1.0.
- **`capital` tem espaços** (`'1  '`): compare depois de aparar.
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
