# Deforestation and cropland in Brazil, 2010 to 2023

[![tests](https://github.com/Abbas47/Deforestation-Analysis-Brazil/actions/workflows/tests.yml/badge.svg)](https://github.com/Abbas47/Deforestation-Analysis-Brazil/actions/workflows/tests.yml)

How much natural vegetation did each Brazilian biome lose, and how much of it became cropland? Two well-known satellite datasets give different answers. This project measures both in the same way, at full resolution (about 30 m) on Google Earth Engine, and shows where they differ.

![Area cleared by biome in each dataset](results/totals.png)

## Main results

- **The totals are close, but the maps are not.** Global Forest Watch (GFW) shows 42.3 million hectares of tree cover loss and MapBiomas 36.4 million hectares of cleared natural vegetation. GFW is much higher in the Amazônia. MapBiomas is higher in the Cerrado, Caatinga and Pampa.
- **Cropland often comes later.** In MapBiomas, 6% of the cleared area was cropland in the same year, and 12% within three years.
- **The Cerrado has the largest area turned into cropland**, and the Pampa the largest share: 19% and 47% of the cleared area within three years (MapBiomas).
- **Not all tree cover loss is deforestation.** In the Pampa, 54% of the GFW loss was planted forest the year before, and in the Mata Atlântica 31%.

| Biome | GFW loss (Mha) | MapBiomas clearing (Mha) | Cropland within 3 years, GFW | Cropland within 3 years, MapBiomas |
|---|---:|---:|---:|---:|
| Amazônia | 25.7 | 15.5 | 2.7% | 3.6% |
| Caatinga | 1.8 | 4.5 | 2.5% | 5.1% |
| Cerrado | 9.4 | 12.1 | 9.7% | 18.7% |
| Mata Atlântica | 4.1 | 2.1 | 6.2% | 13.5% |
| Pampa | 0.3 | 1.5 | 6.3% | 46.9% |
| Pantanal | 1.0 | 0.6 | 0.1% | 0.2% |
| **Brazil** | **42.3** | **36.4** | **4.6%** | **11.6%** |

Mha is million hectares. Areas are for 2010 to 2023. The three-year shares are for land cleared from 2010 to 2020, because the land cover maps end in 2023. All numbers are in [`results/summary.csv`](results/summary.csv).

![Share of cleared land that became cropland](results/cropland.png)

## Why the two datasets differ

They measure different things:

- **GFW** maps the loss of trees taller than 5 m, whatever the cause. That includes harvested plantations and trees on farmland. This project uses the usual limit of more than 30% tree cover in 2000, so it leaves out open savanna and grassland.
- **MapBiomas** maps natural vegetation turned into land used by people, including savanna and grassland. The total here is primary vegetation only. Clearing of regrown vegetation, another 20.1 Mha in MapBiomas's own table, is not included.

This fits the pattern in the results: MapBiomas is higher in the Cerrado, Caatinga and Pampa, which have much open vegetation.

![What the GFW loss was the year before](results/before.png)

About 77% of the GFW loss was natural vegetation in MapBiomas the year before. If only that part is counted, 3.4% became cropland within three years, compared with 4.6% of all GFW loss.

## How it works

1. For each cleared pixel, find the clearing year: `lossyear` in GFW, event class 4 (primary vegetation cleared) in MapBiomas.
2. Look up the MapBiomas land cover the year before, the same year, and each of the next three years.
3. Add up the area by biome, year, earlier land cover and first cropland year.

Both datasets use the same years, biomes and cropland classes. The rules are in [`rules.py`](brazil_deforestation/rules.py).

## Checks

| Check | Result |
|---|---|
| MapBiomas clearing for each year against its [official table](https://doi.org/10.58053/MapBiomas/7STHCP) | Within 0.001% every year ([table](results/check_mapbiomas.csv)) |
| GFW loss in Brazil against published numbers ([2016 and 2023](https://www.statista.com/statistics/1331046/tree-cover-loss-in-brazil/)) | 5.38 and 2.81 Mha, both equal |
| 30,000 real pixels recalculated one by one from the raw maps | All the same |
| Automated tests | On made-up pixels and tables with known answers |

The official table covers all of Brazil, so it checks the national totals and not each biome. I found no published figures to check the cropland shares against.

## Run it

Rebuild the tables and figures from the saved sums, with no account needed:

```bash
git clone https://github.com/Abbas47/Deforestation-Analysis-Brazil.git
cd Deforestation-Analysis-Brazil
pip install .
python -m brazil_deforestation.tables
python -m brazil_deforestation.figures
```

Repeat the Earth Engine calculation, which needs a [registered project](https://developers.google.com/earth-engine/guides/access):

```bash
earthengine authenticate
python -m brazil_deforestation.earth_engine --project YOUR_PROJECT --sample --out trial   # three small areas
python -m brazil_deforestation.earth_engine --project YOUR_PROJECT --out data             # all of Brazil
```

The full run took about two hours and used more than the 150 free compute hours that a basic noncommercial project gets each month. After that Earth Engine continues more slowly. A stopped run carries on where it left off.

The saved numbers were calculated through the Earth Engine Code Editor with the same rules. On a one-degree test square, the calculation built by this Python script gave exactly the same areas. The script's own download step has not been used for a full run.

## Limits

- "Became cropland" means that cropland appears on the same pixel within three years. It does not prove that crops were the reason for the clearing. Land used as pasture for longer before planting is missed.
- MapBiomas's class "mosaic of uses", a mix of crops and pasture, is not counted as cropland.
- Cropland for both datasets comes from MapBiomas, so its mapping errors affect both.
- MapBiomas confirms clearing with the following year, so 2023, its last year, uses a different rule and is less certain.
- GFW changed its detection method over the years, so its trend over time should be read with care.
- No uncertainty ranges are given. Areas counted from maps carry the maps' own errors.

## Data

- Hansen et al. (2013), Global Forest Change v1.11, University of Maryland, shown on Global Forest Watch: [Earth Engine page](https://developers.google.com/earth-engine/datasets/catalog/UMD_hansen_global_forest_change_2023_v1_11)
- MapBiomas Project, Collection 9 of the Annual Land Cover and Land Use Maps of Brazil: [doi.org/10.58053/MapBiomas/XXUKA8](https://doi.org/10.58053/MapBiomas/XXUKA8), and its [deforestation method](https://brasil.mapbiomas.org/en/metodo-desmatamento/)
- Biome map: MapBiomas territories layer on Earth Engine

## Changes from the first version

The 2025 version calculated at 500 m, used no minimum tree cover, compared different years, and gave cropland shares that were wrong in the text. Its numbers should not be used.

Built by Abbas Najmi with the help of AI coding tools.
