"""Profile README sections in the banner's style: ASCII headers, dot-leader rows, link pills.

Writes light and dark SVGs into OUT_DIR/assets and the README that stitches them together.
Every linked item is its own image so it stays clickable.
"""
import sys
import textwrap
from pathlib import Path

from style import MONO, TWINKLE_CSS, dot_leader, esc, lettering_svg, load_stars, palette, sparkle_svg

OUT_DIR = Path(sys.argv[1])
STARS = load_stars(sys.argv[2])
W = 830  # GitHub's README column, so these render at 1:1
ROW_SIZE = 16
DESC_SIZE = 14
CHAR = 0.602  # monospace advance, in ems

SECTIONS = [
    ("RIGHT NOW", [
        ("building", "The Veil Sur @ DGA Studios",
         "Stealth mystery: photograph evidence inside a surveillance lab. Unity 6, URP, team of 30+.",
         "https://github.com/cornelldga/Veil-Sur"),
        ("treasurer", "Cornell DGA", "Budget and funding for Cornell's game design and development club.", None),
        ("looking for", "Summer 2027 internships", "Game programming roles, gameplay and UI.", None),
    ]),
    ("PROJECTS", [
        ("Cumulo Climb", "Unity, C#",
         "Pixel-art platformer built with DGA's summer team: climb through the clouds. Play it in the browser.",
         "https://dgacornell.itch.io/cumulo-climb"),
        ("BearPlan", "TypeScript",
         "Cornell degree planner: drag courses onto your major's checklist and see what's left.",
         "https://github.com/jaredrojas08/bearplan"),
        ("GreenPlate", "React, Cloudflare Workers, Firebase",
         "Recipe finder that scores dishes on sustainability.",
         "https://jaredrojas08.github.io/greenplate/"),
        ("Internship Tracker", "Python",
         "Pulls new internship postings daily, filters them, and logs the matches to a sheet.",
         "https://github.com/jaredrojas08/internship-tracker"),
    ]),
    ("OFF THE CLOCK", [
        ("likes", "Smash Ultimate, volleyball", "And keeping axolotls alive.", None),
    ]),
]
LINKS = [
    ("portfolio", "https://www.jaredrojas.com/"),
    ("linkedin", "https://www.linkedin.com/in/jared-rojas-179991292"),
    ("email", "mailto:jaredmrojas@gmail.com"),
]


def slug(text):
    return "".join(ch if ch.isalnum() else "-" for ch in text.lower()).strip("-")


def wrap_svg(body, width, height, label, css=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" '
        f'viewBox="0 0 {width:.0f} {height:.0f}" role="img" aria-label="{esc(label)}">\n'
        f"<style>text {{ font-family: {MONO}; white-space: pre; }}{css}</style>\n{body}\n</svg>\n"
    )


HEADER_ROWS, HEADER_SCALE = 9, 0.42  # drawn finer, then shrunk, to match the banner name's look


def header(title, theme, index):
    text, width, height = lettering_svg(title, HEADER_ROWS, 0, 8, theme)
    text = f'<g transform="scale({HEADER_SCALE})">{text}</g>'
    width, height = width * HEADER_SCALE, height * HEADER_SCALE + 8
    star, _ = sparkle_svg(STARS[0], width + 30, height / 2 + 4, 7, 2.4, index * 0.7, theme)
    rule_y = height + 16
    rule = f'<line x1="0" y1="{rule_y:.1f}" x2="{W}" y2="{rule_y:.1f}" stroke="{palette(theme)["rule"]}" stroke-dasharray="2 4"/>'
    return wrap_svg(f"{text}\n{star}\n{rule}", W, rule_y + 4, title.title(), TWINKLE_CSS)


def row(label, value, desc, linked, theme):
    pal = palette(theme)
    shown = label + (" ↗" if linked else "")
    y = ROW_SIZE + 4
    parts = [
        f'<text x="0" y="{y}" font-size="{ROW_SIZE}" font-weight="bold" fill="{pal["label"]}">{esc(shown)}</text>',
        f'<text x="{W}" y="{y}" font-size="{ROW_SIZE}" fill="{pal["value"]}" text-anchor="end">{esc(value)}</text>',
        dot_leader(len(shown) * ROW_SIZE * CHAR + 12, W - len(value) * ROW_SIZE * CHAR - 12, y - ROW_SIZE * 0.3, pal["value"]),
    ]
    for line in textwrap.wrap(desc, int(W / (DESC_SIZE * CHAR)) - 2):
        y += DESC_SIZE * 1.5
        parts.append(f'<text x="0" y="{y:.1f}" font-size="{DESC_SIZE}" fill="{pal["value"]}" fill-opacity="0.75">{esc(line)}</text>')
    return wrap_svg("\n".join(parts), W, y + 12, f"{label}: {value}. {desc}")


def pill(text, theme):
    pal = palette(theme)
    shown = f"{text} ↗"
    width = len(shown) * ROW_SIZE * CHAR + 32
    body = (
        f'<rect x="1" y="1" width="{width - 2:.1f}" height="34" rx="17" fill="none" stroke="{pal["label"]}" stroke-width="1.5"/>'
        f'<text x="{width / 2:.1f}" y="23" font-size="{ROW_SIZE}" font-weight="bold" fill="{pal["label"]}" text-anchor="middle">{esc(shown)}</text>'
    )
    return wrap_svg(body, width, 36, text)


def picture(name, alt, full_width=True):
    size = ' width="100%"' if full_width else ""
    return (
        f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">'
        f'<img src="assets/{name}-light.svg" alt="{esc(alt)}"{size}></picture>'
    )


def write(name, make):
    for theme in ("light", "dark"):
        (OUT_DIR / "assets" / f"{name}-{theme}.svg").write_text(make(theme))


(OUT_DIR / "assets").mkdir(exist_ok=True)
readme = [
    '<p align="center">',
    '  <picture>',
    '    <source media="(prefers-color-scheme: dark)" srcset="axolotl-dark.svg">',
    '    <img src="axolotl-light.svg" alt="Jared Rojas, game programmer, Cornell CS and Game Design 2028. '
    'Animated ASCII art of a pink axolotl with twinkling sparkles." width="100%">',
    '  </picture>',
    '</p>',
    '',
    '<p align="center">',
]
for text, url in LINKS:
    write(f"link-{text}", lambda t, text=text: pill(text, t))
    readme.append(f'  <a href="{url}">{picture(f"link-{text}", text, full_width=False)}</a>')
readme += ["</p>", ""]

for i, (title, rows) in enumerate(SECTIONS):
    write(f"header-{slug(title)}", lambda t, title=title, i=i: header(title, t, i))
    readme += [picture(f"header-{slug(title)}", title.title()), ""]
    for label, value, desc, url in rows:
        name = f"row-{slug(label)}"
        write(name, lambda t, a=(label, value, desc, url): row(a[0], a[1], a[2], a[3] is not None, t))
        image = picture(name, f"{label}: {value}. {desc}")
        readme += [f'<a href="{url}">{image}</a>' if url else image, ""]

(OUT_DIR / "README.md").write_text("\n".join(readme).rstrip() + "\n")
print(f"{len(list((OUT_DIR / 'assets').glob('*.svg')))} svgs")
