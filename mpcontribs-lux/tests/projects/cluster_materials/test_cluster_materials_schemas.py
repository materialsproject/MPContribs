"""Check nullable symbol roundtrips and cross-table point-group coverage."""

from io import StringIO

import pandas as pd
import pytest
from pydantic import ValidationError

from mpcontribs.lux.projects.cluster_materials import (
    Cluster,
    ClusterMaterial,
    validate_material,
)

CSV_READ_OPTIONS = [
    pytest.param({"keep_default_na": False}, id="empty-strings"),
    pytest.param({}, id="pandas-defaults"),
    pytest.param({"dtype": {"symbol": "string"}}, id="nullable-strings"),
]


def source_tables(symbols=("D*h",), group_symbols=("D*h",)):
    """Build complete source tables and ordered atom rows for Cu dimers."""
    material = ClusterMaterial(
        compoundSystem="Cu-O",
        numberOfClusters=len(symbols),
        clusterLatticeSpaceGroup="P1",
        predictedDimensionality="0D",
        minimumAverageDistance=2.5,
        isPolar=False,
        isPiezoelectric=False,
        isEnantiomorphic=False,
        hasBatteryData=False,
        coreStructureId="mp-123",
    )
    clusters = pd.DataFrame(
        [
            dict(
                materialId="mp-1234",
                size=2,
                averageDistance=2.5,
                elements="Cu,Cu",
                isExtended=False,
                isShared=False,
                symbol=symbol,
            )
            for symbol in symbols
        ]
    )
    groups = pd.DataFrame(
        [
            dict(materialId="mp-1234", label=f"X{index}", symbol=symbol)
            for index, symbol in enumerate(group_symbols)
        ]
    )
    members = pd.DataFrame(
        [
            dict(
                materialId="mp-1234",
                clusterIndex=cluster,
                memberIndex=member,
                siteIndex=2 * cluster + member,
                imageA=0,
                imageB=0,
                imageC=0,
            )
            for cluster in range(len(symbols))
            for member in range(2)
        ]
    )
    return material, clusters, groups, members


@pytest.mark.parametrize("symbol", [None, "", float("nan"), pd.NA, pd.NaT])
@pytest.mark.parametrize("csv_options", CSV_READ_OPTIONS)
def test_nullable_symbol_survives_csv_and_legacy_validation(symbol, csv_options):
    material, clusters, groups, _ = source_tables(symbols=(symbol,))
    raw = clusters.to_dict("records")[0]
    # Preserve the original scalar: DataFrame.to_dict can turn pd.NA into None.
    raw["symbol"] = symbol
    expected = Cluster.model_validate(raw).model_dump(mode="json")
    restored = pd.read_csv(StringIO(clusters.to_csv(index=False)), **csv_options)

    if csv_options.get("keep_default_na") is False:
        assert restored.loc[0, "symbol"] == ""
    else:
        assert pd.isna(restored.loc[0, "symbol"])
    assert (
        Cluster.model_validate(restored.to_dict("records")[0]).model_dump(mode="json")
        == expected
    )
    assert expected["symbol"] is None
    assert validate_material(material, restored, groups)


def test_omitted_symbol_remains_valid_for_legacy_tables():
    material, clusters, groups, _ = source_tables()
    clusters = clusters.drop(columns="symbol")
    assert Cluster.model_validate(clusters.to_dict("records")[0]).symbol is None
    assert validate_material(material, clusters, groups)


@pytest.mark.parametrize("csv_options", CSV_READ_OPTIONS)
def test_nonempty_symbol_survives_csv(csv_options):
    material, clusters, groups, members = source_tables()
    restored = pd.read_csv(StringIO(clusters.to_csv(index=False)), **csv_options)
    assert Cluster.model_validate(restored.to_dict("records")[0]).symbol == "D*h"
    assert validate_material(material, restored, groups, members)


@pytest.mark.parametrize("symbol", [None, "", float("nan"), pd.NA, pd.NaT])
def test_memberships_still_require_a_symbol(symbol):
    material, clusters, groups, members = source_tables(symbols=(symbol,))
    with pytest.raises(
        ValueError, match="Every cluster with memberships requires a symbol"
    ):
        validate_material(material, clusters, groups, members)


def test_nonempty_symbol_keeps_length_constraint():
    _, clusters, _, _ = source_tables(symbols=("D" * 17,))
    with pytest.raises(ValidationError):
        Cluster.model_validate(clusters.to_dict("records")[0])


@pytest.mark.parametrize("symbol", [[None], {"symbol": None}, pd.Series([pd.NA])])
def test_nonscalar_symbols_are_rejected(symbol):
    _, clusters, _, _ = source_tables()
    with pytest.raises(ValidationError):
        Cluster.model_validate(clusters.to_dict("records")[0] | {"symbol": symbol})


@pytest.mark.parametrize("group_symbols", [("D*h",), ("D*h", "D*h")])
def test_repeated_cluster_symbols_cover_source_rows(group_symbols):
    assert validate_material(
        *source_tables(symbols=("D*h", "D*h"), group_symbols=group_symbols)
    )


@pytest.mark.parametrize(
    "symbols,group_symbols,error",
    [
        (("D*h", "D*h"), ("D*h", "Cs"), "cover the source point groups"),
        (("D*h", "Cs", "Cs"), ("D*h", "D*h", "Cs"), "cover the source point groups"),
        (("Cs",), ("D*h",), "must exist in clusterPointGroups"),
    ],
)
def test_missing_duplicate_coverage_and_unknown_symbols_are_rejected(
    symbols, group_symbols, error
):
    with pytest.raises(ValueError, match=error):
        validate_material(*source_tables(symbols=symbols, group_symbols=group_symbols))
