"""
core/dossier.py
Automated Enforcement Dossier Generator.
Produces a PDF "Government Land Encroachment Notice" using fpdf2.
"""

import io
from datetime import datetime
from typing import Dict, Any, Optional

try:
    from fpdf import FPDF, XPos, YPos
    FPDF_AVAILABLE = True
except ImportError:
    FPDF_AVAILABLE = False


class EncroachmentDossier:
    """Generates a formatted enforcement dossier PDF."""

    def __init__(self):
        if not FPDF_AVAILABLE:
            raise RuntimeError("fpdf2 not installed. Run: pip install fpdf2")
        self.pdf = FPDF()
        self.pdf.set_auto_page_break(auto=True, margin=20)
        self._setup_fonts()

    def _setup_fonts(self):
        self.pdf.add_page()
        self.pdf.set_margins(20, 20, 20)

    def _header_block(self, region_name: str):
        pdf = self.pdf
        # Government header bar
        pdf.set_fill_color(13, 17, 23)
        pdf.rect(0, 0, 210, 40, "F")

        pdf.set_y(8)
        pdf.set_font("Helvetica", "B", 16)
        pdf.set_text_color(0, 212, 170)
        pdf.cell(0, 8, "BHOOMI DRISHTI PRO", align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(200, 200, 200)
        pdf.cell(0, 6, "SAR Satellite Encroachment Intelligence Suite | SIH AtriaSIH_018",
                 align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_y(45)
        pdf.set_font("Helvetica", "B", 13)
        pdf.set_text_color(30, 30, 30)
        pdf.cell(0, 10, "GOVERNMENT LAND ENCROACHMENT NOTICE", align="C",
                 new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.set_font("Helvetica", "I", 9)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(0, 6, f"Zone: {region_name}  |  Generated: {datetime.now().strftime('%d %B %Y, %H:%M IST')}",
                 align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        pdf.ln(5)
        pdf.set_draw_color(0, 212, 170)
        pdf.set_line_width(0.8)
        pdf.line(20, pdf.get_y(), 190, pdf.get_y())
        pdf.ln(5)

    def _section_title(self, title: str):
        pdf = self.pdf
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_fill_color(230, 237, 243)
        pdf.set_text_color(13, 17, 23)
        pdf.cell(0, 7, f"  {title}", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(2)

    def _row(self, label: str, value: str, highlight: bool = False):
        pdf = self.pdf
        if highlight:
            pdf.set_fill_color(255, 71, 87, )
            pdf.set_text_color(255, 255, 255)
        else:
            pdf.set_fill_color(255, 255, 255)
            pdf.set_text_color(40, 40, 40)

        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(70, 6, f"  {label}", fill=highlight, border="B",
                 new_x=XPos.RIGHT, new_y=YPos.TOP)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(40, 40, 40)
        pdf.cell(100, 6, f"  {value}", border="B",
                 new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(1)

    def generate(self, props: Dict, region_name: str, ts_data: Optional[Dict] = None) -> bytes:
        """
        Generate the full enforcement PDF dossier.
        Returns raw bytes.
        """
        self._header_block(region_name)

        enc_id = props.get("encroachment_id", "BD-UNKNOWN")
        risk_tier = props.get("risk_tier", "UNKNOWN")
        confidence = props.get("confidence", 0)
        lat = props.get("centroid_lat", 0)
        lon = props.get("centroid_lon", 0)

        # ── Section 1: Detection Summary ─────────────────────────────────────
        self._section_title("1. DETECTION SUMMARY")
        self._row("Encroachment ID", enc_id)
        self._row("Risk Classification", f"{risk_tier} ({confidence}% confidence)", highlight=(risk_tier == "CRITICAL"))
        self._row("Detection Date", props.get("detection_date", datetime.now().strftime("%Y-%m-%d")))
        self._row("Survey Number", props.get("survey_number", "N/A"))
        self._row("Detection System", "Bhoomi Drishti Pro v1.0 | SIH AtriaSIH_018")
        self._row("Satellite Source", "Sentinel-1 C-SAR (ESA Copernicus Programme)")
        self.pdf.ln(4)

        # ── Section 2: Geo-tagged Coordinates ────────────────────────────────
        self._section_title("2. GEO-TAGGED COORDINATES & FOOTPRINT")
        self._row("Centroid Latitude", f"{lat}° N")
        self._row("Centroid Longitude", f"{lon}° E")
        self._row("Footprint Area", f"{props.get('area_m2', 0):,.1f} m² ({props.get('area_m2', 0)/10000:.4f} ha)")
        self._row("Estimated Perimeter", f"{props.get('perimeter_m', 0):,.1f} m")
        self._row("Shape Compactness", f"{props.get('compactness', 0):.3f}  (1.0 = perfect circle)")
        self.pdf.ln(4)

        # ── Section 3: SAR Evidence & Polarimetric Signatures ─────────────────
        self._section_title("3. SAR EVIDENCE — POLARIMETRIC SIGNATURES")
        self._row("Pre-Event VV Backscatter", f"{props.get('vv_pre_db', 0):.2f} dB")
        self._row("Post-Event VV Backscatter", f"{props.get('vv_post_db', 0):.2f} dB")
        self._row("ΔdB Change (VV)", f"{props.get('delta_db', 0):.2f} dB  [Threshold: ±3.5 dB]")
        self._row("Pre-Event VH Backscatter", f"{props.get('vh_pre_db', 0):.2f} dB")
        self._row("DDBI (Double-Bounce Index)", f"{props.get('ddbi', 0):.3f}  [Built Structures: >1.8]")
        self.pdf.ln(4)

        # ── Section 4: Composite Confidence Score ─────────────────────────────
        self._section_title("4. COMPOSITE ENCROACHMENT CONFIDENCE SCORE")
        self._row("Overall Confidence", f"{confidence}%", highlight=(confidence >= 80))
        self._row("ΔdB Component Weight", "45%")
        self._row("DDBI Component Weight", "35%")
        self._row("Morphological Compactness Weight", "20%")
        self.pdf.ln(4)

        # ── Section 5: Time-Series Evidence ──────────────────────────────────
        if ts_data:
            self._section_title("5. TEMPORAL BACKSCATTER EVIDENCE")
            self._row("Baseline Mean VV", f"{ts_data.get('baseline_mean_vv', 0):.2f} dB")
            self._row("Post-Encroachment Mean VV", f"{ts_data.get('post_mean_vv', 0):.2f} dB")
            self._row("Step-Change Magnitude", f"{ts_data.get('delta_step_db', 0):.2f} dB")
            self._row("Analysis Period", "January 2023 – December 2023 (12 months)")
            self.pdf.ln(4)

        # ── Section 6: Legal Notice ───────────────────────────────────────────
        self._section_title("6. ENFORCEMENT NOTICE")
        self.pdf.set_font("Helvetica", "", 8)
        self.pdf.set_text_color(60, 60, 60)
        notice = (
            "This notice is generated based on automated Synthetic Aperture Radar (SAR) analysis "
            "of Sentinel-1 C-band satellite imagery. The detected structure/encroachment at the "
            f"above coordinates (Lat: {lat}°N, Lon: {lon}°E) shows a statistically significant "
            f"radar backscatter change of {props.get('delta_db', 0):.2f} dB, exceeding the "
            "mandated detection threshold of 3.5 dB. A Double-Bounce Dihedral Index of "
            f"{props.get('ddbi', 0):.3f} confirms the presence of man-made perpendicular "
            "structures. Appropriate enforcement action is recommended under applicable land "
            "acquisition and encroachment prevention statutes."
        )
        self.pdf.multi_cell(0, 5, notice)
        self.pdf.ln(5)

        # Footer
        self.pdf.set_y(-30)
        self.pdf.set_font("Helvetica", "I", 7)
        self.pdf.set_text_color(150, 150, 150)
        self.pdf.cell(0, 5,
            f"Bhoomi Drishti Pro | SIH AtriaSIH_018 | Generated {datetime.now().isoformat()} | "
            f"Encroachment ID: {enc_id}",
            align="C"
        )

        return bytes(self.pdf.output())


def generate_dossier_bytes(props: Dict, region_name: str, ts_data: Optional[Dict] = None) -> bytes:
    """Convenience wrapper that returns PDF bytes directly."""
    d = EncroachmentDossier()
    return d.generate(props, region_name, ts_data)
