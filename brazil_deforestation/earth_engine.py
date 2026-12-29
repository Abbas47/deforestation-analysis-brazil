"""Add up cleared area on Google Earth Engine at each dataset's own pixel size.

    python -m brazil_deforestation.earth_engine --project YOUR_PROJECT

Works through Brazil in one-degree squares and saves each one, so a stopped run
carries on where it left off. Only the sums are downloaded, never the maps.
"""
import argparse
import csv
import json
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from . import rules as R

GFW = "UMD/hansen/global_forest_change_2023_v1_11"
MB = "projects/mapbiomas-public/assets/brazil/lulc/collection9/"
MB_CLEARING = MB + "mapbiomas_collection90_deforestation_secondary_vegetation_v1"
MB_LANDCOVER = MB + "mapbiomas_collection90_integration_v1"
# Biome number (1 to 6, as in rules.BIOMES) on the MapBiomas pixel grid.
BIOMES = ("projects/mapbiomas-territories/assets/TERRITORIES/LULC/BRAZIL/"
          "COLLECTION10/territory-collection/4_BIOMES_3")
# Pantanal, Amazônia/Cerrado and Pampa squares for a first look.
SAMPLE = [(-57, -18), (-55, -13), (-54, -31)]


def key_image(ee, dataset):
    """Image of keys (see rules.encode) for one dataset, masked to cleared pixels."""
    cover = ee.Image(MB_LANDCOVER)
    gfw = ee.Image(GFW)
    # Known mark on every pixel: the year it was cleared, 0 where it was not.
    if dataset == "gfw":
        year = gfw.select("lossyear").unmask(0).add(2000)
        canopy = gfw.select("treecover2000").gt(R.CANOPY_PERCENT)
        grid = gfw.select("lossyear").projection()
    else:
        clearing = ee.Image(MB_CLEARING)
        year = ee.Image(0)
        for y in range(R.START, R.END + 1):
            event = clearing.select(f"classification_{y}").unmask(0).divide(100).floor()
            year = year.where(event.eq(R.PRIMARY_CLEARING), y)
        canopy = ee.Image(1)
        grid = clearing.select(f"classification_{R.START}").projection()
    year = year.rename("year")

    def is_in(y, classes):
        return (cover.select(f"classification_{y}").unmask(0)
                .remap(list(classes), [1] * len(classes), 0))

    before = ee.Image(0)
    lag = ee.Image(R.NO_CROP)
    for y in range(R.START, R.END + 1):
        here = year.eq(y)
        before = before.where(here.And(is_in(y - 1, R.NATURAL)), 1)
        before = before.where(here.And(is_in(y - 1, R.PLANTED_FOREST)), 2)
        # Longest lag first, so the earliest cropland year is what remains.
        for k in range(R.MAX_LAG, -1, -1):
            if y + k <= R.LAST_LANDCOVER:
                lag = lag.where(here.And(is_in(y + k, R.CROPLAND)), k)

    biome = ee.Image(BIOMES).unmask(0)
    b, y, p, c, l = (i.toInt() for i in (biome, year, before, canopy, lag))
    key = (b.multiply(100000).add(y.subtract(2000).multiply(1000))
           .add(p.multiply(100)).add(c.multiply(10)).add(l))
    keep = b.gt(0).And(y.gte(R.START)).And(y.lte(R.END))
    return key.updateMask(keep).toInt().rename("key"), grid


def square_sums(ee, key, grid, west, south, size, depth=0):
    """Hectares per key in one square, split in four if Earth Engine gives up."""
    box = ee.Geometry.Rectangle([west, south, west + size, south + size], None, False)
    request = (ee.Image.pixelArea().divide(10000).addBands(key).reduceRegion(
        reducer=ee.Reducer.sum().unweighted().group(groupField=1, groupName="key"),
        geometry=box, crs=grid, scale=grid.nominalScale(), maxPixels=1e10, tileScale=4))
    for attempt in range(5):
        try:
            groups = request.getInfo().get("groups", [])
            return {int(g["key"]): g["sum"] for g in groups}
        except ee.EEException as error:
            text = str(error).lower()
            too_big = "timed out" in text or "memory" in text
            if too_big and depth < 3:
                total, half = defaultdict(float), size / 2
                for i in (0, 1):
                    for j in (0, 1):
                        part = square_sums(ee, key, grid, west + i * half,
                                           south + j * half, half, depth + 1)
                        for k, v in part.items():
                            total[k] += v
                return dict(total)
            retry = any(w in text for w in ("too many", "429", "internal", "503", "unavailable"))
            if not retry or attempt == 4:
                raise
            time.sleep(5 * 2 ** attempt)


