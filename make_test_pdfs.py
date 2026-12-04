
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors

def build_gst_invoice(filename, inv):
    c = canvas.Canvas(filename, pagesize=A4)
    w, h = A4

    # Outer border
    c.setStrokeColor(colors.HexColor("#1e293b"))
    c.setLineWidth(1.2)
    c.rect(36, 40, w - 72, h - 80)

    # Header band
    c.setFillColor(colors.HexColor("#f1f5f9"))
    c.rect(36, h - 95, w - 72, 55, fill=1, stroke=1)
    c.setFillColor(colors.HexColor("#0f172a"))
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, h - 68, "TAX INVOICE")
    c.setFont("Helvetica", 9)
    c.drawRightString(w - 50, h - 66, "Original for Recipient")

    # Supplier Box (Name printed directly above GSTIN for OCR parser)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, h - 122, inv["supplier_name"])
    c.setFont("Helvetica", 9.5)
    c.drawString(50, h - 138, inv["supplier_address"])
    c.setFont("Helvetica-Bold", 10)
    c.drawString(50, h - 155, f"GSTIN: {inv['supplier_gstin']}")

    # Invoice Metadata (Right side)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(355, h - 122, f"Invoice No: {inv['invoice_no']}")
    c.setFont("Helvetica", 9.5)
    c.drawString(355, h - 138, f"Date: {inv['date']}")
    c.drawString(355, h - 154, f"Place of Supply: Telangana (36)")

    # Divider
    c.line(36, h - 170, w - 36, h - 170)

    # Buyer Box
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(50, h - 190, "Billed To:")
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(50, h - 206, "Deccan Precision Engineering Pvt Ltd")
    c.setFont("Helvetica", 9.5)
    c.drawString(50, h - 221, "Plot 42, IDA Nacharam, Hyderabad")
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(50, h - 237, "GSTIN: 36AABCD4821M1ZL")

    # Line-Item Table Header
    table_top = h - 275
    c.setFillColor(colors.HexColor("#0f172a"))
    c.rect(45, table_top, w - 90, 24, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(52, table_top + 8, "#")
    c.drawString(72, table_top + 8, "Description of Goods")
    c.drawString(230, table_top + 8, "HSN")
    c.drawString(275, table_top + 8, "Qty")
    c.drawString(315, table_top + 8, "Rate")
    c.drawString(380, table_top + 8, "Taxable")
    c.drawString(445, table_top + 8, "GST %")
    c.drawString(495, table_top + 8, "Total")

    # Line-Item Row (Single horizontal row with HSN + >4 numbers)
    row_y = table_top - 24
    c.setFillColor(colors.black)
    c.setFont("Helvetica", 8.5)
    c.drawString(52, row_y + 7, "1")
    c.drawString(72, row_y + 7, inv["description"])
    c.drawString(230, row_y + 7, inv["hsn"])
    c.drawString(275, row_y + 7, inv["qty"])
    c.drawString(315, row_y + 7, inv["unit_rate"])
    c.drawString(380, row_y + 7, inv["taxable"])
    c.drawString(445, row_y + 7, inv["gst_pct"])
    c.drawString(495, row_y + 7, inv["total"])
    c.rect(45, row_y, w - 90, 24, fill=0, stroke=1)

    # Tax Summary Box
    sum_y = row_y - 90
    c.setFont("Helvetica", 9.5)
    c.drawString(355, sum_y + 55, f"Taxable Amount:      Rs. {inv['taxable']}")
    c.drawString(355, sum_y + 38, f"CGST ({inv['half_pct']}):         Rs. {inv['cgst']}")
    c.drawString(355, sum_y + 21, f"SGST ({inv['half_pct']}):         Rs. {inv['sgst']}")
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(355, sum_y,      f"Grand Total:         Rs. {inv['total']}")

    # Footer
    c.setFont("Helvetica-Oblique", 8.5)
    c.drawString(50, 62, "Computer-generated GST Tax Invoice | Subject to Hyderabad Jurisdiction")
    c.save()

invoices = [
    ("real_gst_invoice_1_clean.pdf", {
        "supplier_name": "Kaveri Industrial Bearings",
        "supplier_address": "Balanagar Industrial Area, Hyderabad",
        "supplier_gstin": "36AAACK4512N1Z4",
        "invoice_no": "KIB/25-26/104",
        "date": "14-11-2025",
        "description": "Precision Ball Bearings SKF-6205",
        "hsn": "8483",
        "qty": "10",
        "unit_rate": "10000.00",
        "taxable": "100000.00",
        "gst_pct": "18%",
        "half_pct": "9%",
        "cgst": "9000.00",
        "sgst": "9000.00",
        "total": "118000.00",
    }),
    ("real_gst_invoice_2_overcharge.pdf", {
        "supplier_name": "Telangana Corrugated Packaging",
        "supplier_address": "Jeedimetla Phase II, Hyderabad",
        "supplier_gstin": "36AAACT9988K1Z9",
        "invoice_no": "TCP/25-26/219",
        "date": "18-11-2025",
        "description": "Heavy Duty Corrugated Cartons",
        "hsn": "4819",
        "qty": "2000",
        "unit_rate": "100.00",
        "taxable": "200000.00",
        "gst_pct": "18%",
        "half_pct": "9%",
        "cgst": "18000.00",
        "sgst": "18000.00",
        "total": "236000.00",
    }),
]

for fname, data in invoices:
    build_gst_invoice(fname, data)

print("Created 2 realistic GST Tax Invoice PDFs!")