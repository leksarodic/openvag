# OpenVAG Swag

Print-ready A4 sticker sheets and label templates. Everything is vector, generated from
[`make_swag.py`](make_swag.py), and uses the same mark and colours as the project site.

## Sheets

| File | Contents | Cut |
|---|---|---|
| [`openvag-square-stickers-a4.pdf`](openvag-square-stickers-a4.pdf) | 15 × 48 mm square stickers, three designs | Square |
| [`openvag-wordmark-stickers-a4.pdf`](openvag-wordmark-stickers-a4.pdf) | 1 × 186 × 56 mm banner + 18 × 60 × 30 mm stickers | Rounded rectangle |
| [`openvag-device-labels-a4.pdf`](openvag-device-labels-a4.pdf) | 6 × 88 × 46 mm equipment labels + 12 × 60 × 23 mm Wi-Fi tags | Rounded rectangle |

Previews: [square](preview-square.png) · [wordmark](preview-wordmark.png) ·
[labels](preview-labels.png)

Logo sources are in [`logo/`](logo/): gradient mark, horizontal logo and a monochrome mark for
single-colour printing.

## Print

- A4, **100 % / "actual size"**. Do not use "fit to page"; the cut lines assume real millimetres.
- White matte vinyl sticker paper or polyester label sheets. Paper is fine for boxes and laptops;
  vinyl survives a toolbox or an engine bay better.
- Print quality: 300 dpi or better. The PDFs are vector; the printer decides the final resolution.
- Cut on the light grey lines with scissors or a craft knife. The square sheet is designed for
  straight cuts; a guillotine or ruler and knife is faster than a circle punch.
- Optional: laminate with matte film before cutting for extra wear resistance. Do not laminate
  device labels that need pen writing.
- The QR codes point to <https://leksarodic.github.io/openvag/>.

Use a permanent marker on the equipment labels: serial, SSID, password. The `XXXX` in the Wi-Fi
tags is intentional; write the last four characters of the adapter serial over it.

## Where to put them

- Enclosure lid or bottom: one equipment label with serial and credentials.
- Laptop, toolbox, parts drawer: wordmark sticker.
- OBD pigtail or cable bag: Wi-Fi tag.
- Demo table / meetup: square stickers.

## Regenerate

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install reportlab qrcode pillow
python make_swag.py
```

The script writes the three PDFs into this directory. To refresh the previews on macOS:

```bash
qlmanage -t -s 1700 -o previews *.pdf
```

## Licence and marking

The OpenVAG name and logo are part of this project and covered by the documentation licence
(CC BY-SA 4.0). You may print, remix and give the stickers away; keep the attribution and do not
imply endorsement by Volkswagen AG or Ross-Tech. The project is independent and not affiliated with
any manufacturer.
