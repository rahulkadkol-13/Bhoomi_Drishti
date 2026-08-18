"""
Bhoomi Drishti Pro — Central Configuration
SIH Problem Statement AtriaSIH_018
"""

# ─── GEE Asset Configuration ─────────────────────────────────────────────────
GEE_COLLECTION = "COPERNICUS/S1_GRD"
WATER_MASK_ASSET = "JRC/GSW1_4/GlobalSurfaceWater"

# ─── Benchmark Regions ───────────────────────────────────────────────────────
BENCHMARK_REGIONS = {
    "Yamuna Floodplain, Delhi": {
        "bbox": [77.19, 28.62, 77.28, 28.70],
        "center": [28.66, 77.235],
        "zoom": 13,
        "pre_date": ("2023-01-01", "2023-03-31"),
        "post_date": ("2023-10-01", "2023-12-31"),
        "description": "Active floodplain encroachment zone along Yamuna river",
        "risk_tier": "CRITICAL",
        "area_ha": 1240,
    },
    "Bellandur Lake, Bengaluru": {
        "bbox": [77.65, 12.91, 77.73, 12.97],
        "center": [12.94, 77.69],
        "zoom": 13,
        "pre_date": ("2023-01-01", "2023-03-31"),
        "post_date": ("2023-10-01", "2023-12-31"),
        "description": "Encroachment on protected lake buffer zone",
        "risk_tier": "HIGH",
        "area_ha": 360,
    },
}

# ─── Physical & Algorithmic Thresholds ───────────────────────────────────────
SPECKLE_KERNEL_SIZE = 3          # Lee filter kernel (3x3)
DELTA_DB_THRESHOLD = 3.5         # dB change threshold for encroachment flag
DDBI_MIN = 1.8                   # Min Dihedral Double-Bounce Index for built structure
TEMPORAL_STABILITY_THRESHOLD = 2.5  # Max allowed σ(t) for stable baseline

# Composite confidence score weights
WEIGHT_DELTA_DB = 0.45
WEIGHT_DDBI = 0.35
WEIGHT_COMPACTNESS = 0.20

# Compactness: 4π·Area/Perimeter² — built structures are more compact
MIN_COMPACTNESS = 0.25
MIN_AREA_M2 = 200               # Minimum detectable encroachment footprint
MAX_AREA_M2 = 50_000            # Filter out large agricultural false positives

# ─── Time-Series Config ───────────────────────────────────────────────────────
TIMESERIES_MONTHS = 12
BASELINE_MONTHS = 6              # Months before change point for stability calc

# ─── UI Theme ────────────────────────────────────────────────────────────────
THEME = {
    "bg_primary": "#0d1117",
    "bg_card": "#161b22",
    "accent": "#00d4aa",
    "accent_red": "#ff4757",
    "accent_yellow": "#ffa502",
    "text_primary": "#e6edf3",
    "text_muted": "#8b949e",
}

# ─── Risk Tier Definitions ───────────────────────────────────────────────────
RISK_TIERS = {
    "CRITICAL": {"color": "#ff4757", "score_min": 80},
    "HIGH":     {"color": "#ffa502", "score_min": 60},
    "MODERATE": {"color": "#f9ca24", "score_min": 40},
    "LOW":      {"color": "#00d4aa", "score_min": 0},
}

def confidence_to_tier(score: float) -> str:
    for tier, cfg in RISK_TIERS.items():
        if score >= cfg["score_min"]:
            return tier
    return "LOW"
