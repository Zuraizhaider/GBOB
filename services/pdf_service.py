"""
services/pdf_service.py
Generate a clean client-facing PDF using reportlab.
"""
import io
import os
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)

# Brand colours
DARK   = colors.HexColor("#1a1a2e")
ACCENT = colors.HexColor("#4f46e5")
LIGHT  = colors.HexColor("#f8f7ff")
MUTED  = colors.HexColor("#6b7280")
PREMIUM_BG = colors.HexColor("#fef3c7")
STANDARD_BG = colors.HexColor("#ecfdf5")


def generate_pdf(niche: str, sites: list[dict], output_path: str | None = None) -> str:
    """
    Generate a PDF report and return the file path.
    sites: list of dicts with keys from sheets_service HEADERS.
    """
    if not output_path:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"/tmp/guestpost_{niche}_{ts}.pdf"

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=2*cm, leftMargin=2*cm,
        topMargin=2*cm, bottomMargin=2*cm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "Title", parent=styles["Title"],
        fontSize=22, textColor=DARK, spaceAfter=4
    )
    subtitle_style = ParagraphStyle(
        "Subtitle", parent=styles["Normal"],
        fontSize=11, textColor=MUTED, spaceAfter=16
    )
    h2_style = ParagraphStyle(
        "H2", parent=styles["Heading2"],
        fontSize=14, textColor=ACCENT, spaceBefore=16, spaceAfter=8
    )
    body_style = ParagraphStyle(
        "Body", parent=styles["Normal"],
        fontSize=10, textColor=DARK, leading=15, spaceAfter=12
    )

    standard = [s for s in sites if s.get("Tier") == "standard"]
    premium  = [s for s in sites if s.get("Tier") == "premium"]

    story = []

    # Header
    story.append(Paragraph(f"{niche.title()} Guest Post Placements", title_style))
    story.append(Paragraph(
        f"Curated site list · {datetime.now().strftime('%B %Y')} · Prepared exclusively for you",
        subtitle_style
    ))
    story.append(HRFlowable(width="100%", thickness=2, color=ACCENT, spaceAfter=16))

    # Intro
    story.append(Paragraph(
        f"We have identified <b>{len(sites)} high-authority {niche} websites</b> "
        f"accepting guest posts — all verified for Domain Rating, organic traffic, "
        f"and spam score. Sites are tiered by monthly traffic for easy selection.",
        body_style
    ))

    # Stats summary row
    total_traffic = sum(int(s.get("Traffic", 0) or 0) for s in sites)
    avg_dr = sum(int(s.get("DR", 0) or 0) for s in sites) / max(len(sites), 1)
    summary_data = [
        ["Total Sites", "Avg DR", "Total Monthly Traffic", "Tiers"],
        [
            str(len(sites)),
            f"{avg_dr:.0f}",
            f"{total_traffic:,}",
            f"{len(premium)} Premium · {len(standard)} Standard"
        ]
    ]
    summary_table = Table(summary_data, colWidths=[4*cm, 4*cm, 5*cm, 5*cm])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
        ("TEXTCOLOR",  (0, 0), (-1, 0), colors.white),
        ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",   (0, 0), (-1, 0), 9),
        ("BACKGROUND", (0, 1), (-1, 1), LIGHT),
        ("FONTSIZE",   (0, 1), (-1, 1), 11),
        ("FONTNAME",   (0, 1), (-1, 1), "Helvetica-Bold"),
        ("ALIGN",      (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",     (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [LIGHT]),
        ("TOPPADDING",  (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e5e7eb")),
        ("ROUNDEDCORNERS", [4]),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 16))

    def site_table(site_list: list[dict], bg_color):
        if not site_list:
            return None
        data = [["Site", "URL", "DR", "Traffic/mo", "Your Price"]]
        for s in site_list:
            data.append([
                s.get("Site Name") or s.get("name", ""),
                s.get("URL") or s.get("url", ""),
                str(s.get("DR") or s.get("dr", "")),
                f"{int(s.get('Traffic') or s.get('traffic') or 0):,}",
                f"${s.get('Client Price') or s.get('client_price', 'TBC')}",
            ])
        t = Table(data, colWidths=[4*cm, 6*cm, 1.5*cm, 2.5*cm, 2.5*cm])
        t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, 0),   ACCENT),
            ("TEXTCOLOR",     (0, 0), (-1, 0),   colors.white),
            ("FONTNAME",      (0, 0), (-1, 0),   "Helvetica-Bold"),
            ("FONTSIZE",      (0, 0), (-1, 0),   8),
            ("ROWBACKGROUNDS",(0, 1), (-1, -1),  [colors.white, bg_color]),
            ("FONTSIZE",      (0, 1), (-1, -1),  8),
            ("ALIGN",         (2, 0), (-1, -1),  "CENTER"),
            ("VALIGN",        (0, 0), (-1, -1),  "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1),  5),
            ("BOTTOMPADDING", (0, 0), (-1, -1),  5),
            ("GRID",          (0, 0), (-1, -1),  0.3, colors.HexColor("#e5e7eb")),
        ]))
        return t

    if premium:
        story.append(Paragraph("⭐ Premium Sites (50K+ traffic/mo)", h2_style))
        t = site_table(premium, PREMIUM_BG)
        if t:
            story.append(t)
        story.append(Spacer(1, 12))

    if standard:
        story.append(Paragraph("✅ Standard Sites (5K–40K traffic/mo)", h2_style))
        t = site_table(standard, STANDARD_BG)
        if t:
            story.append(t)

    # Footer CTA
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=1, color=MUTED, spaceAfter=12))
    story.append(Paragraph(
        "Ready to get started? Reply to this email or book a call to confirm your selection. "
        "We handle everything — content, placement, and reporting.",
        body_style
    ))
    story.append(Paragraph(
        f"<font color='#6b7280' size='8'>Generated {datetime.now().strftime('%d %b %Y %H:%M')} · "
        "Prices valid for 30 days · All sites manually vetted</font>",
        body_style
    ))

    doc.build(story)
    return output_path
