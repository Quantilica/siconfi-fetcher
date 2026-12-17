# SICONFI — finanças de estados e municípios (`siconfi`)

O SICONFI (Sistema de Informações Contábeis e Fiscais do Setor Público Brasileiro) é onde estados, Distrito Federal e municípios entregam à Secretaria do Tesouro Nacional (STN) as contas anuais, os relatórios fiscais bimestrais e quadrimestrais e a matriz de saldos contábeis mensal. O `siconfi-fetcher` coleta esses dados pela API do Tesouro, guarda o que ela devolveu e os converte para o lake em Parquet.

| Dataset | O que é | Endpoint da API | Desde | Página |
|---|---|---|---|---|
| `entes` | Os entes da Federação, com população e CNPJ | `entes` | retrato | [entes](datasets/entes.md) |
| `extrato-entregas` | O que cada ente entregou, por instituição, entregável e período, com situação e data | `extrato_entregas` | 2013 | [extrato-entregas](datasets/extrato-entregas.md) |
| `dca` | Declaração de Contas Anuais: balanços e execução anual | `dca` | 2013 | [dca](datasets/dca.md) |
| `rreo` | Relatório Resumido da Execução Orçamentária, por bimestre | `rreo` | 2015 | [rreo](datasets/rreo.md) |
| `rgf` | Relatório de Gestão Fiscal, por quadrimestre e poder | `rgf` | 2015 | [rgf](datasets/rgf.md) |
| `msc-movimento` | Matriz de Saldos Contábeis: movimento de cada mês | `msc_patrimonial`, `msc_orcamentaria`, `msc_controle` | 2019 | [msc-movimento](datasets/msc-movimento.md) |
| `msc-saldo-inicial` | Matriz de Saldos Contábeis: saldo inicial de janeiro | os mesmos três | 2019 | [msc-saldo-inicial](datasets/msc-saldo-inicial.md) |

## Como o Tesouro publica

- **API ORDS:** `https://apidatalake.tesouro.gov.br/ords/siconfi/tt/`. Não há download em lote: o portal de dados abertos do Tesouro só aponta para a API, e o FINBRA é um formulário que cobre só as contas anuais.
- **Limites:** uma requisição por segundo e 5.000 itens por página (`hasMore` e `offset`). A latência vai de 2 a 105 s por chamada, e conexões caem e 502 aparecem em poucas dezenas de chamadas.
- **Consulta sem dado devolve 200 com `items` vazio**, sem erro, e o mesmo acontece quando falta um parâmetro obrigatório ou quando ele está fora do que o endpoint aceita (classe de conta de outro endpoint, por exemplo). Só uma resposta sem a lista `items` é erro.
- **Espaço no valor do parâmetro** sai como `%20`; o fetcher monta a consulta assim.
- **Código do ente:** `cod_ibge` com 1 dígito é a União (`1`), com 2 dígitos é estado ou Distrito Federal e com 7 dígitos é município. O estado de São Paulo e os demais aparecem com `uf = 'BR'` em `entes`, mas com a sigla (`SP`) nos relatórios; em `entes`, `capital` vem com espaços (`'1  '`). No lake essas colunas viram `codigo_ente_ibge` (texto), `sigla_uf` e `e_capital` (lógico).
- **Rótulos que mudam:** o nome do anexo muda entre anos (`Anexo I-AB` e `DCA-Anexo I-AB`).

## O que o pacote baixa

- `quantilica siconfi sync`: a **fase 1**, que cobre os 54 entes de maior peso (26 estados, o Distrito Federal e as 27 capitais; Brasília, como ente municipal, não devolve linha: o DF é um ente só, de código 53). São cerca de 12 mil consultas por varredura completa.
- `quantilica siconfi backfill --msc`: a carga histórica da MSC, que roda em fatias com checkpoint. Os 54 entes saem primeiro; depois, os municípios do mais ao menos populoso.
- Fora do pacote por enquanto: RREO, RGF, DCA e extrato dos mais de 5 mil municípios; a matriz de encerramento (`MSCE`); a visão de saldos derivada (`msc-saldos`).

## Relação com outras fontes

- O RREO e o RGF derivam da MSC.
- O código de 7 dígitos de `codigo_ente_ibge` (`cod_ibge` na API) é o do IBGE; a ligação com a dimensão territorial fica por `ibge-referencia/municipios`.
- O `tesouro-direto` e o `rtn` são do Tesouro Nacional, mas tratam da dívida federal e do resultado do Tesouro, não destes dados.

## Quebras que valem para o conjunto

- Rótulos de anexo, de coluna e de conta mudam entre anos; cada página de dataset lista os que apareceram nas amostras conferidas.
- Reenvios: um ente pode retransmitir qualquer relatório ou MSC antigo (`status_relatorio` `RE` no extrato). O fetcher guarda cada versão do bruto.
- Dados pessoais: não há. Os dados são contas públicas de entes; o CNPJ em `entes` é de pessoa jurídica de direito público.
