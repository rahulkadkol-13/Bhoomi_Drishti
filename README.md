# Bhoomi Drishti 🛰️

Physics-informed Synthetic Aperture Radar (SAR) change detection engine for autonomous land encroachment monitoring using Sentinel-1 and Google Earth Engine (GEE).

---

## Key Features
* **All-Weather Monitoring:** Uses C-band microwave radar to monitor terrain 24/7 through heavy monsoon cloud cover and smog.
* **Physics-Based Noise Suppression:** Employs double-bounce polarimetry ($VV/VH$) and JRC water masking to ignore seasonal crops and waterbody expansion.
* **Actionable GIS Vector Output:** Interactive Streamlit dashboard with tunable sensitivity sliders and 1-click `.geojson` / `.shp` boundary export.

---

## Tech Stack
* **Compute & Satellite Data:** Google Earth Engine (`earthengine-api`), Copernicus Sentinel-1 GRD
* **Frontend & Mapping:** Streamlit, `geemap`, Folium, Plotly
* **Geospatial Processing:** GeoPandas, Shapely, NumPy

---

## Quick Start

```bash
# 1. Install dependencies
pip install streamlit geemap earthengine-api geopandas

# 2. Authenticate Earth Engine
earthengine authenticate

# 3. Launch dashboard
streamlit run app.py
