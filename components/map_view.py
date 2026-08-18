"""
components/map_view.py
Split-screen Leaflet map with layer control:
  - Pre-Event SAR layer (simulated heatmap)
  - Post-Event SAR change mask
  - Encroachment polygon boundaries
  - Risk-tier color coding
"""

import folium
from folium import plugins
import json
from typing import Dict, List, Optional
from config import RISK_TIERS, BENCHMARK_REGIONS


def _risk_color(tier: str) -> str:
    return RISK_TIERS.get(tier, {}).get("color", "#8b949e")


def _confidence_to_radius(area_m2: float) -> float:
    """Map area to circle radius for visualization."""
    import math
    return max(8, min(30, math.sqrt(area_m2 / 10)))


def build_encroachment_map(
    region_config: Dict,
    geojson_results: Dict,
    selected_id: Optional[str] = None,
) -> folium.Map:
    """
    Build the main interactive Folium map with all layers.
    Returns a configured folium.Map object.
    """
    center = region_config.get("center", [20.5, 78.9])
    zoom = region_config.get("zoom", 13)

    # ── Base Map ──────────────────────────────────────────────────────────────
    m = folium.Map(
        location=center,
        zoom_start=zoom,
        tiles=None,
        prefer_canvas=True,
    )

    # ── Tile Layers ───────────────────────────────────────────────────────────
    folium.TileLayer(
        tiles="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
        attr="CartoDB Dark Matter",
        name="🌑 Dark Basemap",
        control=True,
        max_zoom=19,
    ).add_to(m)

    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery",
        name="🛰️ Optical Imagery",
        control=True,
    ).add_to(m)

    # ── Pre-Event SAR Heatmap Layer ───────────────────────────────────────────
    pre_heat_points = _generate_sar_heatmap_points(
        region_config["bbox"], intensity_boost=0.0, seed=1
    )
    pre_heat_layer = plugins.HeatMap(
        pre_heat_points,
        name="📡 Pre-Event SAR (VV)",
        min_opacity=0.3,
        max_zoom=18,
        radius=18,
        blur=15,
        gradient={0.0: "#1a1a2e", 0.4: "#16213e", 0.7: "#0f3460", 1.0: "#533483"},
        show=False,
    )
    pre_heat_layer.add_to(m)

    # ── Post-Event SAR Change Heatmap ─────────────────────────────────────────
    post_heat_points = _generate_sar_heatmap_points(
        region_config["bbox"], intensity_boost=0.4, seed=2,
        encroachment_centers=_extract_centers(geojson_results),
    )
    post_heat_layer = plugins.HeatMap(
        post_heat_points,
        name="🔥 Post-Event SAR Change",
        min_opacity=0.4,
        max_zoom=18,
        radius=22,
        blur=18,
        gradient={0.0: "#000000", 0.3: "#1a0a2e", 0.6: "#7b2d8b", 0.85: "#ff6b6b", 1.0: "#ff4757"},
        show=True,
    )
    post_heat_layer.add_to(m)

    # ── Encroachment Polygon Layer ────────────────────────────────────────────
    enc_layer = folium.FeatureGroup(name="🏗️ Encroachment Boundaries", show=True)
    features = geojson_results.get("features", [])

    for feat in features:
        props = feat.get("properties", {})
        geom = feat.get("geometry", {})
        enc_id = feat.get("id", props.get("encroachment_id", "UNK"))
        confidence = props.get("confidence", 0)
        tier = props.get("risk_tier", "LOW")
        color = _risk_color(tier)
        is_selected = (enc_id == selected_id)

        # Draw polygon
        if geom.get("type") == "Polygon":
            coords = geom["coordinates"][0]
            latlon = [[p[1], p[0]] for p in coords]
            folium.Polygon(
                locations=latlon,
                color=color,
                weight=3 if is_selected else 2,
                opacity=1.0,
                fill=True,
                fill_color=color,
                fill_opacity=0.25 if not is_selected else 0.45,
                tooltip=folium.Tooltip(
                    f"<b>{enc_id}</b><br>Confidence: {confidence}%<br>Risk: {tier}",
                    sticky=True,
                ),
                popup=folium.Popup(_build_popup_html(props), max_width=280),
            ).add_to(enc_layer)

        # Draw centroid marker
        clat = props.get("centroid_lat", center[0])
        clon = props.get("centroid_lon", center[1])
        _add_risk_marker(enc_layer, clat, clon, props, color, is_selected)

    enc_layer.add_to(m)

    # ── Mode Banner ───────────────────────────────────────────────────────────
    mode = geojson_results.get("mode", "BENCHMARK_SIMULATION")
    mode_label = "🟢 LIVE GEE" if mode == "LIVE_GEE" else "🟡 BENCHMARK SIM"
    enc_count = len(features)
    _add_info_banner(m, mode_label, enc_count, region_config)

    # ── Layer Control ─────────────────────────────────────────────────────────
    folium.LayerControl(collapsed=False, position="topright").add_to(m)

    # ── Fullscreen ────────────────────────────────────────────────────────────
    plugins.Fullscreen(position="topleft").add_to(m)
    plugins.MiniMap(toggle_display=True, position="bottomright").add_to(m)

    return m


