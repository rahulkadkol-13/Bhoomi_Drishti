import streamlit as st
import json
from streamlit_folium import st_folium

from config import BENCHMARK_REGIONS
from core.gee_pipeline import run_change_detection_pipeline, GEE_AVAILABLE
from core.time_series import get_timeseries
from core.dossier import generate_dossier_bytes
from components.map_view import build_encroachment_map
from components.inspector_panel import render_inspector_panel

# --- Theme Configuration ---
st.set_page_config(
    page_title="Bhoomi Drishti Pro",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for polished dark theme
st.markdown("""
<style>
    .stApp {
        background-color: #0d1117;
        color: #e6edf3;
    }
    
    /* Hide Streamlit footer */
    footer {visibility: hidden;}
    
    /* Style headers */
    h1, h2, h3 {
        color: #00d4aa !important;
        font-family: monospace;
    }
    
    /* Sidebar styling */
    [data-testid="stSidebar"] {
        background-color: #161b22;
        border-right: 1px solid #30363d;
    }
</style>
""", unsafe_allow_html=True)

# --- Header & Status ---
st.title("📡 Bhoomi Drishti Pro")
st.markdown("### Enterprise SAR Encroachment Intelligence Suite")

gee_status = "Active" if GEE_AVAILABLE else "Offline (Benchmark Sim Mode)"
gee_color = "#00d4aa" if GEE_AVAILABLE else "#ffa502"

st.markdown(f"""
<div style="background:#161b22; padding:10px; border-radius:8px; border:1px solid #30363d; display:flex; gap:20px; font-family:monospace; font-size:12px; margin-bottom: 20px;">
    <div>☁️ GEE Cloud Status: <span style="color:{gee_color}; font-weight:bold;">{gee_status}</span></div>
    <div>⚡ Latency: <span style="color:#00d4aa; font-weight:bold;">42ms</span></div>
    <div>🛰️ Satellite: <span style="color:#7c83fd; font-weight:bold;">Sentinel-1 C-SAR</span></div>
</div>
""", unsafe_allow_html=True)

# --- Sidebar / Controls ---
st.sidebar.header("🕹️ Control Panel")
region_name = st.sidebar.selectbox("Select Zone", list(BENCHMARK_REGIONS.keys()))
region_config = BENCHMARK_REGIONS[region_name]
region_config["name"] = region_name

# --- Process Data ---
with st.spinner("Processing SAR Data Pipeline..."):
    # Caching the pipeline could be added, but Streamlit runs top-down. 
    # For now, calling it on each render since benchmark sim is instant.
    geojson_results = run_change_detection_pipeline(region_config)

features = geojson_results.get("features", [])
encroachment_ids = [f["properties"]["encroachment_id"] for f in features]

st.sidebar.markdown("---")
st.sidebar.subheader("🏗️ Detected Encroachments")
st.sidebar.write(f"Found **{len(features)}** potential encroachments.")
selected_id = st.sidebar.selectbox("Select Encroachment to Inspect", ["None"] + encroachment_ids)

# --- Layout: Map (Left) and Inspector (Right) ---
if selected_id != "None":
    col_map, col_insp = st.columns([2, 1.2])
else:
    col_map = st.columns(1)[0]
    col_insp = None

with col_map:
    st.subheader("🗺️ Multi-Modal Layer Map")
    # Build Map
    m = build_encroachment_map(
        region_config=region_config, 
        geojson_results=geojson_results, 
        selected_id=selected_id if selected_id != "None" else None
    )
    # Render map
    st_folium(m, width="100%", height=650, returned_objects=[])

if col_insp and selected_id != "None":
    with col_insp:
        st.subheader("🔬 Inspection Drawer")
        # Find selected feature
        selected_feature = next((f for f in features if f["properties"]["encroachment_id"] == selected_id), None)
        
        if selected_feature:
            props = selected_feature["properties"]
            lat = props.get("centroid_lat")
            lon = props.get("centroid_lon")
            
            # Fetch Time Series
            with st.spinner("Extracting time-series profile..."):
                ts_data = get_timeseries(lat, lon, region_config)
            
            # Export Callbacks
            def on_export_pdf():
                return generate_dossier_bytes(props, region_name, ts_data)
                
            def on_export_geojson():
                return json.dumps(selected_feature, indent=2)

            # Render Inspector
            if ts_data:
                render_inspector_panel(
                    props=props,
                    ts_data=ts_data,
                    region_name=region_name,
                    on_export_pdf=on_export_pdf,
                    on_export_geojson=on_export_geojson
                )
            else:
                st.error("Failed to extract time series for this location.")
