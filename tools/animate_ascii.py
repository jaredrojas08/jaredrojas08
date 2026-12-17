"""Animated, shape-matched ASCII axolotl with twinkling braille sparkles, as light and dark SVGs.

Edge cells pick the glyph that best matches the outline in that cell; interior cells are dense
letters. Cells are grouped by body part (gills, tail, eyes) so each part animates on its own.
"""
import colorsys
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

from style import (CHAR_W, FEATURE_PATS, FONT_SIZE, LINE_H, MONO, STROKE_PATS, EDGE_PATS, SUB_X, SUB_Y,
                   TWINKLE_CSS, best, dot_leader, esc, lettering_svg, load_stars, palette, sparkle_svg)

SRC, SPARKLES_TXT, COLS = sys.argv[1], sys.argv[2], int(sys.argv[3])
PAD = 56  # origin offset; the final canvas is cropped to the content
FILL_BY_TONE = "8EMM"  # light to dark interior


rgb = np.asarray(Image.open(SRC).convert("RGB"), dtype=float)
lum = rgb @ [0.299, 0.587, 0.114]
pink = (rgb[..., 0] - rgb[..., 1]) > 25  # leaves out the white sticker border and its gray shadow
closed = ndimage.binary_fill_holes(ndimage.binary_closing(pink, iterations=2))
labels, count = ndimage.label(closed)
sizes = ndimage.sum(closed, labels, range(1, count + 1))
subject = labels == (np.argmax(sizes) + 1)  # the axolotl alone; the sticker's own sparkles get replaced

depth = ndimage.distance_transform_edt(subject)
feature = subject & (lum < 110) & (depth > 7)  # eyes and mouth, kept clear of the dark outline
blobs, blob_count = ndimage.label(feature)
blob_sizes = ndimage.sum(feature, blobs, range(1, blob_count + 1))
eyes = np.isin(blobs, [i + 1 for i, s in enumerate(blob_sizes) if s > 100])
stroke = subject & (lum < 155) & ~feature & (depth > 9)  # mouth, arm, belly and fin lines

H, W = subject.shape
cell_w = W / COLS
cell_h = cell_w * LINE_H / CHAR_W
ROWS = int(H / cell_h)


GILL_L_X, GILL_R_X, TAIL_X = 55, 200, 205  # joints in source pixels
GILL_LIFT, GILL_REACH, TAIL_SWING = 4.0, 2.5, 6.0  # peak movement at the tips, in SVG pixels


def ramp(v):
    return float(np.clip(v, 0, 1))


def smoothstep(a, b, v):
    t = ramp((v - a) / (b - a))
    return t * t * (3 - 2 * t)


def motion(px, py):
    """(gill lift, gill reach, tail swing) for a source-pixel position.

    Every weight is continuous and zero at the joints, so neighboring characters always move
    almost identically and no part of the body can split apart.
    """
    left = ramp((GILL_L_X - px) / 40)
    lower = smoothstep(118, 150, py)  # below this band the right side is tail, above it gills
    right = ramp((px - GILL_R_X) / 45) * (1 - lower)
    tail = ramp((px - TAIL_X) / 95) * lower
    lift = GILL_LIFT * (left - right)
    reach = GILL_REACH * (right - left)
    return lift, reach, TAIL_SWING * tail


def coverage(mask, y0, x0):
    block = mask[int(y0):int(y0 + cell_h), int(x0):int(x0 + cell_w)].astype(np.uint8) * 255
    return np.asarray(Image.fromarray(block).resize((SUB_X, SUB_Y), Image.BOX), dtype=float) / 255


cells = []  # (row, col, char, color, kind, part)
for row in range(ROWS):
    for col in range(COLS):
        y0, x0 = row * cell_h, col * cell_w
        ys, xs = slice(int(y0), int(y0 + cell_h)), slice(int(x0), int(x0 + cell_w))
        cov = coverage(subject, y0, x0)
        if cov.mean() < 0.06:
            continue
        part = "eye" if eyes[ys, xs].mean() > 0.05 else "body"
        feat = feature[ys, xs]
        if feat.mean() > 0.10:
            ch = best(coverage(feature, y0, x0), FEATURE_PATS)
            cells.append((row, col, ch if ch != " " else ".", rgb[ys, xs][feat].mean(axis=0), "feature", part))
            continue
        strk = stroke[ys, xs]
        if strk.mean() > 0.15:
            ch = best(coverage(stroke, y0, x0), STROKE_PATS)
            cells.append((row, col, ch if ch != " " else ".", rgb[ys, xs][strk].mean(axis=0), "feature", part))
            continue
        color = rgb[ys, xs][subject[ys, xs]].mean(axis=0)
        if cov.min() > 0.85:
            ch = FILL_BY_TONE[min(3, int(np.clip((235 - color @ [0.299, 0.587, 0.114]) / 110, 0, 1) * 4))]
        else:
            ch = best(cov, EDGE_PATS)
        if ch != " ":
            cells.append((row, col, ch, color, "fill", part))

