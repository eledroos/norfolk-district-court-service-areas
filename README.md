# District Court service areas in Norfolk County, Massachusetts

This dataset maps **municipal District Court service areas derived from official sources**. Each feature combines the Norfolk County cities and towns served by one Massachusetts District Court. It covers all 28 municipalities, including detached Brookline and Cohasset and the islands present in the MassGIS source. The polygons were constructed for this project. The Commonwealth publishes the underlying municipal boundaries and court assignments separately.

**Edition of November 30, 2026.** The MassGIS shapefile was downloaded and the six court pages, the Bellingham court directory, and the statute were checked on that date. The MassGIS Municipalities page identifies its release as May 2024.

![District Court service areas with municipal boundaries, detached Brookline and Cohasset, and Bellingham assigned to Milford](norfolk_district_court_service_areas.png)

## Files

| File | Use |
|---|---|
| [Shapefile ZIP](norfolk_district_court_service_areas.zip) | Six projected features. The archive contains the matching SHP, SHX, DBF, PRJ, and UTF-8 CPG at its root. |
| [GeoJSON](norfolk_district_court_service_areas.geojson) | The same six features and attributes, in WGS84 longitude/latitude. |
| [Municipality crosswalk](norfolk_town_court_crosswalk.csv) | The 28 included municipalities, their courts, and the source URL for each assignment. |
| [Preview map](norfolk_district_court_service_areas.png) | 2,640 × 1,760 PNG. Thin lines show municipal boundaries within a service area. |
| [Validation results](validation.json) | Source schemas, counts, per-court topological checks, export comparisons, tolerances, and GIS library versions. |
| [Build script](build.py), [map renderer](render_map.py), [validation code](validate.py), [dependencies](requirements.txt) | Rebuild the data and preview with Python 3.12. |
| [MassGIS source ZIP](sources/townssurvey_shp.zip) and [court assignments](sources/court_assignments.json) | Pinned statewide geometry and the verified lists of whole municipalities for the six courts, including Milford's out-of-county towns. |

## Court assignments

Each court name links to the Massachusetts Trial Court page whose overview lists the municipalities it serves.

