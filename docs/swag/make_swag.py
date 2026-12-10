#!/usr/bin/env python3
"""Generate the OpenVAG A4 sticker and label sheets.

Requires reportlab and qrcode. Outputs print-ready PDFs into this directory:

    openvag-round-stickers-a4.pdf
    openvag-device-labels-a4.pdf
    openvag-wordmark-stickers-a4.pdf

Print at 100 % / "actual size" on A4. Cut on the light grey lines.
"""
from __future__ import annotations

from pathlib import Path

import qrcode
from reportlab.lib.colors import Color, HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

HERE = Path(__file__).resolve().parent

BRAND = HexColor("#0B6B4F")
BRAND2 = HexColor("#0A4F78")
INK = HexColor("#17202A")
MUTED = HexColor("#586575")
LINE = HexColor("#D9E1EA")
PAPER = HexColor("#FFFFFF")
WASH = HexColor("#F6F8FA")

SITE = "https://leksarodic.github.io/openvag/"
W = A4[0]
H = A4[1]


def text_out(c: canvas.Canvas, x: float, y: float, text: str, font: str,
             size: float, tracking: float, color: Color) -> None:
    t = c.beginText(x, y)
    t.setFont(font, size)
    t.setFillColor(color)
    t.setCharSpace(tracking)
    t.textOut(text)
    c.drawText(t)


def tracked(c: canvas.Canvas, x: float, y: float, text: str, font: str,
            size: float, tracking: float, color: Color, centered: bool = False) -> float:
    width = c.stringWidth(text, font, size) + tracking * max(0, len(text) - 1)
    if centered:
        x -= width / 2
    text_out(c, x, y, text, font, size, tracking, color)
    return width


def gradient_round_rect(c: canvas.Canvas, x: float, y: float, w: float, h: float,
                        r: float) -> None:
    c.saveState()
    path = c.beginPath()
    path.roundRect(x, y, w, h, r)
    c.clipPath(path, stroke=0, fill=0)
    c.linearGradient(x, y, x + w, y + h, (BRAND, BRAND2), extend=True)
    c.restoreState()


def mark(c: canvas.Canvas, x: float, y: float, size: float) -> None:
    """Rounded gradient tile with the OV monogram. (x, y) is bottom-left."""
    gradient_round_rect(c, x, y, size, size, size * 0.24)
    text = "OV"
    font_size = size * 0.36
    tracking = -size * 0.015
    tw = c.stringWidth(text, "Helvetica-Bold", font_size) + tracking
    text_out(c, x + (size - tw) / 2, y + size * 0.33, text, "Helvetica-Bold",
             font_size, tracking, PAPER)


def wordmark(c: canvas.Canvas, x: float, base: float, size: float,
             color: Color = INK) -> float:
    c.setFont("Helvetica-Bold", size)
    c.setFillColor(color)
    c.drawString(x, base, "OpenVAG")
    return c.stringWidth("OpenVAG", "Helvetica-Bold", size)


def qr(c: canvas.Canvas, x: float, y: float, size: float, url: str,
       color: Color = INK) -> None:
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,
                         border=0, box_size=1)
    code.add_data(url)
    code.make(fit=True)
    matrix = code.get_matrix()
    n = len(matrix)
    cell = size / n
    c.setFillColor(color)
    for row, line in enumerate(matrix):
        for col, bit in enumerate(line):
            if bit:
                c.rect(x + col * cell, y + (n - 1 - row) * cell, cell, cell,
                       stroke=0, fill=1)


def cut_circle(c: canvas.Canvas, cx: float, cy: float, d: float) -> None:
    c.setStrokeColor(LINE)
    c.setLineWidth(0.35)
    c.circle(cx, cy, d / 2, stroke=1, fill=0)


def cut_rect(c: canvas.Canvas, x: float, y: float, w: float, h: float,
             r: float = 1.5) -> None:
    c.setStrokeColor(LINE)
    c.setLineWidth(0.35)
    c.roundRect(x, y, w, h, r, stroke=1, fill=0)