top = min(c[0] for c in cells)
left = min(c[1] for c in cells)
art_w = (max(c[1] for c in cells) - left + 1) * CHAR_W
art_h = (max(c[0] for c in cells) - top + 1) * LINE_H


def to_svg(px, py):
    """Source-pixel position to SVG coordinates."""
    return PAD + (px / cell_w - left) * CHAR_W, PAD + (py / cell_h - top) * LINE_H


def shade(color, kind, theme):
    h, l, s = colorsys.rgb_to_hls(*(np.asarray(color) / 255))
    if kind == "feature":
        l = 0.28 if theme == "light" else 0.30
    else:
        # Spread the source lightness (pale body to dark outline) over a range that reads on this theme.
        t = np.clip((l - 0.45) / (0.92 - 0.45), 0, 1) ** 2
        lo, hi = (0.38, 0.72) if theme == "light" else (0.50, 0.88)
        l = lo + t * (hi - lo)
        s = min(1.0, s * 1.15)
    return "#%02x%02x%02x" % tuple(int(v * 255) for v in colorsys.hls_to_rgb(h, l, s))


body_color = rgb[subject & (lum > 190)].mean(axis=0)


def quantize(v):
    return round(v * 4) / 4


def cell_motion(row, col):
    return tuple(quantize(m) for m in motion((col + 0.5) * cell_w, (row + 0.5) * cell_h))


def span(col, ch, fill):
    return f'<tspan x="{PAD + (col - left) * CHAR_W:.2f}" fill="{fill}">{esc(ch)}</tspan>'


def row_y(row):
    return PAD + (row - top + 0.8) * LINE_H


def moving_text(items, theme):
    """One <text> per run of same-motion cells in a row, carrying its motion as CSS variables."""
    out = []
    for row in sorted({c[0] for c in items}):
        runs = []
        for _, col, ch, color, kind, _ in sorted((c for c in items if c[0] == row), key=lambda c: c[1]):
            m = cell_motion(row, col)
            if not runs or runs[-1][0] != m:
                runs.append((m, []))
            runs[-1][1].append(span(col, ch, shade(color, kind, theme)))
        for (lift, reach, swing), spans in runs:
            if lift == reach == swing == 0:
                out.append(f'<text y="{row_y(row):.2f}">{"".join(spans)}</text>')
            else:
                out.append(
                    f'<text class="m" style="--g:{lift}px;--gx:{reach}px;--t:{swing}px" y="{row_y(row):.2f}">{"".join(spans)}</text>'
                )
    return "\n".join(out)


def eye_layers(theme):
    eye_cells = [c for c in cells if c[5] == "eye"]
    lid = shade(body_color, "fill", theme)
    rows = sorted({c[0] for c in eye_cells})
    opened = "\n".join(
        f'<text y="{row_y(r):.2f}">{"".join(span(c[1], c[2], shade(c[3], c[4], theme)) for c in eye_cells if c[0] == r)}</text>'
        for r in rows
    )
    # Closed: the eye cells refilled with plain body pink, so the blink reads as skin, not a hole.
    shut = "\n".join(
        f'<text y="{row_y(r):.2f}">{"".join(span(c[1], "8", lid) for c in eye_cells if c[0] == r)}</text>' for r in rows
    )
    return f'<g class="eyeOpen">\n{opened}\n</g>\n<g class="eyeShut">\n{shut}\n</g>'


stars = load_stars(SPARKLES_TXT)
SPARK_SIZE = 9
# (star index, center in source pixels, twinkle period, delay)
SPARKLE_SPOTS = [(2, (62, 214), 3.2, 0.0), (1, (172, 22), 2.6, 1.1), (0, (282, 52), 2.2, 0.5)]

# Text panel to the right of the axolotl.
NAME_LINES = ["JARED", "ROJAS"]
NAME_ROWS = 11  # cap height of each name line, in character rows
INFO = [
    ("game programmer", "Cornell CS + Game Design '28"),
    ("now", "The Veil Sur @ DGA Studios"),
    ("before", "Beastwoe Games, Nexus Rush"),
    ("stack", "Unity, C#, TypeScript, React, Python"),
]
INFO_SIZE = 20
INFO_STEP = INFO_SIZE * 1.75
GAP = 40
PANEL_X = PAD + art_w + GAP


