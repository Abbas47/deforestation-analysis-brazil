import numpy as np
import pytest

from brazil_deforestation import earth_engine as E
from brazil_deforestation import rules as R
from tests import fake_ee

YEARS = range(1987, 2024)
SOY, PASTURE, FOREST, PINE, MOSAIC = 39, 15, 3, 9, 21


def cover(before, year, after):
    """Land cover per year: `before` until the clearing year, then the `after` list."""
    seq = {}
    for y in YEARS:
        i = y - year
        seq[y] = before if i < 0 else after[min(i, len(after) - 1)]
    return seq


#      biome        cleared canopy  land cover history                      GFW lag/before
PIXELS = [
    ("Cerrado",        2012, 80, cover(FOREST, 2012, [SOY]),                       0, "natural"),
    ("Cerrado",        2012, 80, cover(FOREST, 2012, [PASTURE, PASTURE, SOY]),     2, "natural"),
    ("Amazônia",       2015, 90, cover(FOREST, 2015, [PASTURE] * 4 + [SOY]),       9, "natural"),
    ("Mata Atlântica", 2016, 70, cover(PINE, 2016, [PINE]),                        9, "planted forest"),
    ("Pampa",          2023, 10, cover(12, 2023, [SOY]),                           0, "natural"),
    ("Caatinga",       2010, 30, cover(4, 2010, [MOSAIC]),                         9, "natural"),
    ("Pantanal",       2022, 31, cover(11, 2022, [PASTURE, SOY]),                  1, "natural"),
    ("Cerrado",        2009, 80, cover(FOREST, 2009, [SOY]),                    None, None),
    ("Pampa",          None, 80, cover(FOREST, 2100, [FOREST]),                 None, None),
]


@pytest.fixture
def ee():
    number = {name: i for i, name in R.BIOMES.items()}
    loss = np.array([np.nan if p[1] is None else p[1] - 2000 for p in PIXELS])
    canopy = np.array([p[2] for p in PIXELS])
    landcover = {f"classification_{y}": np.array([p[3][y] for p in PIXELS]) for y in YEARS}
    clearing = {}
    for y in YEARS:
        band = np.array([200.0 + p[3][y] for p in PIXELS])
        for i, p in enumerate(PIXELS):
            if p[1] is not None and y == p[1]:
                band[i] = 400 + p[3][y - 1]     # MapBiomas stores the vegetation that was cleared
            elif p[1] is not None and y > p[1]:
                band[i] = 100 + p[3][y]
        clearing[f"classification_{y}"] = band
    # Pixel 3: its clearing was of secondary vegetation, so it must not count.
    clearing["classification_2016"][3] = 600 + PINE
    fake_ee.Image.assets = {E.GFW: {"lossyear": loss, "treecover2000": canopy},
                            E.MB_LANDCOVER: landcover, E.MB_CLEARING: clearing,
                            E.BIOMES: np.array([number[p[0]] for p in PIXELS])}
    return fake_ee


def test_gfw_pixels(ee):
    key, _ = E.key_image(ee, "gfw")
    for value, (biome, year, canopy, _, lag, before) in zip(key.a, PIXELS):
        if lag is None:
            assert value == 0
        else:
            assert R.decode(value) == {"biome": biome, "year": year, "before": before,
                                       "canopy_ok": canopy > 30, "lag": lag}


def test_mapbiomas_counts_primary_clearing_only(ee):
    key, _ = E.key_image(ee, "mapbiomas")
    counted = [i for i, v in enumerate(key.a) if v]
    assert counted == [0, 1, 2, 4, 5, 6]          # 3 secondary, 7 too early, 8 never
    assert [R.decode(key.a[i])["lag"] for i in counted] == [0, 2, 9, 0, 9, 1]
    assert [R.decode(key.a[i])["year"] for i in counted] == [2012, 2012, 2015, 2023, 2010, 2022]


def test_both_datasets_cover_the_same_years():
    assert (R.START, R.END) == (2010, 2023)


def test_key_round_trip():
    for b in R.BIOMES:
        for y in range(R.START, R.END + 1):
            for p in R.BEFORE:
                for c in (0, 1):
                    for lag in (0, 1, 2, 3, 9):
                        d = R.decode(R.encode(b, y, p, c, lag))
                        assert (d["biome"], d["year"], d["before"], d["canopy_ok"], d["lag"]) == \
                               (R.BIOMES[b], y, R.BEFORE[p], bool(c), lag)
