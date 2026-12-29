"""Definitions shared by the Earth Engine run and the tables.

Every cleared pixel gets one whole-number key, so Earth Engine can add up area
once and all tables come from the same sums.
"""

START, END = 2010, 2023          # clearing years, both included, both datasets
LAST_LANDCOVER = 2023            # last year of MapBiomas Collection 9
MAX_LAG = 3                      # years after clearing in which cropland counts
NO_CROP = 9                      # lag code: no cropland seen
CANOPY_PERCENT = 30              # Global Forest Watch's usual tree cover minimum

BIOMES = {1: "Amazônia", 2: "Caatinga", 3: "Cerrado",
          4: "Mata Atlântica", 5: "Pampa", 6: "Pantanal"}

# MapBiomas Collection 9 land cover codes.
# 18 agriculture, 19 temporary crops (39 soybean, 20 sugar cane, 40 rice,
# 62 cotton, 41 other), 36 perennial crops (46 coffee, 47 citrus, 35 oil palm,
# 48 other). Class 21, "mosaic of uses", mixes crops and pasture and is left out.
CROPLAND = (18, 19, 39, 20, 40, 62, 41, 36, 46, 47, 35, 48)
# Forest formations, then non-forest natural vegetation.
NATURAL = (1, 3, 4, 5, 6, 49, 10, 11, 12, 32, 29, 50)
PLANTED_FOREST = (9,)

# MapBiomas deforestation layer: value = event class * 100 + land cover code.
PRIMARY_CLEARING = 4
SECONDARY_CLEARING = 6

BEFORE = {0: "other", 1: "natural", 2: "planted forest"}


def encode(biome, year, before, canopy, lag):
    """Key for one cleared pixel. Works on numbers, arrays and ee.Image."""
    return biome * 100000 + (year - 2000) * 1000 + before * 100 + canopy * 10 + lag


def decode(key):
    key = int(key)
    return {"biome": BIOMES[key // 100000], "year": key // 1000 % 100 + 2000,
            "before": BEFORE[key // 100 % 10], "canopy_ok": bool(key // 10 % 10),
            "lag": key % 10}
