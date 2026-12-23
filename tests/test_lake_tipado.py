"""Parquet tipado do lake do SICONFI (contratos de colunas): tipos, nomes e falhas."""

from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal
from importlib import resources
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("quantilica.analytics.lake")

import pyarrow as pa  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
from quantilica.analytics.lake import check_dataset  # noqa: E402
from quantilica.analytics.lake_nomes import (  # noqa: E402
    nome_conforma,
    tipo_logico_de_arrow,
    tipos_logicos_esperados,
)
from quantilica.analytics.schema import DataContract  # noqa: E402

from siconfi_fetcher.bruto import gravar_versao  # noqa: E402
from siconfi_fetcher.lake import (  # noqa: E402
    DATASETS,
    SOURCE_ID,
    contrato,
    converter,
)
from siconfi_fetcher.storage import DataRepository  # noqa: E402

from .fabrica import AGORA, DIA, construir_bruto, linhas, nome  # noqa: E402

# Contratos que subiram de versão; os demais seguem em 2.
VERSAO_DO_CONTRATO = {"msc-movimento": 3, "msc-saldo-inicial": 3}
INT32 = "int32"
DEC2 = "decimal128(18, 2)"
TS = "timestamp[us, tz=UTC]"
DATA = "date32[day]"

MSC_ESQUEMA = {
    "tipo_matriz": "string",
    "codigo_ente_ibge": "string",
    "classe_conta": INT32,
    "codigo_conta_contabil": "string",
    "codigo_poder_orgao": "string",
    "codigo_ano_fonte_recursos": "string",
    "codigo_fonte_recursos": "string",
    "codigo_funcao": "string",
    "codigo_subfuncao": "string",
    "ano": INT32,
    "mes": INT32,
    "codigo_educacao_saude": "string",
    "data_fim_mes_referencia": DATA,
    "numero_entrada_msc": INT32,
    "codigo_natureza_despesa": "string",
    "ano_inscricao": INT32,
    "codigo_natureza_receita": "string",
    "valor": "double",
    "natureza_conta": "string",
    "tipo_valor": "string",
    "codigo_complemento_fonte": "string",
    "financeiro_permanente": "string",
    "divida_consolidada": "string",
}
# As partições vêm da pasta: não ficam dentro do Parquet.
PARTICOES = {
    "entes": set(),
    "extrato-entregas": {"ano"},
    "dca": {"ano"},
    "rreo": {"ano", "periodo"},
    "rgf": {"ano", "periodo"},
    "msc-movimento": {"ano", "mes"},
    "msc-saldo-inicial": {"ano"},
}
# Colunas do contrato que a API da MSC não manda: não são gravadas no Parquet (analytics
# 0.24.0) e ficam em ``quantilica.missing_columns``.
AUSENTES_DA_FONTE = {
    "msc-movimento": {"financeiro_permanente", "divida_consolidada"},
    "msc-saldo-inicial": {"financeiro_permanente", "divida_consolidada"},
}
ESQUEMAS: dict[str, dict[str, str]] = {
    "entes": {
        "codigo_ente_ibge": "string",
        "nome_ente": "string",
        "e_capital": "bool",
        "sigla_regiao": "string",
        "sigla_uf": "string",
        "esfera": "string",
        "ano": INT32,
        "populacao": INT32,
        "cnpj": "string",
    },
    "extrato-entregas": {
        "ano": INT32,
        "codigo_ente_ibge": "string",
        "populacao": INT32,
        "nome_instituicao": "string",
        "entregavel": "string",
        "periodo": INT32,
        "periodicidade": "string",
        "status_relatorio": "string",
        "data_hora_status": TS,
        "forma_envio": "string",
        "tipo_relatorio": "string",
    },
    "dca": {
        "ano": INT32,
        "nome_instituicao": "string",
        "codigo_ente_ibge": "string",
        "sigla_uf": "string",
        "anexo": "string",
        "rotulo_anexo": "string",
        "coluna_anexo": "string",
        "codigo_conta": "string",
        "nome_conta": "string",
        "valor": DEC2,
        "populacao": INT32,
    },
    "rreo": {
        "ano": INT32,
        "demonstrativo": "string",
        "periodo": INT32,
        "periodicidade": "string",
        "nome_instituicao": "string",
        "codigo_ente_ibge": "string",
        "sigla_uf": "string",
        "populacao": INT32,
        "anexo": "string",
        "esfera": "string",
        "rotulo_anexo": "string",
        "coluna_anexo": "string",
        "codigo_conta": "string",
        "nome_conta": "string",
        "valor": "double",
    },
    "rgf": {
        "ano": INT32,
        "periodo": INT32,
        "periodicidade": "string",
        "nome_instituicao": "string",
        "codigo_ente_ibge": "string",
        "sigla_uf": "string",
        "poder": "string",
        "populacao": INT32,
        "anexo": "string",
        "esfera": "string",
        "rotulo_anexo": "string",
        "coluna_anexo": "string",
        "codigo_conta": "string",
        "nome_conta": "string",
        "valor": "double",
    },
    "msc-movimento": MSC_ESQUEMA,
    "msc-saldo-inicial": MSC_ESQUEMA,
}


