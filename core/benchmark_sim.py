"""
core/benchmark_sim.py
Benchmark Simulation Engine.
Generates photorealistic pre-cached data for Yamuna & Bellandur when GEE is offline.
Produces both GeoJSON encroachment polygons and 12-month backscatter time series.
"""

import numpy as np
import json
import math
import random
from typing import Dict, List, Any
from datetime import datetime, timedelta

from config import (
    BENCHMARK_REGIONS, DELTA_DB_THRESHOLD, DDBI_MIN,
    MIN_AREA_M2, MAX_AREA_M2, confidence_to_tier
)
from core.polarimetry import (
    compute_ddbi, compute_compactness, compute_confidence_score,
    _approx_area_perimeter, _centroid_lat, _centroid_lon
)


def _generate_polygon_near(center_lon, center_lat, size_m=80, noise=0.0003) -> List:
    """Generate a roughly rectangular encroachment polygon near a center point."""
    d_lon = (size_m / 111320) / math.cos(math.radians(center_lat))
    d_lat = size_m / 111320
    ox = random.uniform(-noise, noise)
    oy = random.uniform(-noise, noise)
    cx, cy = center_lon + ox, center_lat + oy
    ring = [
        [cx - d_lon, cy - d_lat],
        [cx + d_lon, cy - d_lat],
        [cx + d_lon, cy + d_lat],
        [cx - d_lon, cy + d_lat],
        [cx - d_lon, cy - d_lat],
    ]
    return [ring]


# ─── Yamuna Floodplain seed encroachments ────────────────────────────────────
YAMUNA_SEEDS = [
    (77.228, 28.647, 120, 88.2),
    (77.231, 28.651, 95,  76.5),
    (77.219, 28.643, 150, 91.8),
    (77.241, 28.658, 80,  64.3),
    (77.225, 28.664, 200, 85.7),
    (77.236, 28.639, 110, 72.1),
    (77.248, 28.652, 75,  58.9),
    (77.215, 28.668, 130, 79.4),
    (77.243, 28.645, 90,  66.0),
    (77.222, 28.655, 175, 83.3),
    (77.235, 28.671, 60,  48.7),
    (77.252, 28.660, 145, 77.8),
    (77.212, 28.659, 105, 70.2),
    (77.246, 28.638, 85,  61.5),
    (77.229, 28.675, 160, 86.4),
]

# ─── Bellandur Lake seed encroachments ───────────────────────────────────────
BELLANDUR_SEEDS = [
    (77.668, 12.932, 100, 82.1),
    (77.672, 12.936, 120, 74.6),
    (77.662, 12.941, 85,  69.3),
    (77.680, 12.928, 140, 88.9),
    (77.675, 12.945, 70,  55.2),
    (77.658, 12.935, 115, 78.4),
    (77.684, 12.939, 90,  65.8),
    (77.665, 12.950, 130, 81.0),
    (77.671, 12.922, 75,  52.3),
    (77.688, 12.943, 95,  71.7),
]

REGION_SEEDS = {
    "Yamuna Floodplain, Delhi": YAMUNA_SEEDS,
    "Bellandur Lake, Bengaluru": BELLANDUR_SEEDS,
}