def squares(ee):
    """South-west corners of the one-degree squares that hold any biome pixel."""
    corner = ee.Image.pixelLonLat().floor()
    number = (corner.select("longitude").add(200).multiply(1000)
              .add(corner.select("latitude").add(200)).toInt())
    groups = (ee.Image.pixelArea().updateMask(ee.Image(BIOMES).gt(0)).addBands(number)
              .reduceRegion(reducer=ee.Reducer.sum().group(groupField=1, groupName="n"),
                            geometry=ee.Geometry.Rectangle([-75, -35, -28, 6], None, False),
                            scale=300, maxPixels=1e10, tileScale=4)).getInfo()["groups"]
    return [(g["n"] // 1000 - 200, g["n"] % 1000 - 200) for g in groups if g["sum"] > 0]


def run(ee, out, sample=False, workers=8):
    out.mkdir(parents=True, exist_ok=True)
    log = out / ("squares_sample.jsonl" if sample else "squares.jsonl")
    done = {}
    if log.exists():
        for line in log.read_text().splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue            # last line cut short by a stopped run
            done[row["dataset"], row["w"], row["s"]] = row["ha"]
    todo_squares = SAMPLE if sample else squares(ee)
    jobs = [(d, w, s) for d in ("gfw", "mapbiomas") for w, s in todo_squares
            if (d, w, s) not in done]
    images = {d: key_image(ee, d) for d in ("gfw", "mapbiomas")}
    print(f"{len(done)} squares already done, {len(jobs)} to do", flush=True)
    start, failed = time.time(), []
    with ThreadPoolExecutor(workers) as pool, log.open("a") as f:
        waiting = {pool.submit(square_sums, ee, *images[d], w, s, 1): (d, w, s)
                   for d, w, s in jobs}
        for n, future in enumerate(as_completed(waiting), 1):
            job = waiting[future]
            try:
                done[job] = future.result()
            except Exception as error:      # noted, reported and retried on the next run
                failed.append((job, str(error)[:200]))
                continue
            f.write(json.dumps({"dataset": job[0], "w": job[1], "s": job[2],
                                "ha": done[job]}) + "\n")
            f.flush()
            if n % 25 == 0 or n == len(jobs):
                gone = time.time() - start
                print(f"{n}/{len(jobs)}  {gone / 60:.1f} min, about "
                      f"{gone / n * (len(jobs) - n) / 60:.0f} min left", flush=True)
    if failed:
        print(f"{len(failed)} squares failed. Run the same command again to retry them.")
        for job, why in failed[:3]:
            print("  ", job, why)
        return False
    total = defaultdict(float)
    for (dataset, _, _), sums in done.items():
        for key, ha in sums.items():
            total[dataset, int(key)] += ha
    target = out / ("area_by_key_sample.csv" if sample else "area_by_key.csv")
    with target.open("w", newline="", encoding="utf-8") as f:
        table = csv.writer(f, lineterminator="\n")
        table.writerow(["dataset", "key", "biome", "year", "before", "canopy_ok", "lag", "ha"])
        for (dataset, key), ha in sorted(total.items()):
            d = R.decode(key)
            table.writerow([dataset, key, d["biome"], d["year"], d["before"],
                            int(d["canopy_ok"]), d["lag"], round(ha, 3)])
    print(f"Finished in {(time.time() - start) / 60:.1f} min: {target}")
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--project", help="Google Cloud project registered for Earth Engine")
    p.add_argument("--out", type=Path, default=Path("data"))
    p.add_argument("--sample", action="store_true", help="three squares only")
    p.add_argument("--workers", type=int, default=8)
    a = p.parse_args()
    import ee
    ee.Initialize(project=a.project, opt_url="https://earthengine-highvolume.googleapis.com")
    raise SystemExit(0 if run(ee, a.out, a.sample, a.workers) else 1)


if __name__ == "__main__":
    main()
