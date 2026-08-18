"""
core/time_series.py
Multi-temporal backscatter trajectory extraction for selected coordinates.
Returns Plotly-ready dataframes annotated with baseline and change points.
"""

import pandas as pd
import numpy as np
from typing import Dict, Optional
from core.benchmark_sim import get_benchmark_timeseries

# GEE guard
GEE_AVAILABLE = False
try:
    import ee
    ee.Initialize()
    GEE_AVAILABLE = True
except Exception:
    pass


def extract_timeseries_live(
    lat: float, lon: float, bbox: list,
    start_date: str = "2023-01-01", end_date: str = "2023-12-31"
) -> Optional[Dict]:
    """
    Extract 12-month Sentinel-1 backscatter time series from GEE
    for a specific coordinate point.
    """
    if not GEE_AVAILABLE:
        return None

    try:
        import ee
        point = ee.Geometry.Point([lon, lat])

        collection = (
            ee.ImageCollection("COPERNICUS/S1_GRD")
            .filterBounds(point)
            .filterDate(start_date, end_date)
            .filter(ee.Filter.eq("instrumentMode", "IW"))
            .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VV"))
            .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VH"))
            .select(["VV", "VH"])
            .sort("system:time_start")
        )

        def extract_values(img):
            val = img.reduceRegion(ee.Reducer.mean(), point, scale=30)
            return ee.Feature(None, {
                "date": img.date().format("YYYY-MM"),
                "VV": val.get("VV"),
                "VH": val.get("VH"),
                "timestamp": img.date().millis()
            })

        features = collection.map(extract_values).getInfo()

        dates, vv_vals, vh_vals = [], [], []
        for f in features.get("features", []):
            p = f["properties"]
            if p.get("VV") and p.get("VH"):
                dates.append(p["date"])
                vv_vals.append(round(10 * np.log10(p["VV"] + 1e-10), 2))
                vh_vals.append(round(10 * np.log10(p["VH"] + 1e-10), 2))

        if len(dates) < 3:
            return None

        # Detect step-function change point
        change_idx = _detect_change_point(vv_vals)

        return {
            "dates": dates,
            "vv_db": vv_vals,
            "vh_db": vh_vals,
            "detection_month": change_idx,
            "baseline_mean_vv": round(float(np.mean(vv_vals[:change_idx])), 2),
            "post_mean_vv": round(float(np.mean(vv_vals[change_idx:])), 2),
            "delta_step_db": round(
                float(np.mean(vv_vals[change_idx:])) - float(np.mean(vv_vals[:change_idx])), 2
            ),
        }

    except Exception:
        return None


def _detect_change_point(series: list) -> int:
    """
    Simple CUSUM change point detector.
    Returns index of largest cumulative sum deviation.
    """
    if len(series) < 4:
        return len(series) // 2
    arr = np.array(series)
    mean = arr.mean()
    cusum = np.cumsum(arr - mean)
    return int(np.argmax(np.abs(cusum)))


def get_timeseries(lat: float, lon: float, region_config: Dict) -> Dict:
    """
    Public API: get time series for a coordinate.
    Falls back to benchmark simulation if GEE is unavailable.
    """
    if GEE_AVAILABLE:
        result = extract_timeseries_live(lat, lon, region_config.get("bbox", []))
        if result:
            return result

    # Fallback: benchmark simulation
    return get_benchmark_timeseries(lat, lon)


def build_timeseries_dataframe(ts_data: Dict) -> pd.DataFrame:
    """
    Convert time-series dict to a Plotly-ready DataFrame with annotation columns.
    """
    df = pd.DataFrame({
        "date": ts_data["dates"],
        "VV (dB)": ts_data["vv_db"],
        "VH (dB)": ts_data["vh_db"],
    })
    dm = ts_data.get("detection_month", len(df) // 2)
    df["phase"] = ["Baseline" if i < dm else "Post-Encroachment"
                   for i in range(len(df))]
    df["date_idx"] = range(len(df))
    return df
