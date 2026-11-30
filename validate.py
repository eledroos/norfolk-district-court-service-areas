"""Check the Norfolk court crosswalk and compare reopened GIS layers with MassGIS towns."""

import csv
from datetime import date
from itertools import combinations
import json
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

import geopandas as gpd
from pyproj import CRS
from shapely import get_num_coordinates, union_all


STEM = "norfolk_district_court_service_areas"
COUNTS = {
    "Brookline District Court": 1,
    "Dedham District Court": 7,
    "Milford District Court": 1,
    "Quincy District Court": 7,
    "Stoughton District Court": 4,
    "Wrentham District Court": 8,
}
FIELDS = ("court_name", "mun_count", "geo_scope", "verif_date", "partial")
PROJECTED = CRS.from_epsg(26986)
WGS84 = CRS.from_epsg(4326)
PROJECTED_TOL_M2 = 0.0001
GEOJSON_TOL_M2 = 1.0


def require(condition, message):
    if not condition:
        raise ValueError(f"Norfolk court validation failed: {message}")


def check_geometry(frame, label, name_field):
    for name, geom in zip(frame[name_field], frame.geometry, strict=True):
        require(geom is not None and not geom.is_empty, f"{label}: empty geometry for {name}")
        require(geom.geom_type in {"Polygon", "MultiPolygon"}, f"{label}: nonpolygon for {name}")
        require(geom.is_valid, f"{label}: invalid geometry for {name}")


def structure(geom):
    """A keyed profile permits equivalent single-part Polygon and MultiPolygon encodings."""
    polygons = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
    return {
        "parts": len(polygons),
        "holes_per_part": sorted(len(p.interiors) for p in polygons),
        "vertices": int(get_num_coordinates(geom)),
    }


def compare_footprints(expected, actual, tol, label):
    missing = expected.difference(actual).area
    excess = actual.difference(expected).area
    total = missing + excess
    require(total <= tol, f"{label}: missing {missing:.9g} m² and extra {excess:.9g} m² (limit {tol} m² combined)")
    return {"missing_m2": missing, "extra_m2": excess, "symmetric_difference_m2": total}


def pair_overlap(geometries):
    return sum(a.intersection(b).area for a, b in combinations(geometries, 2))


def check_layer(frame, name, crs, reference_attrs, source_by_court, source_union, tol):
    require(frame.crs is not None and frame.crs.equals(crs, ignore_axis_order=True), f"{name}: expected {crs.to_string()}, got {frame.crs}")
    require(set(FIELDS) <= set(frame.columns), f"{name}: missing attributes")
    require(len(frame) == 6 and set(frame.court_name) == set(COUNTS), f"{name}: court names/count")
    check_geometry(frame, name, "court_name")
    attrs = frame[list(FIELDS)].set_index("court_name").to_dict(orient="index")
    require(attrs == reference_attrs, f"{name}: attribute values changed")
    if crs == WGS84:
        xmin, ymin, xmax, ymax = frame.total_bounds
        require(-74 < xmin < xmax < -69 and 41 < ymin < ymax < 44, f"{name}: unexpected longitude/latitude bounds")
        frame = frame.to_crs(PROJECTED)
        check_geometry(frame, f"{name} reprojected", "court_name")

    geometries = frame.set_index("court_name").geometry
    per_court = {}
    for court, expected in sorted(source_by_court.items()):
        geom = geometries[court]
        shape_profile = structure(geom)
        require(shape_profile == structure(expected), f"{name}: part, hole or vertex count changed for {court}")
        per_court[court] = {**shape_profile, **compare_footprints(expected, geom, tol, f"{name} {court}")}

    overlap = pair_overlap(geometries)
    require(overlap <= tol, f"{name}: court polygons overlap by {overlap:.9g} m²")
    footprint = compare_footprints(source_union, union_all(geometries), tol, f"{name} countywide")
    return {"features": len(frame), **footprint, "pairwise_overlap_m2": overlap, "by_court": per_court}