@pytest.fixture
def bruto(tmp_path: Path) -> Path:
    return construir_bruto(tmp_path / "bruto")


@pytest.fixture
def lake(bruto: Path, tmp_path: Path) -> Path:
    destino = tmp_path / "lake"
    resultado = converter.convert(bruto, destino)
    assert resultado.errors == []
    return destino


def _parquets(lake: Path, dataset: str) -> list[Path]:
    return sorted((lake / SOURCE_ID / dataset).rglob("*.parquet"))


def _linhas(lake: Path, dataset: str) -> list[dict[str, Any]]:
    """As linhas de todos os Parquets de um dataset (sem as partições)."""
    saida: list[dict[str, Any]] = []
    for arquivo in _parquets(lake, dataset):
        saida.extend(pq.read_table(arquivo).to_pylist())
    return saida


def _converter_com(
    tmp_path: Path, dataset: str, rows: list[dict[str, Any]], **nome_args: int
) -> tuple[Any, Path]:
    """Converte um bruto de ``dataset`` com ``rows`` no lugar das linhas de exemplo."""
    raiz, lago = tmp_path / "b", tmp_path / "l"
    destino = DataRepository(raiz).path_for_entry(
        nome(dataset, **nome_args), last_modified=DIA
    )
    gravar_versao(
        destino,
        rows,
        dataset_id=dataset,
        url="http://x",
        source_id="siconfi",
        producer="siconfi",
        agora=AGORA,
    )
    return converter.convert(raiz, lago, datasets=[dataset]), lago


# --- contratos empacotados -------------------------------------------------------


def test_contratos_cobrem_todos_os_datasets() -> None:
    assert set(ESQUEMAS) == set(DATASETS)


@pytest.mark.parametrize("dataset", DATASETS)
def test_contrato_empacotado_e_achado_pelo_importlib_resources(dataset: str) -> None:
    recurso = (
        resources.files("siconfi_fetcher") / "contratos" / f"{dataset}.columns.toml"
    )
    assert recurso.is_file()

    contract = contrato(dataset)

    assert isinstance(contract, DataContract)
    assert contract.dataset_id == dataset
    assert contract.version == VERSAO_DO_CONTRATO.get(dataset, 2)
    assert contract.conformado
    assert contract.colunas_extras == "erro"
    assert contrato(dataset) is contract  # cache


def test_nenhum_contrato_orfao() -> None:
    pasta = resources.files("siconfi_fetcher") / "contratos"
    nomes = {
        item.name.removesuffix(".columns.toml")
        for item in pasta.iterdir()
        if item.name.endswith(".columns.toml")
    }
    assert nomes == set(DATASETS)


def test_contrato_inexistente_e_erro() -> None:
    with pytest.raises(FileNotFoundError, match="nao-existe"):
        contrato("nao-existe")


@pytest.mark.parametrize("dataset", DATASETS)
def test_definicao_nomes_e_descricoes(dataset: str) -> None:
    contract = contrato(dataset)

    contract.check_definition()
    for f in contract.fields:
        assert f.description, f"{dataset}.{f.name} sem descricao"
        assert f.description.rstrip().endswith("."), f"{dataset}.{f.name}"
        assert f.nome_na_fonte, f"{dataset}.{f.name} sem nome_na_fonte"
        assert nome_conforma(f.name), f"{dataset}.{f.name} fora do padrão"
        if f.tipo and f.tipo.startswith(("decimal", "float", "int")):
            assert f.unidade, f"{dataset}.{f.name} sem unidade"
        if f.tipo and f.tipo.startswith(("decimal", "float")):
            assert f.separador_decimal == ".", f"{dataset}.{f.name}"


