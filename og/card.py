#!/usr/bin/env python3
"""Unique 1200x630 Open Graph share image generator for Aerostratospheric.
Ported from /workspace/og-images-2026-12-30/card.py with aerostratospheric.com branding.
"""
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
from pathlib import Path
import hashlib
import math
import sys

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"

import base64

def _ensure_assets():
    for b64p in ASSETS.glob("*.b64"):
        rawp = ASSETS / b64p.name[:-4]
        if not rawp.exists():
            rawp.write_bytes(base64.b64decode(b64p.read_text(encoding="ascii")))

_ensure_assets()

W, H = 1200, 630

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf",
    "/usr/share/fonts/truetype/inter/Inter-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]

FONT_REG_CANDIDATES = [
    "/usr/share/fonts/truetype/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf",
    "/usr/share/fonts/truetype/inter/Inter-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
]

SKIES = [
    ASSETS / "media__index-video__TUbVi4WMSfQ.jpg",
    ASSETS / "images__near-space-view.jpg",
    ASSETS / "images__space-program-earth-limb.webp",
    ASSETS / "media__index-video__sunset-orig.jpg",
    ASSETS / "media__index-video__2gIGUX8ByZI.jpg",
]


def _pick_font_path(weight=700):
    cands = FONT_CANDIDATES if weight >= 600 else FONT_REG_CANDIDATES
    for p in cands:
        if Path(p).exists():
            return p
    return None


