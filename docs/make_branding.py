"""Genera los assets de marca de Medusa (logo, banner y social preview)."""
from __future__ import annotations

import base64
import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ICON = ROOT / "medusa" / "client" / "assets" / "medusa.png"
OUT = ROOT / "docs" / "assets" / "branding"
OUT.mkdir(parents=True, exist_ok=True)

FONT_DIR = Path("/usr/share/fonts/truetype/lato")
F_BLACK = FONT_DIR / "Lato-Black.ttf"
F_BOLD = FONT_DIR / "Lato-Bold.ttf"
F_SEMI = FONT_DIR / "Lato-Semibold.ttf"
F_MED = FONT_DIR / "Lato-Medium.ttf"

BG1 = (8, 4, 15)
BG2 = (21, 8, 38)
ACCENT = (124, 58, 237)
ACCENT_HI = (139, 92, 246)
TEXT = (239, 233, 251)
MUTED = (169, 155, 199)


def font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def gradient(size: tuple[int, int]) -> Image.Image:
    w, h = size
    base = Image.new("RGB", size, BG1)
    top = Image.new("RGB", size, BG2)
    mask = Image.new("L", size)
    md = ImageDraw.Draw(mask)
    for x in range(w):
        md.line([(x, 0), (x, h)], fill=int(255 * (x / max(1, w - 1)) ** 1.4))
    base.paste(top, (0, 0), mask)
    return base


def glow(size: tuple[int, int], center: tuple[int, int], radius: int, color: tuple[int, int, int], alpha: int) -> Image.Image:
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = center
    d.ellipse([x - radius, y - radius, x + radius, y + radius], fill=(*color, alpha))
    return layer.filter(ImageFilter.GaussianBlur(radius * 0.55))


def rounded_icon(size: int) -> Image.Image:
    icon = Image.open(ICON).convert("RGBA").resize((size, size), Image.LANCZOS)
    return icon


def banner() -> None:
    w, h = 1200, 320
    img = gradient((w, h)).convert("RGBA")
    img.alpha_composite(glow((w, h), (250, 160), 260, ACCENT, 90))
    img.alpha_composite(glow((w, h), (1050, 220), 220, ACCENT_HI, 45))

    icon = rounded_icon(190)
    img.alpha_composite(icon, (95, 65))

    d = ImageDraw.Draw(img)
    d.text((330, 92), "Medusa", font=font(F_BLACK, 96), fill=TEXT)
    d.text(
        (334, 205),
        "Mensajería privada con cifrado de extremo a extremo",
        font=font(F_MED, 30),
        fill=MUTED,
    )
    d.rounded_rectangle([334, 258, 334 + 72, 262], radius=2, fill=ACCENT_HI)
    img.convert("RGB").save(OUT / "banner.png")
    print("banner.png", img.size)


def social() -> None:
    w, h = 1280, 640
    img = gradient((w, h)).convert("RGBA")
    img.alpha_composite(glow((w, h), (640, 250), 380, ACCENT, 85))
    img.alpha_composite(glow((w, h), (1050, 520), 260, ACCENT_HI, 40))

    icon = rounded_icon(260)
    img.alpha_composite(icon, ((w - 260) // 2, 92))

    d = ImageDraw.Draw(img)
    title = "Medusa"
    f = font(F_BLACK, 110)
    tw = d.textlength(title, font=f)
    d.text(((w - tw) / 2, 380), title, font=f, fill=TEXT)

    sub = "Mensajería privada · cifrado de extremo a extremo"
    fs = font(F_MED, 34)
    sw = d.textlength(sub, font=fs)
    d.text(((w - sw) / 2, 505), sub, font=fs, fill=MUTED)

    pill = "X3DH  +  Double Ratchet"
    fp = font(F_SEMI, 24)
    pw = d.textlength(pill, font=fp)
    d.rounded_rectangle(
        [(w - pw) / 2 - 24, 560, (w + pw) / 2 + 24, 610], radius=25, outline=ACCENT_HI, width=2
    )
    d.text(((w - pw) / 2, 572), pill, font=fp, fill=ACCENT_HI)
    img.convert("RGB").save(OUT / "social-preview.png")
    print("social-preview.png", img.size)


def logo_files() -> None:
    icon = Image.open(ICON).convert("RGBA")
    icon.resize((512, 512), Image.LANCZOS).save(OUT / "logo.png")
    small = icon.resize((256, 256), Image.LANCZOS)
    buf = io.BytesIO()
    small.save(buf, format="PNG", optimize=True)
    data = base64.b64encode(buf.getvalue()).decode("ascii")
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="512" height="160" viewBox="0 0 512 160">
  <!-- Plantilla de logo Medusa: editá colores y texto.
       Colores de marca: fondo #08040f / #150826, acento #7c3aed, texto #efe9fb -->
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#08040f"/>
      <stop offset="1" stop-color="#150826"/>
    </linearGradient>
  </defs>
  <rect width="512" height="160" rx="16" fill="url(#bg)"/>
  <image x="16" y="16" width="128" height="128" href="data:image/png;base64,{data}"/>
  <text x="164" y="86" font-family="Lato, Arial, sans-serif" font-size="54" font-weight="900" fill="#efe9fb">Medusa</text>
  <text x="166" y="118" font-family="Lato, Arial, sans-serif" font-size="15" fill="#a99bc7">Mensajería privada con cifrado E2E</text>
</svg>
'''
    (OUT / "medusa-logo.svg").write_text(svg, encoding="utf-8")
    print("logo.png y medusa-logo.svg")


def brand_readme() -> None:
    (OUT / "README.md").write_text(
        """# Identidad de marca

| Recurso | Uso |
|---|---|
| `logo.png` | Ícono de la app (512 px) |
| `medusa-logo.svg` | Plantilla editable del logo horizontal |
| `banner.png` | Encabezado del README (1200×320) |
| `social-preview.png` | Vista previa social del repo (1280×640) |

## Colores

| Nombre | Hex |
|---|---|
| Fondo profundo | `#08040f` |
| Fondo violeta | `#150826` |
| Acento | `#7c3aed` |
| Acento claro | `#8b5cf6` |
| Texto | `#efe9fb` |
| Texto suave | `#a99bc7` |

## Tipografía

Lato (Black para el nombre, Medium/Semibold para textos secundarios).

## Uso

El logo y el nombre pertenecen al proyecto Medusa. No modificar el ícono ni
usar la marca para representar otro producto.

Para regenerar las imágenes: `python3 docs/make_branding.py` (requiere Pillow).
""",
        encoding="utf-8",
    )


if __name__ == "__main__":
    logo_files()
    banner()
    social()
    brand_readme()