@pytest.mark.parametrize("dataset", DATASETS)
def test_contrato_sobrevive_a_ida_e_volta_pelo_toml(dataset: str) -> None:
    contract = contrato(dataset)

    de_novo = DataContract.from_toml(contract.to_toml())

    assert de_novo.sha256() == contract.sha256()
    assert [f.name for f in de_novo.fields] == [f.name for f in contract.fields]


# --- uma conversão por dataset ---------------------------------------------------


@pytest.mark.parametrize("dataset", DATASETS)
def test_nomes_e_tipos_do_contrato(lake: Path, dataset: str) -> None:
    arquivos = _parquets(lake, dataset)
    assert arquivos
    ausentes = AUSENTES_DA_FONTE.get(dataset, set())
    esperado = {
        k: v
        for k, v in ESQUEMAS[dataset].items()
        if k not in PARTICOES[dataset] and k not in ausentes
    }
    for arquivo in arquivos:
        esquema = pq.read_schema(arquivo)
        assert {f.name: str(f.type) for f in esquema} == esperado
        # ordem das colunas = ordem do contrato (sem as partições e as omitidas)
        assert esquema.names == [
            f.name
            for f in contrato(dataset).fields
            if f.name not in PARTICOES[dataset] and f.name not in ausentes
        ]
        faltam = json.loads(esquema.metadata.get(b"quantilica.missing_columns", b"[]"))
        assert set(faltam) == ausentes
        for f in esquema:
            assert not pa.types.is_large_string(f.type), f.name
            assert not pa.types.is_null(f.type), f.name
            assert not pa.types.is_dictionary(f.type), f.name
            previsto = tipos_logicos_esperados(f.name)
            if previsto is not None:
                assert tipo_logico_de_arrow(str(f.type)) in previsto, f.name
    assert check_dataset(lake / SOURCE_ID / dataset) == []


@pytest.mark.parametrize("dataset", DATASETS)
def test_rodape_com_contrato_versao_e_conversor(lake: Path, dataset: str) -> None:
    arquivo = _parquets(lake, dataset)[0]
    meta = {k.decode(): v.decode() for k, v in pq.read_schema(arquivo).metadata.items()}
    assert meta["quantilica.schema_version"] == "2"
    assert meta["quantilica.contract.version"] == str(
        VERSAO_DO_CONTRATO.get(dataset, 2)
    )
    assert meta["quantilica.contract.id"] == dataset
    assert meta["quantilica.contract.sha256"] == contrato(dataset).sha256()
    assert meta["quantilica.source_id"] == SOURCE_ID
    assert "siconfi-fetcher" in meta["quantilica.converter"]
    assert not json.loads(meta.get("quantilica.cast_nulls", "{}"))
    descritor = json.loads(
        (lake / SOURCE_ID / dataset / "_dataset.json").read_text(encoding="utf-8")
    )
    assert descritor["schema_version"] == 2
    assert descritor["contract_version"] == VERSAO_DO_CONTRATO.get(dataset, 2)


def test_particoes_vem_da_pasta_e_nao_do_arquivo(lake: Path) -> None:
    base = lake / SOURCE_ID
    assert (base / "dca" / "ano=2024" / "dca_2024_estados-capitais.parquet").is_file()
    assert (
        base
        / "rreo"
        / "ano=2024"
        / "periodo=3"
        / "rreo_2024_bim3-estados-capitais.parquet"
    ).is_file()
    assert (
        base / "msc-movimento" / "ano=2024" / "mes=02" / "msc-movimento_2024_35.parquet"
    ).is_file()
    # a partição não se repete dentro do arquivo
    assert "ano" not in pq.read_schema(next((base / "dca").rglob("*.parquet"))).names
    assert (
        "periodo" not in pq.read_schema(next((base / "rgf").rglob("*.parquet"))).names
    )
    assert (
        "mes"
        not in pq.read_schema(next((base / "msc-movimento").rglob("*.parquet"))).names
    )


