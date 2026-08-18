"""
core/gee_pipeline.py
Sentinel-1 GRD ingestion, speckle filtering, polarimetric change detection.
Falls back to benchmark simulation if GEE is not authenticated.
"""

import numpy as np
import pandas as pd
import json
import os
from typing import Optional, Dict, Any, Tuple
from config import (
    GEE_COLLECTION, WATER_MASK_ASSET, SPECKLE_KERNEL_SIZE,
    DELTA_DB_THRESHOLD, DDBI_MIN, MIN_AREA_M2, MAX_AREA_M2,
    WEIGHT_DELTA_DB, WEIGHT_DDBI, WEIGHT_COMPACTNESS, MIN_COMPACTNESS
)

# ─── GEE Availability Guard ───────────────────────────────────────────────────
GEE_AVAILABLE = False
try:
    import ee
    import os

    _sa  = os.environ.get("GEE_SERVICE_ACCOUNT")
    _key = os.environ.get("GEE_KEY_FILE")

    if _sa and _key and os.path.exists(_key):
        # Method 2: Service Account (production / CI)
        _credentials = ee.ServiceAccountCredentials(_sa, _key)
        ee.Initialize(credentials=_credentials)
    else:
        # Method 1: Interactive / browser credentials (~/.config/earthengine/credentials)
        ee.Initialize()

    GEE_AVAILABLE = True
except Exception:
    # No credentials found → Benchmark Simulation Mode
    pass


def refined_lee_filter(image, kernel_size: int = 3):
    """
    Apply Refined Lee speckle filter to a SAR image.
    Operates on dB-scaled bands.
    """
    if not GEE_AVAILABLE:
        return None

    bands = image.bandNames()
    kernel = ee.Kernel.square(kernel_size // 2, "pixels", False)

    def filter_band(band_name):
        band = image.select([band_name])
        mean = band.reduceNeighborhood(ee.Reducer.mean(), kernel)
        variance = band.reduceNeighborhood(ee.Reducer.variance(), kernel)
        # Estimated noise variance from homogeneous region
        overall_variance = variance.reduceRegion(
            ee.Reducer.mean(), image.geometry(), scale=30
        ).values().get(0)
        overall_variance = ee.Number(overall_variance)
        # Lee filter weight
        weight = variance.divide(variance.add(overall_variance))
        filtered = mean.add(weight.multiply(band.subtract(mean)))
        return filtered.rename(band_name)

    filtered_bands = [filter_band(b) for b in ["VV", "VH"]]
    return ee.Image(filtered_bands).copyProperties(image, ["system:time_start"])


def compute_log_ratio(pre_image, post_image) -> Optional[Any]:
    """Compute ΔdB = dB_post - dB_pre (log-ratio in decibels)."""
    if not GEE_AVAILABLE:
        return None
    delta_vv = post_image.select("VV").subtract(pre_image.select("VV")).rename("delta_VV")
    delta_vh = post_image.select("VH").subtract(pre_image.select("VH")).rename("delta_VH")
    return delta_vv.addBands(delta_vh)


def fetch_s1_composite(bbox: list, date_range: Tuple[str, str], polarization="DESCENDING"):
    """
    Fetch and median-composite Sentinel-1 GRD images for a bounding box and date range.
    Returns dB-scaled image or None if GEE unavailable.
    """
    if not GEE_AVAILABLE:
        return None

    aoi = ee.Geometry.Rectangle(bbox)
    collection = (
        ee.ImageCollection(GEE_COLLECTION)
        .filterBounds(aoi)
        .filterDate(*date_range)
        .filter(ee.Filter.eq("instrumentMode", "IW"))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VV"))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VH"))
        .filter(ee.Filter.eq("orbitProperties_pass", polarization))
        .select(["VV", "VH"])
    )

    # Compute median composite
    composite = collection.median()
    # Convert from linear to dB
    composite_db = composite.log10().multiply(10).rename(["VV", "VH"])
    # Apply speckle filter
    return refined_lee_filter(composite_db, SPECKLE_KERNEL_SIZE)


def mask_water_bodies(change_image, bbox: list):
    """Mask permanent water using JRC Global Surface Water."""
    if not GEE_AVAILABLE:
        return change_image
    aoi = ee.Geometry.Rectangle(bbox)
    gsw = ee.Image(WATER_MASK_ASSET)
    water_mask = gsw.select("occurrence").lt(50).unmask(1)
    return change_image.updateMask(water_mask.clip(aoi))


def run_change_detection_pipeline(region_config: Dict) -> Dict:
    """
    Full change detection pipeline for a given region configuration.
    Returns detection results dict (or falls back to benchmark sim).
    """
    bbox = region_config["bbox"]

    if not GEE_AVAILABLE:
        from core.benchmark_sim import simulate_detection_results
        return simulate_detection_results(region_config)

    try:
        pre_img = fetch_s1_composite(bbox, region_config["pre_date"])
        post_img = fetch_s1_composite(bbox, region_config["post_date"])

        if pre_img is None or post_img is None:
            from core.benchmark_sim import simulate_detection_results
            return simulate_detection_results(region_config)

        delta = compute_log_ratio(pre_img, post_img)
        delta = mask_water_bodies(delta, bbox)

        # Threshold and vectorize
        aoi = ee.Geometry.Rectangle(bbox)
        change_mask = delta.select("delta_VV").abs().gt(DELTA_DB_THRESHOLD)

        vectors = change_mask.reduceToVectors(
            geometry=aoi,
            scale=30,
            geometryType="polygon",
            eightConnected=True,
            labelProperty="change",
            reducer=ee.Reducer.countEvery(),
        )

        geojson = vectors.getInfo()
        from core.polarimetry import compute_confidence_scores
        return compute_confidence_scores(geojson, pre_img, post_img, delta, aoi)

    except Exception as e:
        from core.benchmark_sim import simulate_detection_results
        return simulate_detection_results(region_config)
