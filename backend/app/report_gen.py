"""
PRISM — GST Debit Note & ITC Recovery Notice Generator

Uses ReportLab to generate an executive-grade, PRISM-branded PDF notice
for any finding, citing exact invoice numbers, GSTINs, statutory rules,
and rupee recovery amounts.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.schemas import ForensicFinding

PRISM_BLUE = colors.HexColor("#0f766e")
PRISM_ACCENT = colors.HexColor("#b42318")
PRISM_GRAY = colors.HexColor("#5b6b82")
PRISM_LIGHT = colors.HexColor("#f0fdfa")


def format_inr(amount: float) -> str:
    s = f"{amount:,.2f}"
    # Indian numbering: last 3 digits, then groups of 2
    if "." in s:
        int_part, dec_part = s.split(".")
    else:
        int_part, dec_part = s, "00"
    int_part = int_part.replace(",", "")
    if len(int_part) > 3:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        int_part = ",".join(groups + [last3])
    return f"Rs. {int_part}.{dec_part}"


def sanitize_text(text: str) -> str:
    """Replace any Unicode rupee symbol with 'Rs. ' to prevent ReportLab black square rendering."""
    if not text:
        return ""
    return text.replace("₹", "Rs. ").replace("\u20b9", "Rs. ")


def generate_notice_pdf(finding: ForensicFinding, output_path: Path) -> Path:
    """Generate a PRISM-branded GST Debit Note & ITC Recovery Notice PDF."""
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title=f"PRISM Recovery Notice {finding.finding_id}",
    )

    styles = getSampleStyleSheet()
    style_title = ParagraphStyle(
        "PRISMTitle", parent=styles["Title"], fontSize=22, textColor=PRISM_BLUE, spaceAfter=2
    )
    style_subtitle = ParagraphStyle(
        "PRISMSubtitle", parent=styles["Normal"], fontSize=10, textColor=PRISM_GRAY, alignment=TA_CENTER
    )
    style_h2 = ParagraphStyle(
        "H2", parent=styles["Heading2"], fontSize=13, textColor=PRISM_BLUE, spaceBefore=12, spaceAfter=6
    )
    style_body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10, leading=14)
    style_sev = ParagraphStyle(
        "Severity", parent=styles["Normal"], fontSize=11, textColor=colors.white, alignment=TA_CENTER
    )

    story = []

    # ===== HEADER =====
    story.append(Paragraph("PRISM", style_title))
    story.append(Paragraph("Deterministic Financial Forensic &amp; Tax Leakage Graph Engine", style_subtitle))
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=2, color=PRISM_BLUE))
    story.append(Spacer(1, 10))

    # Notice title
    story.append(Paragraph("GST DEBIT NOTE &amp; ITC RECOVERY NOTICE", styles["Heading1"]))
    story.append(Paragraph(f"Notice Reference: PRISM/{finding.finding_id}/{datetime.now().year}", style_body))
    story.append(Paragraph(f"Issue Date: {datetime.now().strftime('%d-%m-%Y')}", style_body))
    story.append(Spacer(1, 8))

    # Severity banner
    sev_color = {"critical": PRISM_ACCENT, "high": colors.HexColor("#ea580c"),
                 "medium": colors.HexColor("#ca8a04"), "low": PRISM_GRAY}[finding.severity]
    sev_table = Table(
        [[Paragraph(f"SEVERITY: {finding.severity.upper()}  |  CATEGORY: {finding.category.replace('_', ' ').upper()}", style_sev)]],
        colWidths=[17 * cm],
    )
    sev_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), sev_color),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(sev_table)
    story.append(Spacer(1, 12))

    # ===== RECOVERY SUMMARY =====
    story.append(Paragraph("1. Recovery Summary", style_h2))
    amount = format_inr(finding.recoverable_amount_inr)
    summary_table = Table([
        ["Recoverable Amount (ITC + Penalty Basis)", Paragraph(f"<b>{amount}</b>", styles["Normal"])],
        ["Finding ID", finding.finding_id],
        ["Category", finding.category.replace("_", " ").title()],
        ["Evidence Document", finding.evidence_doc_id],
    ], colWidths=[9 * cm, 8 * cm])
    summary_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, PRISM_GRAY),
        ("BACKGROUND", (0, 0), (0, -1), PRISM_LIGHT),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(summary_table)

    # ===== STATUTORY BASIS =====
    story.append(Paragraph("2. Statutory Basis", style_h2))
    story.append(Paragraph(sanitize_text(finding.statutory_reference), style_body))

    # ===== FINDING DETAILS =====
    story.append(Paragraph("3. Finding Details", style_h2))
    story.append(Paragraph(sanitize_text(finding.explanation), style_body))

    # ===== RECOMMENDED ACTION =====
    story.append(Paragraph("4. Recommended Action", style_h2))
    story.append(Paragraph(sanitize_text(finding.recommended_action), style_body))

    # ===== ENTITIES INVOLVED =====
    story.append(Paragraph("5. Entities Involved", style_h2))
    entity_rows = [[f"Node {i+1}", node_id] for i, node_id in enumerate(finding.involved_node_ids)]
    entity_table = Table(entity_rows, colWidths=[4 * cm, 13 * cm])
    entity_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, PRISM_GRAY),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(entity_table)

    # ===== FOOTER =====
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=1, color=PRISM_GRAY))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "This notice was generated deterministically by PRISM's forensic graph engine from ingested "
        "invoice, GSTR-2B, bank statement and GSTIN registry data. All amounts are computed from source "
        "documents. Please verify with your tax consultant before filing.",
        ParagraphStyle("Footnote", parent=style_body, fontSize=8, textColor=PRISM_GRAY),
    ))

    doc.build(story)
    return output_path
