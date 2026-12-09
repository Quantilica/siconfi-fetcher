"""Brutos sintéticos com as colunas reais de cada dataset (conferidas na API)."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

from siconfi_fetcher.bruto import gravar_versao
from siconfi_fetcher.storage import DataRepository

AGORA = dt.datetime(2026, 12, 9, 8, 0, tzinfo=dt.UTC)
DIA = AGORA.date()


def linhas(dataset: str, ano: int = 2024, periodo: int = 3) -> list[dict[str, Any]]:
    """Linhas de exemplo (nulos, inteiros-código, decimais e inteiros em ``valor``)."""
    if dataset == "entes":
        return [
            {
                "cod_ibge": 35,
                "ente": "São Paulo",
                "capital": "0  ",
                "regiao": "SE",
                "uf": "BR",
                "esfera": "E",
                "exercicio": 2026,
                "populacao": 46024937,
                "cnpj": "46379400000150",
            },
            {
                "cod_ibge": 3550308,
                "ente": "São Paulo",
                "capital": "1  ",
                "regiao": "SE",
                "uf": "SP",
                "esfera": "M",
                "exercicio": 2026,
                "populacao": 12396372,
                "cnpj": "46395000000139",
            },
            {
                "cod_ibge": 1100015,
                "ente": "Alta Floresta D'Oeste",
                "capital": "0  ",
                "regiao": "NO",
                "uf": "RO",
                "esfera": "M",
                "exercicio": 2026,
                "populacao": 21494,
                "cnpj": "04092672000125",
            },
        ]
    if dataset == "extrato-entregas":
        return [
            {
                "exercicio": ano,
                "cod_ibge": 35,
                "populacao": 46024937,
                "instituicao": "Governo do Estado de São Paulo",
                "entregavel": "RREO",
                "periodo": p,
                "periodicidade": "B",
                "status_relatorio": "HO",
                "data_status": f"{ano}-0{p}-28T10:00:00Z",
                "forma_envio": "XML",
                "tipo_relatorio": None,
            }
            for p in (1, 2, 3)
        ]
    if dataset == "dca":
        return [
            {
                "exercicio": ano,
                "instituicao": "Governo do Estado de São Paulo",
                "cod_ibge": 35,
                "uf": "SP",
                "anexo": "DCA-Anexo I-AB",
                "rotulo": "Padrão",
                "coluna": f"31/12/{ano}",
                "cod_conta": "P1.0.0.0.0.00.00",
                "conta": "1.0.0.0.0.00.00 - Ativo",
                "valor": 535013703693.59,
                "populacao": 46024937,
            },
            {
                "exercicio": ano,
                "instituicao": "Governo do Estado de São Paulo",
                "cod_ibge": 35,
                "uf": "SP",
                "anexo": "DCA-Anexo I-C",
                "rotulo": "Padrão",
                "coluna": "Despesas Empenhadas",
                "cod_conta": "P3.0.0.0.0.00.00",
                "conta": "Despesas",
                "valor": 1000,
                "populacao": 46024937,
            },
        ]
    if dataset == "rreo":
        return [
            {
                "exercicio": ano,
                "demonstrativo": "RREO",
                "periodo": periodo,
                "periodicidade": "B",
                "instituicao": "Governo do Estado de São Paulo",
                "cod_ibge": 35,
                "uf": "SP",
                "populacao": 46024937,
                "anexo": "RREO-Anexo 01",
                "esfera": "E",
                "rotulo": "Padrão",
                "coluna": "PREVISÃO INICIAL",
                "cod_conta": "ReceitasExcetoIntraOrcamentarias",
                "conta": "RECEITAS (EXCETO INTRA-ORÇAMENTÁRIAS) (I)",
                "valor": 328063237237,
            },
            {
                "exercicio": ano,
                "demonstrativo": "RREO",
                "periodo": periodo,
                "periodicidade": "B",
                "instituicao": "Prefeitura Municipal de São Paulo",
                "cod_ibge": 3550308,
                "uf": "SP",
                "populacao": 12396372,
                "anexo": "RREO-Anexo 01",
                "esfera": "M",
                "rotulo": "Padrão",
                "coluna": "PREVISÃO INICIAL",
                "cod_conta": "ReceitasExcetoIntraOrcamentarias",
                "conta": "RECEITAS (EXCETO INTRA-ORÇAMENTÁRIAS) (I)",
                "valor": 1.25,
            },
        ]
    if dataset == "rgf":
        return [
            {
                "exercicio": ano,
                "periodo": periodo,
                "periodicidade": "Q",
                "instituicao": "Governo do Estado de São Paulo",
                "cod_ibge": 35,
                "uf": "SP",
                "co_poder": poder,
                "populacao": 46024937,
                "anexo": "RGF-Anexo 01",
                "esfera": "E",
                "rotulo": "Padrão",
                "coluna": "<MR-11>",
                "cod_conta": "DespesaComPessoalBruta",
                "conta": "DESPESA BRUTA COM PESSOAL (I)",
                "valor": 7958992355.03,
            }
            for poder in ("E", "L")
        ]
    if dataset in ("msc-movimento", "msc-saldo-inicial"):
        tipo = "period_change" if dataset == "msc-movimento" else "beginning_balance"
        meses = (1, 2, 3) if dataset == "msc-movimento" else (1,)
        return [
            {
                "tipo_matriz": "MSCC",
                "cod_ibge": 35,
                "classe_conta": classe,
                "conta_contabil": f"{classe}11100000",
                "poder_orgao": "10111",
                "ano_fonte_recursos": None,
                "fonte_recursos": None,
                "funcao": None,
                "subfuncao": None,
                "exercicio": ano,
                "mes_referencia": mes,
                "educacao_saude": None,
                "data_referencia": f"{ano}-{mes:02d}-28T00:00:00Z",
                "entrada_msc": 6050 + mes,
                "natureza_despesa": None,
                "ano_inscricao": None,
                "natureza_receita": None,
                "valor": 0 if classe == 5 else 12.5 * mes,
                "natureza_conta": "D",
                "tipo_valor": tipo,
                "complemento_fonte": None,
            }
            for mes in meses
            for classe in (5, 6)
        ]
    raise KeyError(dataset)


def nome(
    dataset: str, ano: int = 2024, periodo: int = 3, ente: int = 35
) -> dict[str, Any]:
    """A entrada de catálogo que dá o caminho do bruto de ``dataset``."""
    entrada: dict[str, Any] = {"group": dataset, "base_id": dataset}
    if dataset == "entes":
        return entrada
    entrada["year"] = ano
    if dataset in ("extrato-entregas", "dca"):
        entrada["slug"] = "estados-capitais"
    elif dataset == "rreo":
        entrada["slug"] = f"bim{periodo}-estados-capitais"
    elif dataset == "rgf":
        entrada["slug"] = f"quad{periodo}-estados-capitais"
    else:
        entrada["slug"] = str(ente)
    return entrada


def construir_bruto(raiz: Path, datasets: tuple[str, ...] | None = None) -> Path:
    """Um bruto de cada dataset, como a coleta grava."""
    repo = DataRepository(raiz)
    for dataset in datasets or (
        "entes",
        "extrato-entregas",
        "dca",
        "rreo",
        "rgf",
        "msc-movimento",
        "msc-saldo-inicial",
    ):
        destino = repo.path_for_entry(nome(dataset), last_modified=DIA)
        gravar_versao(
            destino,
            linhas(dataset),
            dataset_id=dataset,
            url="http://x",
            source_id="siconfi",
            producer="siconfi",
            agora=AGORA,
        )
    return raiz