def test_entes_tipados(lake: Path) -> None:
    entes = {r["codigo_ente_ibge"]: r for r in _linhas(lake, "entes")}
    assert set(entes) == {"35", "3550308", "1100015"}
    sao_paulo = entes["3550308"]
    assert sao_paulo["e_capital"] is True  # "1  " na fonte
    assert entes["35"]["e_capital"] is False  # "0  "
    assert sao_paulo["ano"] == 2026
    assert sao_paulo["populacao"] == 12396372
    assert sao_paulo["cnpj"] == "46395000000139"
    assert sao_paulo["sigla_regiao"] == "SE"
    assert entes["35"]["sigla_uf"] == "BR"  # a API manda BR nos estados


def test_extrato_entregas_instante_em_utc(lake: Path) -> None:
    linha = sorted(_linhas(lake, "extrato-entregas"), key=lambda r: r["periodo"])[0]
    assert linha["data_hora_status"] == dt.datetime(2024, 1, 28, 10, 0, tzinfo=dt.UTC)
    assert linha["periodo"] == 1
    assert linha["status_relatorio"] == "HO"
    assert linha["tipo_relatorio"] is None


def test_dca_valor_decimal_exato(lake: Path) -> None:
    valores = sorted(r["valor"] for r in _linhas(lake, "dca"))
    assert valores == [Decimal("1000.00"), Decimal("535013703693.59")]


def test_rreo_e_rgf_valor_float64(lake: Path) -> None:
    assert sorted(r["valor"] for r in _linhas(lake, "rreo")) == [1.25, 328063237237.0]
    assert {r["valor"] for r in _linhas(lake, "rgf")} == {7958992355.03}


def test_msc_tipos_e_data_de_referencia(lake: Path) -> None:
    linhas_msc = _linhas(lake, "msc-movimento")
    assert len(linhas_msc) == 6
    r = next(x for x in linhas_msc if x["numero_entrada_msc"] == 6051)
    assert r["data_fim_mes_referencia"] == dt.date(2024, 1, 28)
    assert r["codigo_conta_contabil"] in {"511100000", "611100000"}
    assert r["codigo_ente_ibge"] == "35"
    assert r["classe_conta"] in {5, 6}
    # colunas que a API não mandou não são gravadas (ficam em missing_columns)
    assert "financeiro_permanente" not in r
    assert "divida_consolidada" not in r
    assert r["codigo_funcao"] is None


def test_msc_saldo_inicial_guarda_o_mes_como_coluna(lake: Path) -> None:
    # só `ano` é partição no saldo inicial: o mês fica dentro do arquivo
    assert {r["mes"] for r in _linhas(lake, "msc-saldo-inicial")} == {1}


# --- códigos, zeros e números como texto -------------------------------------------


def test_codigo_do_ente_numerico_vira_texto(tmp_path: Path) -> None:
    resultado, lago = _converter_com(tmp_path, "entes", linhas("entes"))

    assert resultado.errors == []
    codigos = {r["codigo_ente_ibge"] for r in _linhas(lago, "entes")}
    assert codigos == {"35", "3550308", "1100015"}


def test_cnpj_com_zero_a_esquerda_continua_texto(tmp_path: Path) -> None:
    rows = linhas("entes")
    assert rows[2]["cnpj"] == "04092672000125"

    resultado, lago = _converter_com(tmp_path, "entes", rows)

    assert resultado.errors == []
    por_ente = {r["codigo_ente_ibge"]: r["cnpj"] for r in _linhas(lago, "entes")}
    assert por_ente["1100015"] == "04092672000125"


def test_conta_contabil_e_orgao_com_zero_a_esquerda(tmp_path: Path) -> None:
    rows = [
        {
            **linhas("msc-saldo-inicial")[0],
            "conta_contabil": "011100000",
            "poder_orgao": "01011",
        }
    ]

    resultado, lago = _converter_com(tmp_path, "msc-saldo-inicial", rows)

    assert resultado.errors == []
    [linha] = _linhas(lago, "msc-saldo-inicial")
    assert linha["codigo_conta_contabil"] == "011100000"
    assert linha["codigo_poder_orgao"] == "01011"


