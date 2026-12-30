"""
PDF Invoice & Gift Packing Slip generator using ReportLab.
PRD FR-ADM-04, BR-G01: Gift orders MUST hide prices on the packing slip!
"""
import io
from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from apps.core.money import format_minor


def generate_order_pdf(order, packing_slip: bool = False) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    hide_prices = packing_slip and order.is_gift

    # Header
    c.setFillColor(colors.HexColor("#1F3B32"))
    c.setFont("Helvetica-Bold", 18)
    c.drawString(20 * mm, height - 20 * mm, settings.BRAND_NAME)
    c.setFillColor(colors.HexColor("#4D6F61"))
    c.setFont("Helvetica-Oblique", 8.5)
    c.drawString(20 * mm, height - 25 * mm, getattr(settings, "BRAND_TAGLINE", "Little Moments, Wrapped in Love."))

    c.setFillColor(colors.HexColor("#222622"))
    c.setFont("Helvetica", 10)
    doc_title = "GIFT PACKING SLIP" if hide_prices else ("PACKING SLIP" if packing_slip else "TAX INVOICE (DEMO)")
    c.drawRightString(width - 20 * mm, height - 22 * mm, doc_title)

    c.setStrokeColor(colors.HexColor("#EBE1D3"))
    c.line(20 * mm, height - 29 * mm, width - 20 * mm, height - 29 * mm)

    y = height - 38 * mm
    c.setFont("Helvetica-Bold", 10)
    c.drawString(20 * mm, y, f"Order: {order.number}")
    c.drawRightString(width - 20 * mm, y, f"Date: {order.placed_at.strftime('%d %b %Y')}")
    y -= 6 * mm
    c.setFont("Helvetica", 9)
    c.drawString(20 * mm, y, f"Status: {order.status.replace('_', ' ').title()}")
    c.drawRightString(width - 20 * mm, y, f"Shipping: {order.shipping_method_label}")

    # Ship-to address
    y -= 12 * mm
    addr = order.shipping_address or {}
    c.setFont("Helvetica-Bold", 9)
    c.drawString(20 * mm, y, "Deliver To:")
    y -= 5 * mm
    c.setFont("Helvetica", 9)
    for line in [
        addr.get("recipient_name", ""),
        addr.get("line1", ""),
        addr.get("line2", ""),
        f"{addr.get('city', '')}, {addr.get('region', '')} {addr.get('postal_code', '')}",
        addr.get("country", ""),
    ]:
        if line and line.strip():
            c.drawString(20 * mm, y, line.strip())
            y -= 4.5 * mm

    # Gift message (BR-G01)
    if order.is_gift and order.gift_message:
        y -= 6 * mm
        c.setFillColor(colors.HexColor("#E8EEE7"))
        c.rect(20 * mm, y - 14 * mm, width - 40 * mm, 16 * mm, fill=1, stroke=0)
        c.setFillColor(colors.HexColor("#29483E"))
        c.setFont("Helvetica-Bold", 9)
        c.drawString(24 * mm, y - 3 * mm, "Gift Note:")
        c.setFont("Helvetica-Oblique", 9)
        c.drawString(24 * mm, y - 9 * mm, order.gift_message[:110])
        y -= 20 * mm
        c.setFillColor(colors.HexColor("#292D29"))

    # Line items table header
    y -= 10 * mm
    c.setFont("Helvetica-Bold", 9)
    c.drawString(20 * mm, y, "Item")
    c.drawString(95 * mm, y, "SKU")
    c.drawRightString(145 * mm, y, "Qty")
    if not hide_prices:
        c.drawRightString(width - 20 * mm, y, "Amount")
    y -= 3 * mm
    c.line(20 * mm, y, width - 20 * mm, y)
    y -= 6 * mm

    c.setFont("Helvetica", 9)
    for item in order.items.all():
        c.drawString(20 * mm, y, f"{item.name_snapshot} ({item.colour_snapshot}, {item.size_snapshot})"[:46])
        c.drawString(95 * mm, y, item.sku_snapshot)
        c.drawRightString(145 * mm, y, str(item.quantity))
        if not hide_prices:
            c.drawRightString(width - 20 * mm, y, format_minor(item.unit_price_minor * item.quantity, order.currency))
        y -= 6 * mm

    if not hide_prices:
        y -= 4 * mm
        c.line(110 * mm, y, width - 20 * mm, y)
        y -= 6 * mm
        totals = [
            ("Subtotal", order.subtotal_minor),
            ("Discount", -order.discount_minor),
            ("Shipping", order.shipping_minor),
        ]
        if order.gift_wrap_minor:
            totals.append(("Gift Wrap", order.gift_wrap_minor))
        totals.append(("Included / Applied Tax", order.tax_minor))
        for label, amt in totals:
            c.setFont("Helvetica", 9)
            c.drawString(115 * mm, y, label)
            c.drawRightString(width - 20 * mm, y, format_minor(amt, order.currency))
            y -= 5 * mm
        c.setFont("Helvetica-Bold", 10)
        c.drawString(115 * mm, y, "Total")
        c.drawRightString(width - 20 * mm, y, format_minor(order.total_minor, order.currency))
    else:
        y -= 10 * mm
        c.setFont("Helvetica-Oblique", 9)
        c.drawString(20 * mm, y, "Prices are hidden because this order is marked as a gift.")

    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#656A61"))
    c.drawString(20 * mm, 16 * mm, f"{settings.BRAND_NAME} — {getattr(settings, 'BRAND_TAGLINE', 'Little Moments, Wrapped in Love.')} · Tax rates & legal entity details pending final approval.")

    c.showPage()
    c.save()
    return buf.getvalue()