def panel_svg(theme):
    """Name lettering over the info lines, vertically centered on the art. Returns (svg, right edge, bottom)."""
    pal = palette(theme)
    probe = [lettering_svg(w, NAME_ROWS, PANEL_X, 0, theme) for w in NAME_LINES]
    name_h = sum(h + LINE_H for _, _, h in probe)
    total_h = name_h + 18 + 26 + len(INFO) * INFO_STEP
    y = PAD + (art_h - total_h) / 2
    parts = []
    for word in NAME_LINES:
        text, _, h = lettering_svg(word, NAME_ROWS, PANEL_X, y, theme)
        parts.append(text)
        y += h + LINE_H
    right = PANEL_X + max(w for _, w, _ in probe)
    y += 18
    parts.append(f'<line x1="{PANEL_X:.1f}" y1="{y:.1f}" x2="{right:.1f}" y2="{y:.1f}" stroke="{pal["rule"]}" stroke-dasharray="2 4"/>')
    char_w = INFO_SIZE * 0.602
    for i, (key, value) in enumerate(INFO):
        row_y_ = y + 26 + i * INFO_STEP
        # Labels hug the left edge; values line up with the right edge of the name above.
        parts.append(f'<text class="info" x="{PANEL_X:.1f}" y="{row_y_:.1f}" fill="{pal["label"]}" font-weight="bold">{esc(key)}</text>')
        parts.append(f'<text class="info" x="{right:.1f}" y="{row_y_:.1f}" fill="{pal["value"]}" text-anchor="end">{esc(value)}</text>')
        # The gap leaves room for fonts slightly wider than Menlo.
        parts.append(dot_leader(PANEL_X + len(key) * char_w + 10, right - len(value) * char_w - 10, row_y_ - INFO_SIZE * 0.3, pal["value"]))
    return "\n".join(parts), right, y + 26 + len(INFO) * INFO_STEP


def svg(theme):
    sparkles = [sparkle_svg(stars[i], *to_svg(*c), SPARK_SIZE, p, d, theme) for i, c, p, d in SPARKLE_SPOTS]
    panel, right, bottom = panel_svg(theme)
    # Crop to the content, leaving room for the float and the gill and tail motion.
    boxes = [(PAD - 8, PAD - 12, PAD + art_w + 8, PAD + art_h + 8), (PANEL_X, PAD, right, bottom)] + [b for _, b in sparkles]
    x0, y0 = min(b[0] for b in boxes) - 6, min(b[1] for b in boxes) - 6
    x1, y1 = max(b[2] for b in boxes) + 14, max(b[3] for b in boxes) + 6
    w, h = x1 - x0, y1 - y0
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}" role="img" aria-label="Jared Rojas, game programmer, Cornell CS and Game Design 2028. Animated ASCII art of a pink axolotl with twinkling sparkles.">
<style>
  text {{ font-family: {MONO}; font-size: {FONT_SIZE}px; white-space: pre; }}
  text.info {{ font-size: {INFO_SIZE}px; }}
  .float {{ animation: float 3.6s ease-in-out infinite; }}
  .m {{ animation: wiggle 2.4s ease-in-out infinite; }}
  .eyeShut {{ opacity: 0; animation: shut 4.5s ease-in-out infinite; }}
  .eyeOpen {{ animation: open 4.5s ease-in-out infinite; }}
  @keyframes float {{ 0%, 100% {{ transform: translateY(0) }} 50% {{ transform: translateY(-6px) }} }}
  @keyframes wiggle {{
    0%, 100% {{ transform: translate(0px, var(--t)) }}
    25% {{ transform: translate(var(--gx), var(--g)) }}
    50% {{ transform: translate(0px, calc(var(--t) * -1)) }}
    75% {{ transform: translate(0px, calc(var(--g) * -1)) }}
  }}
  /* About 0.15s to close, a short hold, then 0.15s to open. */
  @keyframes open {{ 0%, 89%, 100% {{ opacity: 1 }} 92.5%, 95% {{ opacity: 0 }} }}
  @keyframes shut {{ 0%, 89%, 100% {{ opacity: 0 }} 92.5%, 95% {{ opacity: 1 }} }}
  @media (prefers-reduced-motion: reduce) {{
    .float, .m, .eyeOpen, .eyeShut {{ animation: none; }}
  }}
{TWINKLE_CSS}
</style>
{chr(10).join(s for s, _ in sparkles)}
{panel}
<g class="float">
{moving_text([c for c in cells if c[5] == "body"], theme)}
{eye_layers(theme)}
</g>
</svg>
'''


for theme in ("light", "dark"):
    with open(f"axolotl-{theme}.svg", "w") as f:
        f.write(svg(theme))
print(sum(1 for c in cells if c[5] == "eye"), "eye cells", len({cell_motion(c[0], c[1]) for c in cells}), "motion steps")