def test_codigos_da_msc_que_a_api_manda_como_numero_viram_texto(
    tmp_path: Path,
) -> None:
    rows = [
        {
            **linhas("msc-movimento")[0],
            "ano_fonte_recursos": 1,
            "financeiro_permanente": 2,
            "ano_inscricao": 2024,
            "educacao_saude": "1",
            "divida_consolidada": "1",
        }
    ]

    resultado, lago = _converter_com(tmp_path, "msc-movimento", rows)

    assert resultado.errors == []
    [linha] = _linhas(lago, "msc-movimento")
    assert linha["codigo_ano_fonte_recursos"] == "1"
    assert linha["financeiro_permanente"] == "2"
    assert linha["ano_inscricao"] == 2024
    assert linha["codigo_educacao_saude"] == "1"
    assert linha["divida_consolidada"] == "1"


def test_valor_da_msc_guarda_o_ruido_de_ponto_flutuante_da_fonte(
    tmp_path: Path,
) -> None:
    """``9807075.55000001`` existe na fonte; decimal(18,2) o perderia."""
    rows = [{**linhas("msc-movimento")[0], "valor": 9807075.55000001}]

    resultado, lago = _converter_com(tmp_path, "msc-movimento", rows)

    assert resultado.errors == []
    [linha] = _linhas(lago, "msc-movimento")
    assert linha["valor"] == 9807075.55000001


def test_valor_negativo_e_percentual_da_rreo(tmp_path: Path) -> None:
    rows = [
        {**linhas("rreo")[0], "coluna": "% (b/a)", "valor": 17.19},
        {**linhas("rreo")[0], "valor": -21290071384.21},
    ]

    resultado, lago = _converter_com(tmp_path, "rreo", rows)

    assert resultado.errors == []
    assert sorted(r["valor"] for r in _linhas(lago, "rreo")) == [
        -21290071384.21,
        17.19,
    ]


# --- falhas ------------------------------------------------------------------------


def test_chave_nova_da_fonte_falha_com_mensagem_util(tmp_path: Path) -> None:
    rows = [{**linhas("dca")[0], "coluna_nova": 7}]

    resultado, lago = _converter_com(tmp_path, "dca", rows)

    assert resultado.converted == 0
    [erro] = resultado.errors
    assert "dca_2024_estados-capitais" in erro
    assert "coluna_nova" in erro
    assert "não declara" in erro
    assert not _parquets(lago, "dca")


def test_chave_obrigatoria_que_sumiu_falha(tmp_path: Path) -> None:
    rows = [{k: v for k, v in linhas("dca")[0].items() if k != "valor"}]

    resultado, lago = _converter_com(tmp_path, "dca", rows)

    assert resultado.converted == 0
    assert "valor" in resultado.errors[0]
    assert not _parquets(lago, "dca")


def test_poucos_valores_invalidos_viram_nulo_e_sao_contados(tmp_path: Path) -> None:
    modelo = linhas("dca")[0]
    rows = [{**modelo, "valor": 1.0 * i, "cod_conta": f"C{i}"} for i in range(3000)]
    rows[0]["valor"] = 1.234  # 3 casas: não cabe em decimal(18,2); 0,03% < 0,1%

    resultado, lago = _converter_com(tmp_path, "dca", rows)

    assert resultado.errors == []
    [arquivo] = _parquets(lago, "dca")
    meta = {k.decode(): v.decode() for k, v in pq.read_schema(arquivo).metadata.items()}
    assert json.loads(meta["quantilica.cast_nulls"]) == {"valor": 1}
    assert pq.read_table(arquivo).column("valor").null_count == 1
    assert check_dataset(lago / SOURCE_ID / "dca") == []


def test_muitos_valores_invalidos_derrubam_o_arquivo_com_a_coluna(
    tmp_path: Path,
) -> None:
    modelo = linhas("dca")[0]
    rows = [{**modelo, "valor": 1.234, "cod_conta": f"C{i}"} for i in range(20)]

    resultado, lago = _converter_com(tmp_path, "dca", rows)

    assert resultado.converted == 0
    [erro] = resultado.errors
    assert "valor" in erro
    assert "1.234" in erro  # exemplo da falha, na mensagem inteira
    assert not _parquets(lago, "dca")


