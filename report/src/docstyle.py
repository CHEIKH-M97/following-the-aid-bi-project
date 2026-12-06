"""Shared look of our PDF deliverables (same fonts and colours as the Phase 1 proposal)."""
import os
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, Table, TableStyle

FONT_DIR = r"C:\Windows\Fonts"
pdfmetrics.registerFont(TTFont("Calibri", os.path.join(FONT_DIR, "calibri.ttf")))
pdfmetrics.registerFont(TTFont("Calibri-Bold", os.path.join(FONT_DIR, "calibrib.ttf")))
pdfmetrics.registerFont(TTFont("Calibri-Italic", os.path.join(FONT_DIR, "calibrii.ttf")))
pdfmetrics.registerFontFamily("Calibri", normal="Calibri", bold="Calibri-Bold", italic="Calibri-Italic", boldItalic="Calibri-Bold")

NAVY = colors.HexColor("#1F3A5F")
ACCENT = colors.HexColor("#2F6FDE")
LIGHT = colors.HexColor("#EAF0F8")
GRID = colors.HexColor("#B8C4D6")
GREY = colors.HexColor("#555555")

MEMBERS = "Yessin Cheikhrouhou, Nour Douzi"
COURSE = "Data Warehouse &amp; BI Project, 2026/27"

body = ParagraphStyle("body", fontName="Calibri", fontSize=10, leading=13, spaceAfter=4)
small = ParagraphStyle("small", parent=body, fontSize=8.6, leading=10.6, spaceAfter=0)
small_b = ParagraphStyle("small_b", parent=small, fontName="Calibri-Bold", textColor=colors.white)
caption = ParagraphStyle("caption", parent=body, fontSize=8.6, leading=10.5, textColor=GREY, alignment=TA_CENTER, spaceAfter=6)
bullet = ParagraphStyle("bullet", parent=body, leftIndent=12, bulletIndent=2, spaceAfter=1.5)
h1 = ParagraphStyle("h1", fontName="Calibri-Bold", fontSize=12.5, leading=15, textColor=NAVY, spaceBefore=8, spaceAfter=4)
title_s = ParagraphStyle("title", fontName="Calibri-Bold", fontSize=18, leading=22, textColor=NAVY, alignment=TA_CENTER, spaceAfter=2)
meta_s = ParagraphStyle("meta", fontName="Calibri", fontSize=9.5, leading=12, textColor=GREY, alignment=TA_CENTER, spaceAfter=6)


def header_block(title, subtitle):
    return [Paragraph(title, title_s), Paragraph(subtitle + "<br/>" + COURSE + " &nbsp;|&nbsp; " + MEMBERS, meta_s)]


def bullets(items):
    return [Paragraph(t, bullet, bulletText="\u2022") for t in items]


def table(rows, widths, font=small, zebra=True, align_right=()):
    data = [[Paragraph(c, small_b) for c in rows[0]]] + [[Paragraph(str(c), font) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=widths, repeatRows=1)
    style = [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("GRID", (0, 0), (-1, -1), 0.4, GRID),
             ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2.2),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2), ("LEFTPADDING", (0, 0), (-1, -1), 4),
             ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if zebra:
        style += [("BACKGROUND", (0, i), (-1, i), LIGHT) for i in range(2, len(data), 2)]
    t.setStyle(TableStyle(style))
    return t


def footer(label):
    def draw(canvas, doc):
        canvas.saveState()
        canvas.setFont("Calibri", 8)
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawString(doc.leftMargin, 1.1 * cm, "Following the Aid: " + label)
        canvas.drawRightString(doc.pagesize[0] - doc.rightMargin, 1.1 * cm, "Page %d" % doc.page)
        canvas.restoreState()
    return draw