| District Court | Included | Municipalities in Norfolk County |
|---|---:|---|
| [Brookline](https://www.mass.gov/locations/brookline-district-court) | 1 | Brookline |
| [Dedham](https://www.mass.gov/locations/dedham-district-court) | 7 | Dedham, Dover, Medfield, Needham, Norwood, Wellesley, Westwood |
| [Milford](https://www.mass.gov/locations/milford-district-court) | 1 | Bellingham |
| [Quincy](https://www.mass.gov/locations/quincy-district-court) | 7 | Braintree, Cohasset, Holbrook, Milton, Quincy, Randolph, Weymouth |
| [Stoughton](https://www.mass.gov/locations/stoughton-district-court) | 4 | Avon, Canton, Sharon, Stoughton |
| [Wrentham](https://www.mass.gov/locations/wrentham-district-court) | 8 | Foxborough, Franklin, Medway, Millis, Norfolk, Plainville, Walpole, Wrentham |

**Milford.** The court also serves Hopedale, Mendon, Milford, and Upton, all in Worcester County. Bellingham is the only Norfolk municipality in that service area, even though the courthouse is in Milford. The feature follows Bellingham's boundary and carries the partial-area flag. The state directory independently identifies Milford as Bellingham's District Court. [Courts serving Bellingham](https://www.mass.gov/info-details/courts-serving-bellingham)

**Quincy and Scituate.** Chapter 218, section 1 gives the District Court of East Norfolk, held at Quincy, concurrent criminal jurisdiction with the Second District Court of Plymouth over the part of Scituate described in chapter 394 of the Acts of 1912. Scituate lies in Plymouth County. This layer excludes that historical submunicipal area and all other Scituate territory. Quincy's seven listed Norfolk municipalities, including detached Cohasset, comprise its feature. [M.G.L. c. 218, § 1](https://malegislature.gov/Laws/GeneralLaws/PartIII/TitleI/Chapter218/Section1) · [Acts of 1912, c. 394](https://archives.lib.state.ma.us/entities/archivalmaterial/f75e4e81-a43d-4741-915c-a73bf810cb51)

## Municipal geography

MassGIS publishes several versions of the survey-based municipal boundaries. This build uses **`TOWNSSURVEY_POLYM`**, the full-detail multipart layer. It has one record per municipality statewide. The state describes the coast as following the upland side of tidal flats and rocky intertidal zones, based on MassDEP's 1:12,000 wetlands mapping. The product follows the source coastline and its included water polygons. It does not delineate seaward limits of court jurisdiction. [MassGIS Municipalities metadata](https://www.mass.gov/info-details/massgis-data-municipalities) · [Official shapefile archive](https://s3.us-east-1.amazonaws.com/download.massgis.digital.mass.gov/shapefiles/state/townssurvey_shp.zip)

| Polygon layer inspected | Statewide records | Treatment |
|---|---:|---|
| `TOWNSSURVEY_POLY` | 1,239 | Separate records for islands and other pieces. Its `COASTAL_PO` field (documented as `COASTAL_POLY`) distinguishes land from water records. |
| `TOWNSSURVEY_POLYM` | 351 | Full-detail town polygons used in the dissolve. Islands and other detached pieces share their municipality's record. |
| `TOWNSSURVEY_POLYM_GENCOAST` | 351 | Uses a generalized coastline for display. The data and preview here both use the full-detail version. |

For each Norfolk municipality, the build compared its multipart geometry with the union of **all** its separate source pieces. The footprints matched exactly. Those 50 pieces include 48 coded land and two coded water, one each in Dedham and Milton. This preserves the water that MassGIS assigned to these municipalities. The build retains all component polygons through the court dissolve, merging pieces where they share an edge. The resulting Quincy feature has 19 parts.

The MassGIS inventory search found no published individual District Court service-area polygon layer to use for this project. Two related products serve other purposes. DA Districts maps prosecutor districts, and Courthouses maps building locations as points. [MassGIS data inventory](https://www.mass.gov/info-details/massgis-data-layers) · [DA Districts](https://www.mass.gov/info-details/massgis-data-da-districts) · [Courthouses](https://www.mass.gov/info-details/massgis-data-courthouses)

## Processing and attributes

1. Read the full-detail municipal shapefile in its native NAD83 / Massachusetts Mainland State Plane projection, **EPSG:26986**, with metre coordinates. The build inspects the polygon variants and records their field names, data types, CRS, and record counts in the validation file.
2. Select municipalities by the combined state/county FIPS code, `FIPS_STCO = 25021`, and independently check that `COUNTY = NORFOLK` yields the same MassGIS town IDs. Match the verified whole-municipality lists to these 28 names after converting the uppercase source names to title case. Check for duplicates, unknown names, and missing assignments before performing the one-to-one join.
3. Group the 28 source polygons by court and take their geometric union in the projected CRS. Shared internal town boundaries disappear from the court features. No simplification, smoothing, snapping, buffering, hull construction, or geometry repair is applied.
4. Write the shapefile in EPSG:26986. Transform those same features to **WGS84, EPSG:4326**, for RFC 7946 GeoJSON with longitude first, latitude second, and 15 decimal places of coordinate precision. The number of digits preserves the transformation and does not imply survey accuracy.
5. Reopen both exports, run the checks below, and draw the preview from the same joined towns and dissolved features.

The two vector formats share the following fields. All names fit the shapefile ten-character limit.

| Field | Type | Meaning |
|---|---|---|
| `court_name` | Text | Full public name of the serving District Court. |
| `mun_count` | Integer | Number of whole municipalities included in this feature. |
| `geo_scope` | Text | Norfolk County. For Milford the value is `Norfolk County portion (Bellingham only)`. |
| `partial` | Integer | 1 if the court page lists any whole municipalities outside the county, otherwise 0. Milford is 1. Quincy's limited Scituate provision is recorded above and falls outside this whole-municipality flag. |
| `verif_date` | Text | Date the court assignments were checked, in YYYY-MM-DD format. Rebuilding the edition retains this date. |

The CSV fields are `town` (municipality name), `court_name` (the matching vector field), and `source_url` (the official court overview). The municipal polygons represent the MassGIS release and its coastline convention. The court boundaries express the listed whole-town assignments as of verification. Case-specific venue rules and overlapping jurisdiction beyond those assignments are outside the mapped scope.

## Validation

The crosswalk contains 28 distinct town names, one per selected MassGIS municipality. The build verifies six court counts, checks the special assignments for Bellingham, Brookline, and Cohasset, and compares every court feature to the union of its own source towns. All source and output geometries passed validity and nonempty checks. The output attributes, coordinate systems, polygon-part counts, interior rings, and vertex counts survived both exports.

All area measurements below use EPSG:26986. The countywide source union covers **1,060,457,920.40 m²**. Missing and extra area are measured by geometric difference in each direction. Overlap is the sum of pairwise intersection areas between distinct court features. Touching along a boundary contributes zero area.

| Check on the delivered files | Countywide symmetric difference from source union | Pairwise overlap |
|---|---:|---:|
| In-memory dissolve | 0 m² | 0 m² |
| Reopened shapefile | 0 m² | 0 m² |
| Reopened GeoJSON, projected back to EPSG:26986 | 0.0000002414 m² | 0 m² |

The build permits up to 0.0001 m² (1 cm²) of floating-point overlay residue in the projected comparisons. It permits 1 m² per court and for the countywide comparison after the GeoJSON coordinate transformation, text serialization, and inverse transformation. The same thresholds apply to total pairwise overlap. The measured GeoJSON residual is below one square millimetre. The preview was also inspected visually for Brookline, Cohasset, and Bellingham.

## Reproduce this edition

From the extracted project folder, use Python 3.12 and run

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python build.py --out-dir rebuilt
```

The build writes the shapefile ZIP, GeoJSON, CSV, PNG, and validation JSON into `rebuilt/`. The bundled geometry archive and court assignment snapshot allow the build to run offline once the dependencies are installed. If the geometry archive is missing, the script fetches it from the official URL. It verifies the archive SHA-256 in both cases. A new MassGIS release with a different checksum requires review. The original archive SHA-256 is `fa28c827471a88698ec0bfc7ce11b6957cfbf93f4e1e15c980e8d04410a9537d`.

For another copy of the same source archive, add `--source /path/to/townssurvey_shp.zip`. To refresh the edition, recheck the official overviews and statute, record the new verification date and assignments, and rerun the geometry and coverage checks against the chosen municipal release.
