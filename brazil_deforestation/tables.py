"""Turn the Earth Engine sums into the result tables.

    python -m brazil_deforestation.tables
"""
import argparse
from pathlib import Path

import pandas as pd

from . import rules as R

NAMES = {"gfw": "Global Forest Watch", "mapbiomas": "MapBiomas"}
# The three-year window needs land cover three years later, so it ends in 2020.
WINDOW_END = R.LAST_LANDCOVER - R.MAX_LAG


def load(path):
    d = pd.read_csv(path)
    if d.duplicated(["dataset", "key"]).any():
        raise ValueError("The same key appears twice")
    return d


def summary(d):
    """One row per dataset and biome, plus Brazil. Areas in hectares, shares in percent."""
    d = d[d.canopy_ok == 1]
    d = pd.concat([d, d.assign(biome="Brazil")])
    early = d[d.year <= WINDOW_END]
    wild = early[early.before == "natural"]
    by = ["dataset", "biome"]
    t = pd.DataFrame({
        "total_ha": d.groupby(by).ha.sum(),
        "cropland_same_year_ha": d[d.lag == 0].groupby(by).ha.sum(),
        f"total_to_{WINDOW_END}_ha": early.groupby(by).ha.sum(),
        "cropland_within_3_years_ha": early[early.lag <= R.MAX_LAG].groupby(by).ha.sum(),
        f"natural_to_{WINDOW_END}_ha": wild.groupby(by).ha.sum(),
        "natural_to_cropland_within_3_years_ha": wild[wild.lag <= R.MAX_LAG].groupby(by).ha.sum(),
        "was_natural_ha": d[d.before == "natural"].groupby(by).ha.sum(),
        "was_planted_forest_ha": d[d.before == "planted forest"].groupby(by).ha.sum(),
    }).fillna(0)
    t["cropland_same_year_percent"] = 100 * t.cropland_same_year_ha / t.total_ha
    t["cropland_within_3_years_percent"] = (
        100 * t.cropland_within_3_years_ha / t[f"total_to_{WINDOW_END}_ha"])
    t["natural_to_cropland_within_3_years_percent"] = (
        100 * t.natural_to_cropland_within_3_years_ha / t[f"natural_to_{WINDOW_END}_ha"])
    order = [(k, b) for k in NAMES for b in [*R.BIOMES.values(), "Brazil"]]
    return t.reindex(order).reset_index()


def yearly(d):
    d = d[d.canopy_ok == 1]
    return d.pivot_table(index=["biome", "year"], columns="dataset", values="ha",
                         aggfunc="sum", fill_value=0).reset_index()


def check_official(d, official):
    """Our MapBiomas clearing per year against MapBiomas's own published table."""
    ours = d[d.dataset == "mapbiomas"].groupby("year").ha.sum()
    t = pd.DataFrame({"ours_ha": ours, "official_ha": official.set_index("year").primary_clearing_ha})
    t.loc["2010-2023"] = t.sum()
    t["difference_percent"] = 100 * (t.ours_ha / t.official_ha - 1)
    return t.rename_axis("year").reset_index()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", type=Path, default=Path("data"))
    p.add_argument("--out", type=Path, default=Path("results"))
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    d = load(a.data / "area_by_key.csv")
    save = dict(index=False, encoding="utf-8", lineterminator="\n")
    s = summary(d)
    s.round(2).to_csv(a.out / "summary.csv", **save)
    yearly(d).round(1).to_csv(a.out / "yearly.csv", **save)
    check = check_official(d, pd.read_csv(a.data / "mapbiomas_official_brazil.csv"))
    check.round(3).to_csv(a.out / "check_mapbiomas.csv", **save)
    print(s.round(2).to_string(index=False))
    print(check.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