def font(size, weight=700):
    p = _pick_font_path(weight)
    if p is None:
        return ImageFont.load_default()
    f = ImageFont.truetype(p, size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        try:
            f.set_variation_by_name("Bold" if weight >= 600 else "Regular")
        except Exception:
            pass
    return f


def cover(im, w, h, fx=0.5, fy=0.5):
    im = im.convert("RGB")
    s = max(w / im.width, h / im.height)
    nw, nh = int(im.width * s + 0.5), int(im.height * s + 0.5)
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x = int((nw - w) * fx)
    y = int((nh - h) * fy)
    return im.crop((x, y, x + w, y + h))


def wrap(draw, text, fnt, maxw, maxlines=4):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > maxlines:
        lines = lines[:maxlines]
        while lines and draw.textlength(lines[-1] + "...", font=fnt) > maxw and " " in lines[-1]:
            lines[-1] = lines[-1].rsplit(" ", 1)[0]
        lines[-1] = lines[-1].rstrip(" ,;:") + "..."
    return lines


def motif(draw, kind, cx, cy, scale=1.0, color=(255, 255, 255, 230)):
    s = scale

    def line(pts, w=6):
        draw.line(pts, fill=color, width=max(2, int(w * s)), joint="curve")

    if kind == "balloon":
        draw.ellipse((cx - 70 * s, cy - 110 * s, cx + 70 * s, cy + 40 * s), outline=color, width=int(7 * s))
        line([(cx - 28 * s, cy + 32 * s), (cx, cy + 78 * s), (cx + 28 * s, cy + 32 * s)], 5)
        draw.rounded_rectangle((cx - 26 * s, cy + 78 * s, cx + 26 * s, cy + 118 * s), radius=6, outline=color, width=int(6 * s))
    elif kind == "rocket":
        line([(cx, cy - 120 * s), (cx + 42 * s, cy - 20 * s), (cx + 42 * s, cy + 55 * s),
              (cx - 42 * s, cy + 55 * s), (cx - 42 * s, cy - 20 * s), (cx, cy - 120 * s)], 6)
        line([(cx - 42 * s, cy + 20 * s), (cx - 78 * s, cy + 70 * s), (cx - 42 * s, cy + 55 * s)], 6)
        line([(cx + 42 * s, cy + 20 * s), (cx + 78 * s, cy + 70 * s), (cx + 42 * s, cy + 55 * s)], 6)
        draw.ellipse((cx - 16 * s, cy - 40 * s, cx + 16 * s, cy - 8 * s), outline=color, width=int(5 * s))
        line([(cx - 18 * s, cy + 55 * s), (cx, cy + 105 * s), (cx + 18 * s, cy + 55 * s)], 5)
    elif kind == "satellite":
        draw.rounded_rectangle((cx - 34 * s, cy - 28 * s, cx + 34 * s, cy + 28 * s), radius=6, outline=color, width=int(6 * s))
        draw.rectangle((cx - 120 * s, cy - 22 * s, cx - 42 * s, cy + 22 * s), outline=color, width=int(5 * s))
        draw.rectangle((cx + 42 * s, cy - 22 * s, cx + 120 * s, cy + 22 * s), outline=color, width=int(5 * s))
        line([(cx, cy - 28 * s), (cx, cy - 70 * s)], 5)
        draw.arc((cx - 28 * s, cy - 98 * s, cx + 28 * s, cy - 48 * s), 200, 340, fill=color, width=int(5 * s))
    elif kind == "radio":
        line([(cx, cy + 105 * s), (cx, cy - 75 * s)], 7)
        draw.ellipse((cx - 12 * s, cy - 88 * s, cx + 12 * s, cy - 64 * s), fill=color)
        for r in (42, 74, 106):
            draw.arc((cx - r * s, cy - 76 * s - r * s, cx + r * s, cy - 76 * s + r * s), 210, 330, fill=color, width=int(5 * s))
            draw.arc((cx - r * s, cy - 76 * s - r * s, cx + r * s, cy - 76 * s + r * s), 30, 150, fill=color, width=int(5 * s))
    elif kind == "chart":
        line([(cx - 105 * s, cy + 80 * s), (cx + 105 * s, cy + 80 * s)], 6)
        line([(cx - 105 * s, cy + 80 * s), (cx - 105 * s, cy - 90 * s)], 6)
        pts = [(cx - 85 * s, cy + 45 * s), (cx - 35 * s, cy - 10 * s), (cx + 10 * s, cy + 20 * s), (cx + 60 * s, cy - 55 * s), (cx + 95 * s, cy - 75 * s)]
        line(pts, 7)
        for px, py in pts:
            draw.ellipse((px - 7 * s, py - 7 * s, px + 7 * s, py + 7 * s), fill=color)
    elif kind == "bio":
        draw.ellipse((cx - 72 * s, cy - 72 * s, cx + 72 * s, cy + 72 * s), outline=color, width=int(6 * s))
        draw.ellipse((cx - 28 * s, cy - 28 * s, cx + 28 * s, cy + 28 * s), outline=color, width=int(5 * s))
        for ang in range(0, 360, 60):
            rad = math.radians(ang)
            x1, y1 = cx + 72 * s * math.cos(rad), cy + 72 * s * math.sin(rad)
            x2, y2 = cx + 102 * s * math.cos(rad), cy + 102 * s * math.sin(rad)
            line([(x1, y1), (x2, y2)], 5)
    elif kind == "stem":
        draw.ellipse((cx - 95 * s, cy - 38 * s, cx + 95 * s, cy + 38 * s), outline=color, width=int(5 * s))
        draw.ellipse((cx - 38 * s, cy - 95 * s, cx + 38 * s, cy + 95 * s), outline=color, width=int(5 * s))
        draw.ellipse((cx - 18 * s, cy - 18 * s, cx + 18 * s, cy + 18 * s), fill=color)
    else:
        draw.ellipse((cx - 92 * s, cy - 92 * s, cx + 92 * s, cy + 92 * s), outline=color, width=int(6 * s))
        draw.ellipse((cx - 46 * s, cy - 92 * s, cx + 46 * s, cy + 92 * s), outline=color, width=int(4 * s))
        line([(cx - 92 * s, cy), (cx + 92 * s, cy)], 4)
        line([(cx - 80 * s, cy - 44 * s), (cx + 80 * s, cy - 44 * s)], 4)
        line([(cx - 80 * s, cy + 44 * s), (cx + 80 * s, cy + 44 * s)], 4)


def render_og_card(slug: str, title: str, section: str, kind: str = "balloon", out_path: Path | None = None):
    h = hashlib.sha256(slug.encode("utf-8")).digest()
    sky_path = SKIES[h[0] % len(SKIES)]
    fx = 0.2 + (h[1] / 255.0) * 0.6
    fy = 0.2 + (h[2] / 255.0) * 0.6

    bg = cover(Image.open(sky_path), W, H, fx=fx, fy=fy)
    bg = ImageEnhance.Brightness(bg).enhance(0.88)
    bg = ImageEnhance.Contrast(bg).enhance(1.06)
    canvas = bg.convert("RGBA")

    # Left readability gradient
    grad = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(grad)
    for x in range(W):
        v = int(215 * (1 - x / W) ** 0.65 + 42)
        gd.line([(x, 0), (x, H)], fill=min(238, v))
    shade = Image.new("RGBA", (W, H), (4, 10, 24, 255))
    canvas = Image.composite(shade, canvas, grad)

    # Bottom gold accent bar
    bar = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(bar).rectangle((0, H - 8, W, H), fill=(212, 168, 74, 255))
    canvas = Image.alpha_composite(canvas, bar)

    draw = ImageDraw.Draw(canvas)
    logo_path = ASSETS / "logo.png"
    if logo_path.exists():
        logo = Image.open(logo_path).convert("RGBA")
        bbox = logo.getbbox()
        if bbox:
            logo = logo.crop(bbox)
        lw = 340
        lh = int(logo.height * lw / logo.width)
        logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
        canvas.alpha_composite(logo, (64, 46))

    # Section pill
    sf = font(22, 650)
    pill_text = section.upper()
    sw = draw.textlength(pill_text, font=sf)
    draw.rounded_rectangle((64, 128, 64 + sw + 34, 168), radius=20, fill=(8, 20, 42, 195), outline=(125, 211, 252, 225), width=2)
    draw.text((81, 136), pill_text, font=sf, fill=(186, 230, 253, 255))

    # Title
    size = 62
    tf = font(size, 760)
    maxw = 735
    lines = wrap(draw, title, tf, maxw, 4)
    while (len(lines) > 3 or any(draw.textlength(x, font=tf) > maxw for x in lines)) and size > 38:
        size -= 3
        tf = font(size, 760)
        lines = wrap(draw, title, tf, maxw, 4)
    y = 198
    for ln in lines:
        draw.text((64, y), ln, font=tf, fill=(248, 250, 252, 255))
        y += int(size * 1.14)

    # Subtle unique deterministic accent line + aerostratospheric.com footer
    accent_colors = [
        (56, 189, 248, 220),
        (52, 211, 153, 220),
        (251, 191, 36, 220),
        (167, 139, 250, 220),
    ]
    ac = accent_colors[h[3] % len(accent_colors)]
    draw.rounded_rectangle((64, 534, 196, 540), radius=3, fill=ac)
    draw.text((64, 556), "aerostratospheric.com", font=font(24, 600), fill=(226, 232, 240, 235))

    # Right-side motif emblem
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse((830, 150, 1140, 460), fill=(6, 16, 36, 95), outline=(186, 230, 253, 135), width=3)
    motif(od, kind, 985, 305, 1.12, (255, 255, 255, 235))
    canvas = Image.alpha_composite(canvas, overlay)

    out_im = canvas.convert("RGB")
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_im.save(out_path, "JPEG", quality=88, optimize=True)
    return out_im


if __name__ == "__main__":
    if len(sys.argv) < 5:
        print("Usage: card.py <slug> <title> <section> <motif> <out.jpg>")
        sys.exit(1)
    render_og_card(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], Path(sys.argv[5]))
