"""
components/inspector_panel.py
Slide-out Inspection Drawer component.
Renders:
  - 12-month backscatter Plotly time-series chart
  - Confidence Gauge chart
  - Polarimetric signature breakdown
  - PDF dossier export button
  - GeoJSON export button
"""

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import json
from typing import Dict, Optional
from config import RISK_TIERS, confidence_to_tier


def _risk_color(tier: str) -> str:
    return RISK_TIERS.get(tier, {}).get("color", "#8b949e")


def render_confidence_gauge(confidence: float, tier: str) -> go.Figure:
    """Render a Plotly gauge chart for the encroachment confidence score."""
    color = _risk_color(tier)

    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=confidence,
        number={
            "suffix": "%",
            "font": {"size": 36, "color": color, "family": "monospace"},
        },
        delta={
            "reference": 60,
            "increasing": {"color": "#ff4757"},
            "decreasing": {"color": "#00d4aa"},
        },
        gauge={
            "axis": {
                "range": [0, 100],
                "tickcolor": "#8b949e",
                "tickfont": {"size": 10, "color": "#8b949e"},
            },
            "bar": {"color": color, "thickness": 0.3},
            "bgcolor": "#161b22",
            "borderwidth": 0,
            "steps": [
                {"range": [0, 40],   "color": "#00d4aa22"},
                {"range": [40, 60],  "color": "#f9ca2422"},
                {"range": [60, 80],  "color": "#ffa50222"},
                {"range": [80, 100], "color": "#ff475722"},
            ],
            "threshold": {
                "line": {"color": color, "width": 3},
                "thickness": 0.75,
                "value": confidence,
            },
        },
        title={
            "text": f"<b>{tier}</b><br><span style='font-size:11px;color:#8b949e'>Encroachment Confidence</span>",
            "font": {"color": color, "size": 14},
        },
        domain={"x": [0, 1], "y": [0, 1]},
    ))

    fig.update_layout(
        paper_bgcolor="#0d1117",
        plot_bgcolor="#0d1117",
        font={"color": "#e6edf3", "family": "monospace"},
        margin=dict(l=20, r=20, t=50, b=20),
        height=220,
    )
    return fig


