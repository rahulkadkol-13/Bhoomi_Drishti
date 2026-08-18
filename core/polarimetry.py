"""
core/polarimetry.py
Polarimetric Scattering Decomposition Engine:
  - Dihedral Double-Bounce Index (DDBI)
  - Temporal Stability Index
  - Composite Encroachment Confidence Score (0–100%)
"""

import numpy as np
import math
from typing import Dict, Any, List
from config import (
    WEIGHT_DELTA_DB, WEIGHT_DDBI, WEIGHT_COMPACTNESS,
    DELTA_DB_THRESHOLD, DDBI_MIN, MIN_COMPACTNESS,
    MIN_AREA_M2, MAX_AREA_M2, confidence_to_tier
)

EPS = 1e-6  # Numerical stability epsilon


def compute_ddbi(vv_db: float, vh_db: float) -> float:
    """
    Dihedral Double-Bounce Index (DDBI).
    DDBI = γ_VV⁰ / (γ_VH⁰ + ε)
    High DDBI → double-bounce from perpendicular man-made walls.
    Inputs are in dB; convert to linear for ratio.
    """
    gamma_vv = 10 ** (vv_db / 10)
    gamma_vh = 10 ** (vh_db / 10)
    return gamma_vv / (gamma_vh + EPS)


def compute_temporal_stability(backscatter_series: List[float]) -> float:
    """
    Temporal Stability Index: σ_time over baseline period.
    Low σ → stable background (crops excluded, built structures flagged).
    """
    if len(backscatter_series) < 2:
        return 0.0
    return float(np.std(backscatter_series))


def compute_compactness(area_m2: float, perimeter_m: float) -> float:
    """
    Compactness = 4π·Area / Perimeter²
    Circle = 1.0, elongated shapes → 0, built structures typically 0.3–0.7
    """
    if perimeter_m < EPS:
        return 0.0
    return (4 * math.pi * area_m2) / (perimeter_m ** 2)


def compute_confidence_score(
    delta_db: float,
    ddbi: float,
    compactness: float,
    temporal_stability: float,
) -> float:
    """
    Composite Encroachment Confidence Score (0–100%).
    Weighted combination of:
      - ΔdB: magnitude of radar backscatter change
      - DDBI: double-bounce ratio (built structure indicator)
      - Compactness: morphological regularity of polygon

    Penalizes high temporal variance (unstable = likely vegetation).
    """
    # Normalize each component to [0, 1]
    delta_score = min(abs(delta_db) / (DELTA_DB_THRESHOLD * 3), 1.0)

    # DDBI: normalized against typical urban range [1.0 – 6.0]
    ddbi_score = min(max((ddbi - 1.0) / 5.0, 0.0), 1.0)

    # Compactness: [0 – 1]
    compactness_score = min(compactness / 0.8, 1.0)

    # Temporal penalty: high variance → subtract from score
    stability_penalty = min(temporal_stability / 10.0, 0.3)

    raw = (
        WEIGHT_DELTA_DB * delta_score
        + WEIGHT_DDBI * ddbi_score
        + WEIGHT_COMPACTNESS * compactness_score
    ) - stability_penalty

    return round(max(min(raw * 100, 100.0), 0.0), 1)


def compute_confidence_scores(
    geojson: Dict, pre_img, post_img, delta_img, aoi
) -> Dict:
    """
    Enrich GeoJSON features with polarimetric confidence scores.
    Called from gee_pipeline when GEE is live.
    """
    try:
        import ee
        enriched_features = []
        for feat in geojson.get("features", []):
            geom = feat["geometry"]
            props = feat.get("properties", {})

            ee_geom = ee.Geometry(geom)

            def sample_mean(img, band):
                val = img.select(band).reduceRegion(
                    ee.Reducer.mean(), ee_geom, scale=30
                ).get(band).getInfo()
                return float(val) if val is not None else 0.0

            vv_pre = sample_mean(pre_img, "VV")
            vh_pre = sample_mean(pre_img, "VH")
            vv_post = sample_mean(post_img, "VV")
            delta_vv = sample_mean(delta_img, "delta_VV")

            ddbi = compute_ddbi(vv_post, vh_pre)

            # Geometry metrics
            coords = geom.get("coordinates", [[]])
            area_m2, perimeter_m = _approx_area_perimeter(coords)
            if not (MIN_AREA_M2 <= area_m2 <= MAX_AREA_M2):
                continue

            compactness = compute_compactness(area_m2, perimeter_m)
            if compactness < MIN_COMPACTNESS:
                continue

            confidence = compute_confidence_score(delta_vv, ddbi, compactness, 1.0)

            lat = _centroid_lat(coords)
            lon = _centroid_lon(coords)

            props.update({
                "confidence": confidence,
                "risk_tier": confidence_to_tier(confidence),
                "ddbi": round(ddbi, 3),
                "delta_db": round(delta_vv, 2),
                "compactness": round(compactness, 3),
                "area_m2": round(area_m2, 1),
                "perimeter_m": round(perimeter_m, 1),
                "centroid_lat": round(lat, 6),
                "centroid_lon": round(lon, 6),
                "vv_pre_db": round(vv_pre, 2),
                "vv_post_db": round(vv_post, 2),
                "vh_pre_db": round(vh_pre, 2),
            })
            feat["properties"] = props
            enriched_features.append(feat)

        return {
            "type": "FeatureCollection",
            "features": enriched_features,
            "mode": "LIVE_GEE"
        }
    except Exception:
        return {"type": "FeatureCollection", "features": [], "mode": "LIVE_GEE_ERROR"}


# ─── Geometry Utilities (pure Python) ────────────────────────────────────────
def _approx_area_perimeter(coords):
    """Shoelace area + perimeter from polygon ring coordinates."""
    try:
        ring = coords[0] if coords and isinstance(coords[0][0], (list, tuple)) else coords
        if len(ring) < 3:
            return 0.0, 0.0
        # Convert to meters using equirectangular approximation
        lat0 = ring[0][1]
        M_PER_DEG_LAT = 111_320.0
        M_PER_DEG_LON = 111_320.0 * math.cos(math.radians(lat0))

        pts = [(p[0] * M_PER_DEG_LON, p[1] * M_PER_DEG_LAT) for p in ring]
        n = len(pts)
        area = abs(sum(pts[i][0] * pts[(i+1)%n][1] - pts[(i+1)%n][0] * pts[i][1]
                       for i in range(n))) / 2.0
        perimeter = sum(
            math.hypot(pts[(i+1)%n][0]-pts[i][0], pts[(i+1)%n][1]-pts[i][1])
            for i in range(n)
        )
        return area, perimeter
    except Exception:
        return 0.0, 0.0


def _centroid_lat(coords):
    try:
        ring = coords[0] if isinstance(coords[0][0], (list, tuple)) else coords
        return sum(p[1] for p in ring) / len(ring)
    except Exception:
        return 0.0


def _centroid_lon(coords):
    try:
        ring = coords[0] if isinstance(coords[0][0], (list, tuple)) else coords
        return sum(p[0] for p in ring) / len(ring)
    except Exception:
        return 0.0