def test_instante_invalido_derruba_o_arquivo(tmp_path: Path) -> None:
    rows = [{**linhas("extrato-entregas")[0], "data_status": "ontem"}]

    resultado, _ = _converter_com(tmp_path, "extrato-entregas", rows, ano=2024)

    assert resultado.converted == 0
    assert "data_hora_status" in resultado.errors[0]


def test_data_de_referencia_com_hora_diferente_de_zero_derruba_o_arquivo(
    tmp_path: Path,
) -> None:
    modelo = linhas("msc-movimento")[0]
    rows = [{**modelo, "data_referencia": "2024-01-28T03:00:00Z"} for _ in range(20)]

    resultado, lago = _converter_com(tmp_path, "msc-movimento", rows)

    assert resultado.converted == 0
    assert "data_fim_mes_referencia" in resultado.errors[0]
    assert "2024-01-28T03:00:00Z" in resultado.errors[0]
    assert not _parquets(lago, "msc-movimento")


def test_inteiro_com_fracao_e_falha(tmp_path: Path) -> None:
    rows = [{**linhas("entes")[0], "populacao": 1.5}]

    resultado, _ = _converter_com(tmp_path, "entes", rows)

    assert resultado.converted == 0
    assert "populacao" in resultado.errors[0]


def test_bruto_vazio_e_erro_e_nao_gera_parquet(tmp_path: Path) -> None:
    resultado, lago = _converter_com(tmp_path, "dca", [])

    assert resultado.converted == 0
    assert len(resultado.errors) == 1
    assert not _parquets(lago, "dca")


# --- MSC: colunas opcionais --------------------------------------------------------


def test_msc_so_com_as_colunas_obrigatorias_omite_as_opcionais(tmp_path: Path) -> None:
    opcionais = {
        "ano_fonte_recursos",
        "fonte_recursos",
        "funcao",
        "subfuncao",
        "educacao_saude",
        "natureza_despesa",
        "ano_inscricao",
        "natureza_receita",
        "complemento_fonte",
    }
    rows = [
        {k: v for k, v in r.items() if k not in opcionais}
        for r in linhas("msc-saldo-inicial")
    ]

    resultado, lago = _converter_com(tmp_path, "msc-saldo-inicial", rows)

    assert resultado.errors == []
    [arquivo] = _parquets(lago, "msc-saldo-inicial")
    schema = pq.read_schema(arquivo)
    esquema = {f.name: str(f.type) for f in schema}
    # as nove opcionais e as duas que a API nunca manda não são gravadas
    omitidas = {
        "codigo_ano_fonte_recursos",
        "codigo_fonte_recursos",
        "codigo_funcao",
        "codigo_subfuncao",
        "codigo_educacao_saude",
        "codigo_natureza_despesa",
        "ano_inscricao",
        "codigo_natureza_receita",
        "codigo_complemento_fonte",
    } | AUSENTES_DA_FONTE["msc-saldo-inicial"]
    assert esquema == {
        k: v for k, v in MSC_ESQUEMA.items() if k != "ano" and k not in omitidas
    }
    faltam = json.loads(schema.metadata[b"quantilica.missing_columns"])
    assert set(faltam) == omitidas
    assert pq.read_table(arquivo).num_rows == len(rows)


# --- retomada ----------------------------------------------------------------------


def test_segunda_conversao_pula_e_contrato_editado_reconverte(
    bruto: Path, lake: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    de_novo = converter.convert(bruto, lake)
    assert de_novo.converted == 0
    assert de_novo.skipped >= len(DATASETS)

    for dataset in ("dca", "msc-movimento"):
        editado = DataContract.from_toml(
            contrato(dataset)
            .to_toml()
            .replace(
                f"contract_version = {contrato(dataset).version}",
                f"contract_version = {contrato(dataset).version + 1}",
            )
        )
        monkeypatch.setattr(
            "siconfi_fetcher.lake.contrato",
            lambda _id, _e=editado: _e,
        )
        refeito = converter.convert(bruto, lake, datasets=[dataset])
        assert refeito.errors == []
        assert refeito.converted >= 1, dataset
        assert refeito.skipped == 0, dataset
        monkeypatch.undo()
