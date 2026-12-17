"""Shared look for the profile SVGs: glyph matching, ASCII lettering, palette, sparkles."""
import colorsys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_SIZE = 10
CHAR_W = FONT_SIZE * 0.602  # Menlo, Consolas and DejaVu Sans Mono all sit near 0.6em
LINE_H = FONT_SIZE * 1.18
SUB_X, SUB_Y = 4, 6  # coverage grid per cell used for shape matching
MONO = "Menlo, Consolas, 'DejaVu Sans Mono', 'Courier New', monospace"
BRAILLE = "'Apple Braille', 'Segoe UI Symbol', 'DejaVu Sans', sans-serif"

EDGE_CHARS = list(" .,'`\"-_:;~ocedbqpPYMmn8VAUJLC()/\\|")
FEATURE_CHARS = list(" .-_~'`^vwuoO0@()=")
STROKE_CHARS = list(" .,-_~'`^vw()/\\")

_glyph_font = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 60)
_name_font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Black.ttf", 200)


def _glyph_pattern(ch):
    img = Image.new("L", (36, 70), 0)
    ImageDraw.Draw(img).text((0, 2), ch, fill=255, font=_glyph_font)
    return np.asarray(img.resize((SUB_X, SUB_Y), Image.BOX), dtype=float) / 255


def _patterns(chars):
    pats = {c: _glyph_pattern(c) for c in chars}
    top = max(p.max() for p in pats.values())
    return {c: np.clip(p / top * 1.6, 0, 1) for c, p in pats.items()}


EDGE_PATS, FEATURE_PATS, STROKE_PATS = _patterns(EDGE_CHARS), _patterns(FEATURE_CHARS), _patterns(STROKE_CHARS)


def best(target, pats):
    return min(pats, key=lambda c: ((pats[c] - target) ** 2).sum())


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def lettering(word, rows_tall):
    """Shape-matched ASCII for one word: [(row, col, char, depth 0..1)], `rows_tall` rows of cap height."""
    box = _name_font.getbbox(word)
    img = Image.new("L", (box[2] - box[0] + 20, box[3] - box[1] + 20), 0)
    ImageDraw.Draw(img).text((10 - box[0], 10 - box[1]), word, fill=255, font=_name_font)
    mask = np.asarray(img) > 128
    ch_h = (box[3] - box[1]) / rows_tall
    ch_w = ch_h * CHAR_W / LINE_H
    rows, cols = int(mask.shape[0] / ch_h) + 1, int(mask.shape[1] / ch_w) + 1
    out = []
    for r in range(rows):
        for c in range(cols):
            block = mask[int(r * ch_h):int((r + 1) * ch_h), int(c * ch_w):int((c + 1) * ch_w)]
            if block.size == 0 or block.mean() < 0.06:
                continue
            cov = np.asarray(Image.fromarray(block.astype(np.uint8) * 255).resize((SUB_X, SUB_Y), Image.BOX), dtype=float) / 255
            # Strokes are only a few characters wide, so mostly-covered cells count as solid.
            ch = "8" if cov.mean() > 0.62 else best(cov, EDGE_PATS)
            if ch != " ":
                out.append((r, c, ch, r / max(rows - 1, 1)))
    return out


def palette(theme):
    if theme == "light":
        return {"top": (0.62, 0.62), "bottom": (0.42, 0.75), "label": "#c2416f", "value": "#7a4b5a", "rule": "#e8a3ba", "spark": "#e0679a"}
    return {"top": (0.86, 0.80), "bottom": (0.66, 0.85), "label": "#ff8fb8", "value": "#f7d6e1", "rule": "#7a3d54", "spark": "#ffc2dc"}


PINK_HUE = 0.957  # hue of the sticker's body pink


def lettering_svg(word, rows_tall, x, y_top, theme):
    """Lettering as SVG text, light pink at the top of each letter to deep pink at the bottom.

    Returns (svg, width, height).
    """
    pal = palette(theme)
    cells = lettering(word, rows_tall)
    rows = {}
    for r, c, ch, depth in cells:
        l = pal["top"][0] + (pal["bottom"][0] - pal["top"][0]) * depth
        sat = pal["top"][1] + (pal["bottom"][1] - pal["top"][1]) * depth
        fill = "#%02x%02x%02x" % tuple(int(v * 255) for v in colorsys.hls_to_rgb(PINK_HUE, l, sat))
        rows.setdefault(r, []).append(f'<tspan x="{x + c * CHAR_W:.2f}" fill="{fill}">{esc(ch)}</tspan>')
    parts = [f'<text y="{y_top + (r + 0.8) * LINE_H:.2f}">{"".join(spans)}</text>' for r, spans in sorted(rows.items())]
    width = (max(c for _, c, _, _ in cells) + 1) * CHAR_W
    height = (max(r for r, *_ in cells) + 1) * LINE_H
    return "\n".join(parts), width, height


def dot_leader(x1, x2, y, color):
    """Dots between a label and its value; real circles, since zero-length dashes don't render everywhere."""
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1"/>' for x in np.arange(x1, x2, 6))
    return f'<g fill="{color}" fill-opacity="0.5">{dots}</g>'


def load_stars(path):
    """The three braille stars from the sparkle sheet, smallest first; split by position because two touch."""
    sheet = open(path).read().split("\n")
    width = max(map(len, sheet))
    sheet = [line.ljust(width) for line in sheet]

    def which(r, c):
        if r <= 4 and c >= 10 or r in (5, 6) and c >= 14:
            return 1  # medium, top right
        if 3 <= r <= 8 and c <= 8:
            return 0  # small, left
        return 2  # big, bottom

    stars = []
    for i in range(3):
        picked = [(r, c) for r in range(len(sheet)) for c in range(width) if sheet[r][c] not in " ⠀" and which(r, c) == i]
        r0, r1 = min(r for r, _ in picked), max(r for r, _ in picked)
        c0, c1 = min(c for _, c in picked), max(c for _, c in picked)
        keep = set(picked)
        stars.append(["".join(sheet[r][c] if (r, c) in keep else " " for c in range(c0, c1 + 1)) for r in range(r0, r1 + 1)])
    return stars


def sparkle_svg(star, cx, cy, size, period, delay, theme):
    """A twinkling braille star centered on (cx, cy); needs the `.twinkle` rules from TWINKLE_CSS."""
    w, h = len(star[0]) * size * 0.6, len(star) * size
    lines = []
    for r, line in enumerate(star):
        spans = "".join(f'<tspan x="{cx - w / 2 + c * size * 0.6:.2f}">{ch}</tspan>' for c, ch in enumerate(line) if ch != " ")
        lines.append(f'<text style="font-family:{BRAILLE};font-size:{size}px" y="{cy - h / 2 + (r + 0.8) * size:.2f}">{spans}</text>')
    return (
        f'<g class="twinkle" fill="{palette(theme)["spark"]}" style="transform-origin:{cx:.1f}px {cy:.1f}px;'
        f'animation-duration:{period}s;animation-delay:{delay}s">\n' + "\n".join(lines) + "\n</g>"
    ), (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


TWINKLE_CSS = """
  g { transform-box: view-box; }
  .twinkle { opacity: 0; animation-name: twinkle; animation-timing-function: ease-in-out; animation-iteration-count: infinite; }
  @keyframes twinkle { 0%, 100% { opacity: 0; transform: scale(0.6) } 50% { opacity: 1; transform: scale(1) } }
  @media (prefers-reduced-motion: reduce) { .twinkle { animation: none; opacity: 1; } }
"""