def _add_risk_marker(layer, lat, lon, props, color, is_selected):
    """Add a styled risk circle marker."""
    confidence = props.get("confidence", 0)
    tier = props.get("risk_tier", "LOW")
    enc_id = props.get("encroachment_id", "N/A")
    area = props.get("area_m2", 0)
    radius = _confidence_to_radius(area)

    icon_html = f"""
    <div style="
        width:{radius*2}px; height:{radius*2}px;
        background: {color}33;
        border: 2.5px solid {color};
        border-radius: 50%;
        display: flex; align-items: center; justify-content: center;
        font-size:9px; font-weight:bold; color:{color};
        box-shadow: 0 0 10px {color}88;
        {'animation: pulse 1.5s infinite;' if is_selected else ''}
    ">{int(confidence)}%</div>
    """

    folium.Marker(
        location=[lat, lon],
        icon=folium.DivIcon(html=icon_html, icon_size=(radius*2, radius*2),
                            icon_anchor=(radius, radius)),
        tooltip=f"{enc_id} | {tier} | {confidence}%",
    ).add_to(layer)


def _build_popup_html(props: Dict) -> str:
    tier = props.get("risk_tier", "LOW")
    color = _risk_color(tier)
    confidence = props.get("confidence", 0)
    enc_id = props.get("encroachment_id", "N/A")
    area = props.get("area_m2", 0)
    delta = props.get("delta_db", 0)
    ddbi = props.get("ddbi", 0)

    return f"""
    <div style="font-family: monospace; background:#0d1117; color:#e6edf3;
                padding:12px; border-radius:8px; min-width:240px;
                border: 1px solid {color}; font-size:11px;">
        <div style="color:{color}; font-weight:bold; font-size:13px; margin-bottom:6px;">
            🏗️ {enc_id}
        </div>
        <div style="background:{color}22; padding:4px 8px; border-radius:4px;
                    color:{color}; font-weight:bold; margin-bottom:8px; display:inline-block;">
            {tier} — {confidence}%
        </div>
        <table style="width:100%; border-collapse:collapse; font-size:10px;">
            <tr><td style="color:#8b949e;">Area</td><td style="text-align:right">{area:,.0f} m²</td></tr>
            <tr><td style="color:#8b949e;">ΔdB (VV)</td><td style="text-align:right">+{delta:.2f} dB</td></tr>
            <tr><td style="color:#8b949e;">DDBI</td><td style="text-align:right">{ddbi:.3f}</td></tr>
            <tr><td style="color:#8b949e;">Lat/Lon</td>
                <td style="text-align:right">{props.get('centroid_lat',0):.5f}°, {props.get('centroid_lon',0):.5f}°</td></tr>
        </table>
        <div style="color:#8b949e; font-size:9px; margin-top:6px; text-align:center;">
            Click inspector for full analysis →
        </div>
    </div>
    """


def _add_info_banner(m, mode_label, enc_count, region_config):
    """Inject a floating info banner into the map."""
    risk = region_config.get("risk_tier", "N/A")
    bbox = region_config.get("bbox", [])
    banner_html = f"""
    <div style="
        position: fixed; top: 12px; left: 50%; transform: translateX(-50%);
        z-index: 9999; background: rgba(13,17,23,0.92);
        border: 1px solid #00d4aa44; border-radius: 8px; padding: 8px 16px;
        font-family: monospace; color: #e6edf3; font-size: 11px;
        display: flex; gap: 16px; align-items: center;
        backdrop-filter: blur(8px);
        box-shadow: 0 4px 20px rgba(0,212,170,0.15);
    ">
        <span>{mode_label}</span>
        <span style="color:#8b949e">|</span>
        <span>🏗️ <b style="color:#00d4aa">{enc_count}</b> Encroachments</span>
        <span style="color:#8b949e">|</span>
        <span>⚠️ Risk: <b style="color:#ffa502">{risk}</b></span>
    </div>
    """
    m.get_root().html.add_child(folium.Element(banner_html))


def _extract_centers(geojson: Dict) -> List:
    centers = []
    for feat in geojson.get("features", []):
        p = feat.get("properties", {})
        lat = p.get("centroid_lat")
        lon = p.get("centroid_lon")
        if lat and lon:
            centers.append((lat, lon))
    return centers


def _generate_sar_heatmap_points(
    bbox: List[float], intensity_boost: float = 0.0, seed: int = 0,
    encroachment_centers: Optional[List] = None
) -> List:
    """
    Generate synthetic SAR heatmap points for visualization.
    Encroachment centers get higher intensity.
    """
    import random
    import numpy as np
    random.seed(seed)
    np.random.seed(seed)

    min_lon, min_lat, max_lon, max_lat = bbox
    points = []

    # Background noise points
    for _ in range(200):
        lat = random.uniform(min_lat, max_lat)
        lon = random.uniform(min_lon, max_lon)
        intensity = random.uniform(0.05, 0.3) + intensity_boost * 0.2
        points.append([lat, lon, intensity])

    # Hotspot clusters near encroachments
    if encroachment_centers:
        for clat, clon in encroachment_centers:
            for _ in range(8):
                dlat = np.random.normal(0, 0.001)
                dlon = np.random.normal(0, 0.001)
                intensity = random.uniform(0.7, 1.0)
                points.append([clat + dlat, clon + dlon, intensity])

    return points
