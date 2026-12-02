# Regency and city boundaries (for the spatial-dependence check)

`IDN_ADM2_simplified.geojson`: Indonesia second-level administrative boundaries (regencies and cities), 519 units,
boundary year 2020, simplified geometry.

- Source: geoBoundaries (gbOpen, IDN ADM2), built from BPS – Statistics Indonesia boundaries via OCHA ROAP / HDX.
  API record: `geoboundaries_meta.json`; download URL is the record's `simplifiedGeometryGeoJSON`.
- License: Creative Commons Attribution 3.0 IGO (CC BY 3.0 IGO).
- SHA-256 of the file used: `92607bbb231d3632fc55ab677d33fdd7f4e49fde1a11042f4ee625a848762717`.

Only polygon centroids are used (k = 5 nearest neighbours by great-circle distance). Kab. Mahakam Ulu appears as "Mahakam Hulu" in the boundary file and is matched by hand.