def simulate_detection_results(region_config: Dict) -> Dict:
    """
    Generate realistic synthetic encroachment GeoJSON for a benchmark region.
    Returns dict matching the same schema as the live GEE pipeline.
    """
    region_name = region_config.get("name", list(REGION_SEEDS.keys())[0])
    seeds = REGION_SEEDS.get(region_name, YAMUNA_SEEDS)

    random.seed(42)
    np.random.seed(42)

    features = []
    for i, seed in enumerate(seeds):
        lon, lat, size_m, base_confidence = seed[:4]

        # Add small positional jitter to look realistic across runs
        coords = _generate_polygon_near(lon, lat, size_m, noise=0.0001)
        area_m2, perimeter_m = _approx_area_perimeter(coords)

        # Synthesize realistic SAR metrics
        delta_vv = random.uniform(3.5, 9.0)
        vv_pre = random.uniform(-14.0, -8.0)
        vh_pre = random.uniform(-20.0, -15.0)
        vv_post = vv_pre + delta_vv
        ddbi = compute_ddbi(vv_post, vh_pre)
        compactness = compute_compactness(area_m2, perimeter_m)
        stability = random.uniform(0.3, 1.8)
        confidence = compute_confidence_score(delta_vv, ddbi, compactness, stability)

        # Inject realistic confidence from seed for reproducibility
        confidence = round(base_confidence + random.uniform(-3, 3), 1)
        confidence = max(min(confidence, 100.0), 0.0)

        feat = {
            "type": "Feature",
            "id": f"enc_{i+1:03d}",
            "geometry": {"type": "Polygon", "coordinates": coords},
            "properties": {
                "encroachment_id": f"BD-{region_name[:3].upper()}-{i+1:04d}",
                "confidence": confidence,
                "risk_tier": confidence_to_tier(confidence),
                "delta_db": round(delta_vv, 2),
                "ddbi": round(ddbi, 3),
                "compactness": round(compactness, 3),
                "area_m2": round(area_m2, 1),
                "perimeter_m": round(perimeter_m, 1),
                "centroid_lat": round(lat, 6),
                "centroid_lon": round(lon, 6),
                "vv_pre_db": round(vv_pre, 2),
                "vv_post_db": round(vv_post, 2),
                "vh_pre_db": round(vh_pre, 2),
                "detection_date": "2023-12-15",
                "survey_number": f"SY-{random.randint(1000, 9999)}",
                "district": region_config.get("district", "Unknown"),
            }
        }
        features.append(feat)

    return {
        "type": "FeatureCollection",
        "features": features,
        "mode": "BENCHMARK_SIMULATION",
        "region": region_name,
    }


def get_benchmark_timeseries(centroid_lat: float, centroid_lon: float,
                              detection_month: int = 9) -> Dict:
    """
    Generate realistic 12-month backscatter time-series showing a step-function
    change at the detection_month (structural encroachment signature).
    """
    np.random.seed(int(abs(centroid_lat * 1000 + centroid_lon * 100)) % 10000)

    months = [
        datetime(2023, 1, 1) + timedelta(days=30 * i)
        for i in range(12)
    ]

    # Baseline: stable vegetation/soil (low VV, moderate seasonal variance)
    baseline_vv = np.random.uniform(-13.5, -11.0)
    baseline_vh = np.random.uniform(-19.0, -16.0)
    seasonal_amp = 1.2  # dB seasonal swing (crops)

    vv_series = []
    vh_series = []
    for i, m in enumerate(months):
        seasonal = seasonal_amp * math.sin(2 * math.pi * i / 12)
        noise = np.random.normal(0, 0.4)
        if i >= detection_month:
            # Post-encroachment: higher VV (double bounce from walls), lower variance
            vv_val = baseline_vv + 6.5 + np.random.normal(0, 0.3)
            vh_val = baseline_vh + 2.0 + np.random.normal(0, 0.3)
        else:
            vv_val = baseline_vv + seasonal + noise
            vh_val = baseline_vh + seasonal * 0.6 + noise
        vv_series.append(round(vv_val, 2))
        vh_series.append(round(vh_val, 2))

    return {
        "dates": [m.strftime("%Y-%m") for m in months],
        "vv_db": vv_series,
        "vh_db": vh_series,
        "detection_month": detection_month,
        "baseline_mean_vv": round(float(np.mean(vv_series[:detection_month])), 2),
        "post_mean_vv": round(float(np.mean(vv_series[detection_month:])), 2),
        "delta_step_db": round(
            float(np.mean(vv_series[detection_month:])) - float(np.mean(vv_series[:detection_month])),
            2
        ),
    }