def validate_outputs(towns, areas, out_dir):
    """Compare the actual exports with the selected source polygons, in square metres.

    The projected threshold of 0.0001 m² (1 cm²) allows GEOS floating-point overlay
    residuals. The GeoJSON threshold of 1 m², applied both to each court and to the
    whole footprint, also allows WGS84 text serialization and the inverse projection.
    No snapping, buffering, simplification or geometry repair is used in these tests.
    """
    out_dir = Path(out_dir)
    require(towns.crs is not None and towns.crs.equals(PROJECTED), "source towns must be EPSG:26986")
    require(len(towns) == 28 and towns.town.nunique() == 28, "expected exactly 28 unique source towns")
    require(towns.groupby("court_name").size().to_dict() == COUNTS, "unexpected municipality counts by court")
    check_geometry(towns, "source towns", "town")
    town_assignments = dict(zip(towns.town, towns.court_name, strict=True))
    for town, court in [("Bellingham", "Milford"), ("Brookline", "Brookline"), ("Cohasset", "Quincy")]:
        require(town_assignments.get(town) == court + " District Court", f"incorrect assignment for {town}")

    with (out_dir / "norfolk_town_court_crosswalk.csv").open(newline="", encoding="utf-8-sig") as f:
        crosswalk = list(csv.DictReader(f))
    require(len(crosswalk) == 28, "crosswalk must have 28 rows")
    require({r["town"]: r["court_name"] for r in crosswalk} == town_assignments, "crosswalk must match every source town and court")
    for row in crosswalk:
        url = urlsplit(row["source_url"])
        require(url.scheme == "https" and url.hostname in {"www.mass.gov", "mass.gov", "malegislature.gov", "www.malegislature.gov"}, f"expected an official source URL for {row['town']}")

    source_by_court = {court: union_all(group.geometry) for court, group in towns.groupby("court_name")}
    source_union = union_all(towns.geometry)
    town_overlap = pair_overlap(towns.geometry)
    require(town_overlap <= PROJECTED_TOL_M2, f"source towns overlap by {town_overlap:.9g} m²")
    reference_attrs = areas[list(FIELDS)].set_index("court_name").to_dict(orient="index")
    require(set(reference_attrs) == set(COUNTS), "missing court attributes")
    for court, attrs in reference_attrs.items():
        require(attrs["mun_count"] == COUNTS[court], f"{court}: wrong municipality count attribute")
        require(attrs["partial"] == int(court == "Milford District Court"), f"{court}: incorrect partial-service-area flag")
        require(isinstance(attrs["geo_scope"], str) and bool(attrs["geo_scope"].strip()), f"{court}: missing scope")
        value = attrs["verif_date"]
        require(isinstance(value, str) and date.fromisoformat(value).isoformat() == value, f"{court}: expected YYYY-MM-DD text")

    archive = out_dir / f"{STEM}.zip"
    with ZipFile(archive) as z:
        require(z.testzip() is None, "shapefile ZIP checksum error")
        require(len(z.namelist()) == len(set(z.namelist())), "duplicate ZIP member")
        required = {f"{STEM}.{ext}" for ext in ("shp", "shx", "dbf", "prj", "cpg")}
        require(required <= set(z.namelist()), "missing shapefile components at ZIP root")
        require(z.read(f"{STEM}.cpg").strip(), "empty shapefile character encoding")
    shapefile = gpd.read_file(f"/vsizip/{archive.resolve()}/{STEM}.shp")
    geojson_path = out_dir / f"{STEM}.geojson"
    with geojson_path.open(encoding="utf-8") as f:
        collection = json.load(f)
    require(collection.get("type") == "FeatureCollection" and len(collection["features"]) == 6, "GeoJSON must be a six-feature FeatureCollection")
    # JSON stores the ISO date as a string. Disable OGR's automatic date inference
    # so the comparison checks that text exactly as delivered.
    geojson = gpd.read_file(geojson_path, DATE_AS_STRING="YES")

    layers = {}
    for frame, name, crs, tol in [
        (areas, "dissolve", PROJECTED, PROJECTED_TOL_M2),
        (shapefile, "shapefile", PROJECTED, PROJECTED_TOL_M2),
        (geojson, "geojson", WGS84, GEOJSON_TOL_M2),
    ]:
        layers[name] = check_layer(frame, name, crs, reference_attrs, source_by_court, source_union, tol)
    return {
        "municipalities": len(crosswalk),
        "court_count": len(COUNTS),
        "source_area_m2": source_union.area,
        "source_town_overlap_m2": town_overlap,
        "projected_tolerance_m2": PROJECTED_TOL_M2,
        "geojson_roundtrip_tolerance_m2": GEOJSON_TOL_M2,
        "layers": layers,
    }
