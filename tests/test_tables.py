import pandas as pd
import pytest

from brazil_deforestation import rules as R
from brazil_deforestation import tables as T


def rows(items):
    out = []
    for dataset, biome, year, before, canopy, lag, ha in items:
        key = R.encode(biome, year, before, canopy, lag)
        out.append({"dataset": dataset, "key": key, "biome": R.BIOMES[biome], "year": year,
                    "before": R.BEFORE[before], "canopy_ok": canopy, "lag": lag, "ha": ha})
    return pd.DataFrame(out)


DATA = rows([
    ("gfw", 3, 2012, 1, 1, 0, 10), ("gfw", 3, 2012, 1, 1, 2, 30), ("gfw", 3, 2012, 2, 1, 9, 40),
    ("gfw", 3, 2022, 1, 1, 0, 20), ("gfw", 3, 2022, 1, 0, 0, 999),   # canopy too thin
    ("gfw", 1, 2020, 0, 1, 3, 5), ("gfw", 1, 2020, 1, 1, 9, 15),
    ("mapbiomas", 3, 2010, 1, 1, 0, 25), ("mapbiomas", 3, 2010, 1, 1, 9, 75),
])


def row(biome, dataset="gfw"):
    s = T.summary(DATA)
    return s[(s.biome == biome) & (s.dataset == dataset)].iloc[0]


def test_shares_use_matching_years():
    c = row("Cerrado")
    assert c.total_ha == 100 and c.cropland_same_year_ha == 30
    assert c.cropland_same_year_percent == pytest.approx(30)
    # Window: 40 of 80 ha cleared by 2020. The 2022 clearing is in neither number.
    assert c.cropland_within_3_years_ha == 40
    assert c.cropland_within_3_years_percent == pytest.approx(50)


def test_brazil_is_the_sum_of_its_biomes():
    assert row("Brazil").total_ha == 120
    assert row("Brazil", "mapbiomas").total_ha == 100
    assert row("Cerrado").was_planted_forest_ha == 40


def test_official_check():
    official = pd.DataFrame({"year": [2010], "primary_clearing_ha": [80.0], "secondary_clearing_ha": [1.0]})
    c = T.check_official(DATA, official)
    assert c.iloc[0].difference_percent == pytest.approx(25)


def test_repeated_key_is_refused(tmp_path):
    pd.concat([DATA, DATA]).to_csv(tmp_path / "a.csv", index=False)
    with pytest.raises(ValueError):
        T.load(tmp_path / "a.csv")


def test_land_already_farmed_is_left_out_of_the_natural_share():
    a = row("Amazônia")                 # 5 ha of old farmland, 15 ha of forest
    assert a.cropland_within_3_years_percent == pytest.approx(25)
    assert a.natural_to_cropland_within_3_years_percent == 0