def render_timeseries_chart(ts_data: Dict) -> go.Figure:
    """
    Render the 12-month Plotly backscatter time-series chart.
    Annotates baseline, step-change, and detection event.
    """
    dates = ts_data.get("dates", [])
    vv = ts_data.get("vv_db", [])
    vh = ts_data.get("vh_db", [])
    dm = ts_data.get("detection_month", len(dates) // 2)
    baseline_mean = ts_data.get("baseline_mean_vv", 0)
    post_mean = ts_data.get("post_mean_vv", 0)
    delta = ts_data.get("delta_step_db", 0)

    fig = go.Figure()

    # ── VV Band ───────────────────────────────────────────────────────────────
    fig.add_trace(go.Scatter(
        x=dates, y=vv,
        mode="lines+markers",
        name="VV (dB)",
        line={"color": "#00d4aa", "width": 2.5},
        marker={"size": 7, "color": "#00d4aa", "symbol": "circle"},
        hovertemplate="<b>%{x}</b><br>VV: %{y:.2f} dB<extra></extra>",
    ))

    # ── VH Band ───────────────────────────────────────────────────────────────
    fig.add_trace(go.Scatter(
        x=dates, y=vh,
        mode="lines+markers",
        name="VH (dB)",
        line={"color": "#7c83fd", "width": 2, "dash": "dot"},
        marker={"size": 6, "color": "#7c83fd", "symbol": "diamond"},
        hovertemplate="<b>%{x}</b><br>VH: %{y:.2f} dB<extra></extra>",
    ))

    # ── Baseline mean line ────────────────────────────────────────────────────
    if dm > 0:
        fig.add_hline(
            y=baseline_mean,
            line={"color": "#8b949e", "dash": "dash", "width": 1},
            annotation_text=f"Baseline {baseline_mean:.1f}dB",
            annotation_font={"color": "#8b949e", "size": 9},
        )
        fig.add_hline(
            y=post_mean,
            line={"color": "#ff4757", "dash": "dash", "width": 1},
            annotation_text=f"Post-enc {post_mean:.1f}dB",
            annotation_font={"color": "#ff4757", "size": 9},
        )

    # ── Detection vertical line ───────────────────────────────────────────────
    if 0 < dm < len(dates):
        fig.add_vline(
            x=dates[dm],
            line={"color": "#ff4757", "width": 2.5, "dash": "dot"},
            annotation_text=f"⚡ Encroachment Detected<br>Δ = +{delta:.1f} dB",
            annotation_position="top left",
            annotation_font={"color": "#ff4757", "size": 10},
        )

        # Shaded baseline region
        fig.add_vrect(
            x0=dates[0], x1=dates[dm],
            fillcolor="#00d4aa", opacity=0.05,
            layer="below", line_width=0,
            annotation_text="Stable Baseline", annotation_position="top left",
            annotation_font={"size": 9, "color": "#8b949e"},
        )
        # Shaded post region
        if dm < len(dates) - 1:
            fig.add_vrect(
                x0=dates[dm], x1=dates[-1],
                fillcolor="#ff4757", opacity=0.07,
                layer="below", line_width=0,
                annotation_text="Post-Encroachment", annotation_position="top right",
                annotation_font={"size": 9, "color": "#ff475799"},
            )

    fig.update_layout(
        paper_bgcolor="#0d1117",
        plot_bgcolor="#0d1117",
        font={"color": "#e6edf3", "family": "monospace", "size": 11},
        title={
            "text": "📡 12-Month SAR Backscatter Trajectory",
            "font": {"size": 13, "color": "#00d4aa"},
            "x": 0.01,
        },
        xaxis={
            "gridcolor": "#21262d",
            "tickfont": {"size": 9},
            "title": "Month",
            "showline": True,
            "linecolor": "#30363d",
        },
        yaxis={
            "gridcolor": "#21262d",
            "title": "Backscatter (dB)",
            "tickfont": {"size": 9},
        },
        legend={
            "bgcolor": "#161b22",
            "bordercolor": "#30363d",
            "borderwidth": 1,
        },
        margin=dict(l=10, r=10, t=50, b=30),
        height=280,
        hovermode="x unified",
    )
    return fig


def render_polarimetric_breakdown(props: Dict):
    """Render a horizontal bar chart of confidence score components."""
    delta_db = abs(props.get("delta_db", 0))
    ddbi = props.get("ddbi", 0)
    compactness = props.get("compactness", 0)

    # Normalize to percentages
    delta_score = min(delta_db / (3.5 * 3), 1.0) * 100
    ddbi_score = min(max((ddbi - 1.0) / 5.0, 0.0), 1.0) * 100
    comp_score = min(compactness / 0.8, 1.0) * 100

    fig = go.Figure()
    categories = ["ΔdB (45%)", "DDBI (35%)", "Compactness (20%)"]
    values = [delta_score, ddbi_score, comp_score]
    colors = ["#00d4aa", "#7c83fd", "#ffa502"]

    for i, (cat, val, col) in enumerate(zip(categories, values, colors)):
        fig.add_trace(go.Bar(
            name=cat,
            y=[cat],
            x=[val],
            orientation="h",
            marker={"color": col, "opacity": 0.85},
            text=f"{val:.0f}%",
            textposition="inside",
            textfont={"size": 10, "color": "#0d1117"},
            hovertemplate=f"<b>{cat}</b>: %{{x:.1f}}%<extra></extra>",
        ))

    fig.update_layout(
        paper_bgcolor="#0d1117",
        plot_bgcolor="#0d1117",
        font={"color": "#e6edf3", "family": "monospace", "size": 10},
        title={
            "text": "🔬 Polarimetric Confidence Breakdown",
            "font": {"size": 12, "color": "#e6edf3"},
            "x": 0.01,
        },
        xaxis={"range": [0, 100], "gridcolor": "#21262d", "title": "Score (%)"},
        yaxis={"gridcolor": "#21262d"},
        barmode="overlay",
        showlegend=False,
        margin=dict(l=10, r=10, t=45, b=20),
        height=170,
    )
    return fig


def render_inspector_panel(
    props: Dict,
    ts_data: Dict,
    region_name: str,
    on_export_pdf=None,
    on_export_geojson=None,
):
    """
    Main inspector panel renderer. Call within a Streamlit container/sidebar.
    """
    enc_id = props.get("encroachment_id", "BD-UNKNOWN")
    confidence = props.get("confidence", 0)
    tier = props.get("risk_tier", "LOW")
    color = _risk_color(tier)

    # ── Header ────────────────────────────────────────────────────────────────
    st.markdown(f"""
    <div style="background:linear-gradient(135deg,#161b22,#0d1117);
                border-left: 4px solid {color}; border-radius: 8px;
                padding: 14px 16px; margin-bottom: 12px;">
        <div style="color:{color}; font-family:monospace; font-size:11px;
                    letter-spacing:2px; margin-bottom:4px;">ENCROACHMENT INSPECTOR</div>
        <div style="color:#e6edf3; font-size:18px; font-weight:bold; font-family:monospace;">
            {enc_id}
        </div>
        <div style="margin-top:6px; display:flex; gap:8px; flex-wrap:wrap;">
            <span style="background:{color}22; color:{color}; padding:2px 8px;
                          border:1px solid {color}44; border-radius:4px; font-size:11px;">
                {tier}
            </span>
            <span style="background:#21262d; color:#8b949e; padding:2px 8px;
                          border-radius:4px; font-size:11px;">
                {region_name}
            </span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Confidence Gauge ──────────────────────────────────────────────────────
    st.plotly_chart(
        render_confidence_gauge(confidence, tier),
        use_container_width=True,
        config={"displayModeBar": False},
    )

    # ── Key Metrics Grid ──────────────────────────────────────────────────────
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Area", f"{props.get('area_m2', 0):,.0f} m²")
    with col2:
        st.metric("ΔdB (VV)", f"+{props.get('delta_db', 0):.2f} dB")
    with col3:
        st.metric("DDBI", f"{props.get('ddbi', 0):.3f}")

    col4, col5, col6 = st.columns(3)
    with col4:
        st.metric("Compactness", f"{props.get('compactness', 0):.3f}")
    with col5:
        st.metric("Perimeter", f"{props.get('perimeter_m', 0):,.0f} m")
    with col6:
        st.metric("Lat/Lon",
                  f"{props.get('centroid_lat', 0):.4f}°",
                  f"{props.get('centroid_lon', 0):.4f}°")

    st.divider()

    # ── Time-Series Chart ─────────────────────────────────────────────────────
    st.plotly_chart(
        render_timeseries_chart(ts_data),
        use_container_width=True,
        config={"displayModeBar": False},
    )

    # ── Step-Change Summary ───────────────────────────────────────────────────
    delta_step = ts_data.get("delta_step_db", 0)
    baseline_m = ts_data.get("baseline_mean_vv", 0)
    post_m = ts_data.get("post_mean_vv", 0)
    st.markdown(f"""
    <div style="background:#161b22; border-radius:8px; padding:10px 14px;
                font-family:monospace; font-size:11px; margin-bottom:8px;
                border: 1px solid #21262d;">
        <span style="color:#8b949e">Baseline Mean VV:</span>
        <span style="color:#00d4aa"> {baseline_m:.2f} dB</span> &nbsp;→&nbsp;
        <span style="color:#8b949e">Post-Enc Mean:</span>
        <span style="color:#ff4757"> {post_m:.2f} dB</span> &nbsp;
        <span style="background:#ff475722; color:#ff4757; padding:2px 6px; border-radius:4px;">
            +{delta_step:.2f} dB step-change
        </span>
    </div>
    """, unsafe_allow_html=True)

    # ── Polarimetric Breakdown ────────────────────────────────────────────────
    st.plotly_chart(
        render_polarimetric_breakdown(props),
        use_container_width=True,
        config={"displayModeBar": False},
    )

    st.divider()

    # ── Export Buttons ────────────────────────────────────────────────────────
    col_pdf, col_json = st.columns(2)
    with col_pdf:
        if on_export_pdf:
            pdf_bytes = on_export_pdf()
            st.download_button(
                label="📄 Export Notice (PDF)",
                data=pdf_bytes,
                file_name=f"encroachment_notice_{enc_id}.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
    with col_json:
        if on_export_geojson:
            geojson_str = on_export_geojson()
            st.download_button(
                label="🗺️ Export GeoJSON",
                data=geojson_str,
                file_name=f"encroachment_{enc_id}.geojson",
                mime="application/geo+json",
                use_container_width=True,
            )
