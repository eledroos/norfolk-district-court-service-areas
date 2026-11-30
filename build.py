"""Build the Norfolk County municipal District Court service areas."""

import argparse
import hashlib
import json
import shutil
import tempfile
import urllib.request
from datetime import date
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import geopandas as gpd
import pandas as pd
import pyogrio
import shapely


ROOT = Path(__file__).resolve().parent
STEM = "norfolk_district_court_service_areas"
TABLE = "norfolk_town_court_crosswalk.csv"
ARCHIVE_URL = (
    "https://s3.us-east-1.amazonaws.com/download.massgis.digital.mass.gov/"
    "shapefiles/state/townssurvey_shp.zip"
)
ARCHIVE_SHA256 = "fa28c827471a88698ec0bfc7ce11b6957cfbf93f4e1e15c980e8d04410a9537d"
POLYGONS = ("TOWNSSURVEY_POLY", "TOWNSSURVEY_POLYM", "TOWNSSURVEY_POLYM_GENCOAST")
SELECTED = "TOWNSSURVEY_POLYM"


def check_archive(path):
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != ARCHIVE_SHA256:
        raise ValueError(
            f"MassGIS ZIP fingerprint changed: {actual}. Use the bundled source for "
            "this edition, or review the new data before updating the fingerprint."
        )


def source_archive(path):
    if path.exists():
        check_archive(path)
        return path
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        fetched = Path(tmp) / path.name
        with urllib.request.urlopen(ARCHIVE_URL, timeout=120) as src, fetched.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        check_archive(fetched)
        fetched.replace(path)
    return path


def layer_path(archive, name):
    return f"/vsizip/{archive.resolve()}/{name}.shp"


def load_towns(archive, assignments):
    """Join by municipality only after independently selecting the county by FIPS."""
    source = pyogrio.read_dataframe(layer_path(archive, SELECTED))
    if source.crs.to_epsg() != 26986 or len(source) != 351:
        raise ValueError("Unexpected statewide source CRS or municipality count")
    if not source.TOWN.is_unique or not source.TOWN_ID.is_unique:
        raise ValueError("Statewide source contains duplicate town names or IDs")
    source["town"] = source.TOWN.str.title()
    county = source.loc[source.FIPS_STCO == 25021].copy()
    if set(county.COUNTY) != {"NORFOLK"} or len(county) != 28:
        raise ValueError("Norfolk FIPS selection failed the county name/count check")
    if set(source.loc[source.COUNTY == "NORFOLK", "TOWN_ID"]) != set(county.TOWN_ID):
        raise ValueError("Norfolk county name and FIPS selections disagree")
    if county.geometry.isna().any() or county.is_empty.any() or not county.is_valid.all():
        raise ValueError("Unexpected null, empty, or invalid input geometry")

    rows = [
        (town, item["court_name"], item["source_url"])
        for item in assignments["courts"]
        for town in item["municipalities"]
    ]
    table = pd.DataFrame(rows, columns=["town", "court_name", "source_url"])
    if not table.town.is_unique or not set(table.town) <= set(source.town):
        raise ValueError("Court list contains a duplicate or unknown municipality")
    uncovered = set(county.town) - set(table.town)
    if uncovered:
        raise ValueError(f"Norfolk towns without a court: {sorted(uncovered)}")
    joined = county[["town", "geometry"]].merge(table, on="town", validate="one_to_one")
    return joined.sort_values("town").reset_index(drop=True)


def inspect_source(archive, towns):
    """Record polygon schemas and test the multipart layer's actual treatment of water."""
    layers = {}
    for layer in POLYGONS:
        info = pyogrio.read_info(layer_path(archive, layer))
        layers[layer] = {
            "statewide_records": int(info["features"]),
            "crs": info["crs"],
            "fields": dict(zip(info["fields"].tolist(), info["dtypes"].tolist())),
        }
    pieces = pyogrio.read_dataframe(
        layer_path(archive, "TOWNSSURVEY_POLY"), where="FIPS_STCO = 25021"
    )
    # Compare all records, including any flagged water pieces, for each municipality.
    by_town = pieces.dissolve(by="TOWN").geometry
    if set(by_town.index) != set(towns.town.str.upper()):
        raise ValueError("The single-part and multipart source layers cover different towns")
    differences = [
        geom.symmetric_difference(by_town[town.upper()]).area
        for town, geom in zip(towns.town, towns.geometry)
    ]
    if max(differences) > 0.0001:
        raise ValueError("Source polygon variants differ beyond the expected tolerance")
    return {
        "archive_url": ARCHIVE_URL,
        "archive_sha256": ARCHIVE_SHA256,
        "polygon_variants": layers,
        "selected_layer": SELECTED,
        "norfolk_piece_count": len(pieces),
        "norfolk_water_coded_pieces_by_town": pieces.loc[
            pieces.COASTAL_PO == "YES", "TOWN"
        ].value_counts().to_dict(),
        "max_town_difference_from_all_singlepart_pieces_m2": max(differences),
    }


