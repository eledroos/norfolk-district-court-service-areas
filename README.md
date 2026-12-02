# Norfolk County District Court service areas

This map shows which Massachusetts District Court serves each of Norfolk County’s **28 cities and towns**. We built the six service areas from full-detail MassGIS boundaries and Massachusetts Trial Court town lists. We downloaded the boundaries and verified the assignments on November 30, 2026. [MassGIS boundaries](https://www.mass.gov/info-details/massgis-data-municipalities) · [Court sources](sources/court_assignments.json)

**Download** the [shapefile (Massachusetts Mainland, EPSG:26986)](https://github.com/eledroos/norfolk-district-court-service-areas/releases/download/v2026.11.30/norfolk_district_court_service_areas.zip), [GeoJSON (WGS84, EPSG:4326)](https://github.com/eledroos/norfolk-district-court-service-areas/releases/download/v2026.11.30/norfolk_district_court_service_areas.geojson), or [town-to-court CSV](https://github.com/eledroos/norfolk-district-court-service-areas/releases/download/v2026.11.30/norfolk_town_court_crosswalk.csv).

![Six District Court service areas in Norfolk County, with municipal boundaries and labels for Bellingham, Brookline, and Cohasset](norfolk_district_court_service_areas.png)

Bellingham is the only Norfolk County town served by Milford District Court. Quincy serves detached Cohasset. Its concurrent criminal jurisdiction in part of Scituate falls outside this county map. [Bellingham court directory](https://www.mass.gov/info-details/courts-serving-bellingham) · [M.G.L. c. 218, § 1](https://malegislature.gov/Laws/GeneralLaws/PartIII/TitleI/Chapter218/Section1)

## Rebuild

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python build.py --out-dir rebuilt
```

[Field definitions and methodology](https://github.com/eledroos/norfolk-district-court-service-areas/blob/v2026.11.30/README.md#processing-and-attributes) · [Validation results](validation.json)
