# siconfi-fetcher

[![CI](https://github.com/Quantilica/siconfi-fetcher/actions/workflows/test.yml/badge.svg)](https://github.com/Quantilica/siconfi-fetcher/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)

Coletor e conversor Lake Hive para dados abertos de **Tesouro Nacional - SICONFI (finanças de estados e municípios)** (`siconfi`), parte do ecossistema [Quantilica](https://quantilica.com).

## Instalação

### Via CLI Quantilica (recomendado)

```bash
quantilica install siconfi
```

Para instalar com suporte à conversão Parquet Lake:

```bash
quantilica install siconfi --extra analysis
```

### Como biblioteca Python

```bash
uv add siconfi-fetcher --index https://index.quantilica.com/simple/
```

Com o extra de análise analítica:

```bash
uv add 'siconfi-fetcher[analysis]' --index https://index.quantilica.com/simple/
```

### Verificar a procedência

Os wheels e sdists das releases têm atestação de build (SLSA, assinada pelo workflow de release deste repositório). Para conferir um arquivo baixado:

```bash
gh attestation verify <arquivo>.whl --repo Quantilica/siconfi-fetcher
```

## Uso via CLI

```bash
# Listar conjuntos disponíveis
quantilica siconfi list

# Verificar novos arquivos e frescor
quantilica siconfi check

# Sincronizar arquivos para o diretório local bruto
quantilica siconfi sync -o /data/siconfi

# Converter acervo bruto para o Universal Hive Parquet Lake
quantilica siconfi convert /data/siconfi /data/lake
```

## Licença

Distribuído sob licença MIT. Consulte [LICENSE](LICENSE) para mais detalhes.