def dissolve(towns, assignments):
    areas = towns[["court_name", "geometry"]].dissolve(by="court_name")
    areas["mun_count"] = towns.groupby("court_name").size()
    full = {row["court_name"]: len(row["municipalities"]) for row in assignments["courts"]}
    areas["partial"] = (areas.mun_count < pd.Series(full)).astype("int32")
    areas["geo_scope"] = "Norfolk County"
    for court in areas.index[areas.partial == 1]:
        included = ", ".join(towns.loc[towns.court_name == court, "town"])
        areas.at[court, "geo_scope"] = f"Norfolk County portion ({included} only)"
    areas["verif_date"] = date.fromisoformat(assignments["verified_on"]).isoformat()
    return areas.reset_index()[
        ["court_name", "mun_count", "geo_scope", "partial", "verif_date", "geometry"]
    ]


def export_vectors(areas, directory):
    verified = date.fromisoformat(areas.verif_date.iloc[0])
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        shp = Path(tmp) / f"{STEM}.shp"
        pyogrio.write_dataframe(
            areas, shp, driver="ESRI Shapefile", encoding="UTF-8",
            layer_options={"RESIZE": "YES", "DBF_DATE_LAST_UPDATE": verified.isoformat()},
        )
        with ZipFile(directory / f"{STEM}.zip", "w") as archive:
            for ext in (".shp", ".shx", ".dbf", ".prj", ".cpg"):
                component = shp.with_suffix(ext)
                info = ZipInfo(component.name, (verified.year, verified.month, verified.day, 0, 0, 0))
                info.compress_type = ZIP_DEFLATED
                archive.writestr(info, component.read_bytes())

    # Project once in x,y order through GeoPandas; keep 15 decimal places on disk.
    # The RFC 7946 writer also normalizes exterior/interior ring winding.
    pyogrio.write_dataframe(
        areas.to_crs(4326), directory / f"{STEM}.geojson", driver="GeoJSON",
        layer_options={"RFC7946": "YES", "COORDINATE_PRECISION": "15"},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "sources/townssurvey_shp.zip",
                        help="Verified MassGIS archive path (downloaded if absent)")
    parser.add_argument("--out-dir", type=Path, default=ROOT, help="Destination for generated files")
    args = parser.parse_args()
    from render_map import render_map
    from validate import validate_outputs

    archive = source_archive(args.source)
    assignments = json.loads((ROOT / "sources/court_assignments.json").read_text(encoding="utf-8"))
    towns = load_towns(archive, assignments)
    source_report = inspect_source(archive, towns)
    areas = dissolve(towns, assignments)
    args.out_dir.mkdir(exist_ok=True, parents=True)
    # Only replace published files after successful export, round-trip tests and rendering.
    with tempfile.TemporaryDirectory(dir=args.out_dir) as tmp:
        stage = Path(tmp)
        towns[["town", "court_name", "source_url"]].to_csv(stage / TABLE, index=False)
        export_vectors(areas, stage)
        report = validate_outputs(towns, areas, stage)
        report["source"] = source_report
        report["court_verification_date"] = assignments["verified_on"]
        report["software"] = {
            "geopandas": gpd.__version__, "shapely": shapely.__version__,
            "geos": shapely.geos_version_string, "gdal": pyogrio.__gdal_version_string__,
        }
        (stage / "validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        render_map(towns, areas, stage / f"{STEM}.png")
        for product in sorted(stage.iterdir()):
            product.replace(args.out_dir / product.name)
    print(f"Validated {len(towns)} municipalities and {len(areas)} courts. Files: {args.out_dir.resolve()}")


if __name__ == "__main__":
    main()