def round_sticker(c: canvas.Canvas, cx: float, cy: float, d: float,
                  variant: int) -> None:
    cut_circle(c, cx, cy, d)
    if variant == 0:
        s = 21 * mm
        mark(c, cx - s / 2, cy + 2.5 * mm, s)
        wordmark(c, cx - 16.6 * mm, cy - 7.5 * mm, 7.2 * mm, INK)
        tracked(c, cx, cy - 11.5 * mm, "OPEN DIAGNOSTICS", "Helvetica-Bold",
                2.4 * mm, 0.9 * mm, MUTED, centered=True)
    elif variant == 1:
        s = 24 * mm
        mark(c, cx - s / 2, cy - s / 2, s)
    else:
        wordmark(c, cx - 17.4 * mm, cy + 1.2 * mm, 11 * mm, INK)
        tracked(c, cx, cy - 5.2 * mm, "OPEN DIAGNOSTICS", "Helvetica-Bold",
                2.8 * mm, 1.2 * mm, BRAND, centered=True)
        c.setStrokeColor(BRAND)
        c.setLineWidth(0.6)
        c.line(cx - 8 * mm, cy - 8.4 * mm, cx + 8 * mm, cy - 8.4 * mm)


def sheet_round(path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setTitle("OpenVAG round stickers")
    d = 48 * mm
    gx, gy = 8 * mm, 7 * mm
    cols, rows = 3, 5
    total_w = cols * d + (cols - 1) * gx
    total_h = rows * d + (rows - 1) * gy
    x0 = (W - total_w) / 2 + d / 2
    y0 = (H - total_h) / 2 + d / 2
    i = 0
    for row in range(rows):
        for col in range(cols):
            round_sticker(c, x0 + col * (d + gx), y0 + row * (d + gy), d, i % 3)
            i += 1
    c.showPage()
    c.save()


def device_label(c: canvas.Canvas, x: float, y: float, w: float, h: float) -> None:
    c.setFillColor(PAPER)
    c.setStrokeColor(LINE)
    c.setLineWidth(0.35)
    c.roundRect(x, y, w, h, 2.6 * mm, stroke=1, fill=1)

    m = 12 * mm
    mark(c, x + 5 * mm, y + h - 5 * mm - m, m)
    wordmark(c, x + 5 * mm + m + 3 * mm, y + h - 11.5 * mm, 6.4 * mm)
    tracked(c, x + 5 * mm + m + 3 * mm, y + h - 15.2 * mm, "ESP32-S3 · VAG DIAGNOSTICS",
            "Helvetica-Bold", 1.9 * mm, 0.35 * mm, MUTED)

    c.setStrokeColor(LINE)
    c.setLineWidth(0.3)
    c.line(x + 5 * mm, y + h - 18.5 * mm, x + w - 5 * mm, y + h - 18.5 * mm)

    fields = [("SERIAL", 29 * mm, None), ("WI-FI SSID", 21 * mm, None),
              ("PASSWORD", 21 * mm, None), ("ADDRESS", 21 * mm, "192.168.4.1")]
    fy = y + h - 23.5 * mm
    for label, blank, value in fields:
        tracked(c, x + 5 * mm, fy + 1.2 * mm, label, "Helvetica-Bold", 1.7 * mm,
                0.3 * mm, MUTED)
        if value:
            c.setFont("Helvetica-Bold", 2.5 * mm)
            c.setFillColor(BRAND2)
            c.drawString(x + 18 * mm, fy, value)
        else:
            c.setStrokeColor(LINE)
            c.setDash(0.4, 0.7)
            c.line(x + 18 * mm, fy, x + 18 * mm + blank, fy)
            c.setDash()
        fy -= 5.7 * mm

    qs = 17 * mm
    qr(c, x + w - 5 * mm - qs, y + 4.5 * mm, qs, SITE)
    tracked(c, x + w - 5 * mm - qs, y + 2.2 * mm, "OPENVAG PROJECT", "Helvetica-Bold",
            1.5 * mm, 0.2 * mm, MUTED)


def wifi_tag(c: canvas.Canvas, x: float, y: float, w: float, h: float) -> None:
    c.setFillColor(PAPER)
    c.setStrokeColor(LINE)
    c.setLineWidth(0.35)
    c.roundRect(x, y, w, h, 2.2 * mm, stroke=1, fill=1)

    qs = 12 * mm
    qr(c, x + 3 * mm, y + (h - qs) / 2, qs, SITE)

    tx = x + 3 * mm + qs + 3 * mm
    tracked(c, tx, y + h - 5.0 * mm, "WI-FI", "Helvetica-Bold", 1.8 * mm,
            0.5 * mm, BRAND)
    c.setFont("Helvetica-Bold", 4.6 * mm)
    c.setFillColor(INK)
    c.drawString(tx, y + h - 10.7 * mm, "OpenVAG-XXXX")
    c.setFont("Helvetica", 3.7 * mm)
    c.setFillColor(MUTED)
    c.drawString(tx, y + h - 14.5 * mm, "openvag-xxxx")
    c.setFont("Helvetica-Bold", 2.8 * mm)
    c.setFillColor(BRAND2)
    c.drawString(tx, y + 3.7 * mm, "192.168.4.1")


def sheet_labels(path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setTitle("OpenVAG device labels")
    lw, lh = 88 * mm, 46 * mm
    gx, gy = 7 * mm, 6 * mm
    cols = 2
    total_w = cols * lw + gx
    x0 = (W - total_w) / 2
    y_top = H - 14 * mm
    for row in range(3):
        for col in range(cols):
            device_label(c, x0 + col * (lw + gx), y_top - (row + 1) * lh - row * gy,
                         lw, lh)

    tw, th = 60 * mm, 23 * mm
    tgx, tgy = 2 * mm, 4 * mm
    t_cols = 3
    total_tw = t_cols * tw + (t_cols - 1) * tgx
    tx0 = (W - total_tw) / 2
    ty = 22 * mm
    for row in range(4):
        for col in range(t_cols):
            wifi_tag(c, tx0 + col * (tw + tgx), ty + row * (th + tgy), tw, th)
    c.showPage()
    c.save()


def wordmark_sticker(c: canvas.Canvas, x: float, y: float, w: float, h: float,
                     large: bool, variant: int = 0) -> None:
    c.setFillColor(PAPER)
    c.setStrokeColor(LINE)
    c.setLineWidth(0.35)
    c.roundRect(x, y, w, h, 2.4 * mm, stroke=1, fill=1)

    if not large and variant == 1:
        m = 13 * mm
        mark(c, x + (w - m) / 2, y + (h - m) / 2, m)
        return
    if not large and variant == 2:
        size = 7.6 * mm
        tw = c.stringWidth("OpenVAG", "Helvetica-Bold", size)
        wordmark(c, x + (w - tw) / 2, y + h / 2 + 0.4 * mm, size)
        tracked(c, x + w / 2, y + h / 2 - 4.2 * mm, "OPEN DIAGNOSTICS",
                "Helvetica-Bold", 1.9 * mm, 0.55 * mm, MUTED, centered=True)
        return

    if large:
        m = 23 * mm
        mark(c, x + 8 * mm, y + (h - m) / 2, m)
        wordmark(c, x + 8 * mm + m + 5 * mm, y + h / 2 + 0.6 * mm, 15 * mm)
        tracked(c, x + 8 * mm + m + 5 * mm, y + h / 2 - 5.2 * mm, "OPEN DIAGNOSTICS",
                "Helvetica-Bold", 3.0 * mm, 1.1 * mm, MUTED)
        tracked(c, x + 8 * mm + m + 5 * mm, y + h / 2 - 9.2 * mm, "OPEN SOURCE · GOLF V PQ35",
                "Helvetica-Bold", 2.3 * mm, 0.5 * mm, BRAND)
    else:
        m = 12 * mm
        mark(c, x + 5 * mm, y + (h - m) / 2, m)
        wordmark(c, x + 5 * mm + m + 3 * mm, y + h / 2 + 0.2 * mm, 7.4 * mm)
        tracked(c, x + 5 * mm + m + 3 * mm, y + h / 2 - 4.2 * mm, "OPEN DIAGNOSTICS",
                "Helvetica-Bold", 2.0 * mm, 0.55 * mm, MUTED)


def sheet_wordmark(path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setTitle("OpenVAG wordmark stickers")

    bw, bh = 186 * mm, 56 * mm
    bx = (W - bw) / 2
    by = H - 14 * mm - bh
    wordmark_sticker(c, bx, by, bw, bh, large=True)

    sw, sh = 60 * mm, 30 * mm
    sgx, sgy = 6 * mm, 5 * mm
    cols, rows = 3, 6
    total = cols * sw + (cols - 1) * sgx
    sx = (W - total) / 2
    sy = by - 9 * mm
    i = 0
    for row in range(rows):
        for col in range(cols):
            wordmark_sticker(c, sx + col * (sw + sgx), sy - (row + 1) * sh - row * sgy,
                             sw, sh, large=False, variant=i % 3)
            i += 1
    c.showPage()
    c.save()


def main() -> None:
    sheet_round(HERE / "openvag-round-stickers-a4.pdf")
    sheet_labels(HERE / "openvag-device-labels-a4.pdf")
    sheet_wordmark(HERE / "openvag-wordmark-stickers-a4.pdf")
    for name in ("openvag-round-stickers-a4.pdf", "openvag-device-labels-a4.pdf",
                 "openvag-wordmark-stickers-a4.pdf"):
        print(HERE / name)


if __name__ == "__main__":
    main()
