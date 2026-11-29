"""
CVora brand asset builder - single source of truth for the approved "Thread" mark.

Every asset (SVG masters, PNG icons, Windows .ico, tray icons, browser-extension
icons, colour tokens) is generated from the constants below. To modify the mark,
change a constant and re-run:

    python brand/build_brand.py

Requires only Pillow.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
OUT_SVG = ROOT / "svg"
OUT_PNG = ROOT / "png"
OUT_ICO = ROOT / "ico"
OUT_TOK = ROOT / "tokens"

# --------------------------------------------------------------------------
# Colour system
# --------------------------------------------------------------------------
COLORS = {
    # Neutrals (dark UI is the primary product surface)
    "charcoal-950": "#111115",
    "charcoal-900": "#18181D",  # brand base / app background / icon tile
    "charcoal-800": "#212129",  # raised surface
    "charcoal-700": "#2C2C36",  # hover / active surface
    "charcoal-600": "#3A3A46",  # border
    "gray-400": "#8E8D99",      # muted text on dark
    "gray-300": "#B4B3BE",      # secondary text on dark
    "soft-white": "#F4F3EF",    # primary text on dark / light surface
    "paper": "#FBFAF7",         # light surface (PDF preview chrome, light mode)
    # Brand accent
    "violet-200": "#CFC8FB",
    "violet-400": "#8B7CF7",    # accent on dark (the tick)
    "violet-600": "#5A49D6",    # accent on light (text-safe)
    "violet-700": "#4636B8",
    # Supporting accent: success / ready
    "mint-400": "#7EE8C8",
    "mint-700": "#13785C",
    # Semantic
    "amber-400": "#F2C46D",
    "amber-700": "#8A5A00",
    "coral-400": "#F2727F",
    "coral-700": "#B4232F",
}

SEMANTIC = {
    "dark": {
        "bg": "charcoal-900", "surface": "charcoal-800", "surface-hover": "charcoal-700",
        "border": "charcoal-600", "text": "soft-white", "text-secondary": "gray-300",
        "text-muted": "gray-400", "accent": "violet-400", "on-accent": "charcoal-900", "accent-strong": "violet-200",
        "success": "mint-400", "warning": "amber-400", "danger": "coral-400",
    },
    "light": {
        "bg": "paper", "surface": "soft-white", "surface-hover": "#ECEBE6",
        "border": "#DEDCD5", "text": "charcoal-900", "text-secondary": "#55545F",
        "text-muted": "#6A6974", "accent": "violet-600", "on-accent": "soft-white", "accent-strong": "violet-700",
        "success": "mint-700", "warning": "amber-700", "danger": "coral-700",
    },
}


def col(name: str) -> str:
    return COLORS.get(name, name)


# --------------------------------------------------------------------------
# Mark geometry (100 x 100 unit box). Approved concept: "Thread" -
# one continuous gesture, a C that turns into an upward tick / V.
# --------------------------------------------------------------------------
ARC_CX, ARC_CY, ARC_R = 45.5, 50.5, 21.0
ARC_START_DEG = -62.0      # top-right terminal
ARC_END_DEG = 68.0         # bottom-right terminal, reached by sweeping through the left
TICK_DIR = (0.464, -0.886)  # unit vector of the upward stroke
TICK_LEN = 47.0
STROKE = 8.0               # standard weight
STROKE_SMALL = 10.5        # optical weight for <= 24 px renders


def arc_points(n: int = 160) -> list[tuple[float, float]]:
    """Points along the C, from the top terminal counter-clockwise (via the left)."""
    a0 = math.radians(ARC_START_DEG)
    a1 = math.radians(ARC_END_DEG) - 2 * math.pi  # go the long way round, through 180deg
    pts = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        pts.append((ARC_CX + ARC_R * math.cos(a), ARC_CY + ARC_R * math.sin(a)))
    return pts


def arc_end() -> tuple[float, float]:
    a = math.radians(ARC_END_DEG)
    return (ARC_CX + ARC_R * math.cos(a), ARC_CY + ARC_R * math.sin(a))


def tick_points() -> list[tuple[float, float]]:
    x0, y0 = arc_end()
    return [(x0, y0), (x0 + TICK_DIR[0] * TICK_LEN, y0 + TICK_DIR[1] * TICK_LEN)]


APP_INK = 0.62        # mark ink as fraction of app-icon tile (>= 32 px)
APP_INK_SMALL = 0.74  # tighter for 16-24 px tiles
TRAY_INK = 0.94       # transparent tray glyph


def ink_bbox(stroke: float) -> tuple[float, float, float, float]:
    """Drawn bounds of the mark in 100-unit space, including round caps."""
    pts = arc_points() + tick_points()
    h = stroke / 2
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs) - h, min(ys) - h, max(xs) + h, max(ys) + h


def fit_transform(box: float, fill: float, stroke: float) -> tuple[float, float, float]:
    """Scale + offset that centres the mark's ink in a `box`-sized square at `fill`."""
    x0, y0, x1, y1 = ink_bbox(stroke)
    k = box * fill / max(x1 - x0, y1 - y0)
    ox = box / 2 - k * (x0 + x1) / 2
    oy = box / 2 - k * (y0 + y1) / 2
    return k, ox, oy


def f(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def mark_svg_paths(c_color: str, tick_color: str, stroke: float = STROKE) -> str:
    sx, sy = arc_points(2)[0]
    ex, ey = arc_end()
    tx, ty = tick_points()[1]
    # 230deg sweep -> large-arc=1, counter-clockwise on screen -> sweep=0
    c_path = f"M{f(sx)} {f(sy)}A{f(ARC_R)} {f(ARC_R)} 0 1 0 {f(ex)} {f(ey)}"
    t_path = f"M{f(ex)} {f(ey)}L{f(tx)} {f(ty)}"
    common = f'fill="none" stroke-width="{f(stroke)}" stroke-linecap="round" stroke-linejoin="round"'
    return (f'<path d="{c_path}" stroke="{c_color}" {common}/>'
            f'<path d="{t_path}" stroke="{tick_color}" {common}/>')


# --------------------------------------------------------------------------
# Wordmark geometry - custom monoline letters in the same stroke language.
# Cap height 70 (centrelines 4.5..65.5), x-height ~48, stroke 9.
# Each glyph is a list of strokes: ("arc", cx, cy, r, a0, a1) or ("line", pts).
# --------------------------------------------------------------------------
WM_STROKE = 9.0
WM_H = 70.0


def wordmark_glyphs() -> tuple[list[list[tuple]], float]:
    s = WM_STROKE / 2
    top, base = s, WM_H - s                 # cap centrelines
    xr = 22.0                               # bowl radius for o / r / a
    xcy = base - xr                         # bowl centre y
    xtop = xcy - xr
    glyphs = []
    x = s
    # C - open on the right, gap matches the mark's C
    r = (base - top) / 2
    cx = x + r
    glyphs.append([("arc", cx, WM_H / 2, r, -50, -310)])
    x = cx + r * math.cos(math.radians(50)) + 14
    # V
    glyphs.append([("line", [(x, top), (x + 26, base), (x + 52, top)])])
    x += 52 + 15
    # o
    glyphs.append([("arc", x + xr, xcy, xr, 0, -360)])
    x += 2 * xr + 15
    # r - stem + quarter-circle shoulder
    glyphs.append([("line", [(x, xtop), (x, base)]),
                   ("arc", x + xr, xcy, xr, 180, 270)])
    x += xr + 15
    # a - single storey: bowl + stem
    glyphs.append([("arc", x + xr, xcy, xr, 0, -360),
                   ("line", [(x + 2 * xr, xtop), (x + 2 * xr, base)])])
    x += 2 * xr
    return glyphs, x + s


def stroke_to_svg(st: tuple) -> str:
    if st[0] == "line":
        pts = st[1]
        return "M" + "L".join(f"{f(px)} {f(py)}" for px, py in pts)
    _, cx, cy, r, a0, a1 = st
    if abs(a1 - a0) >= 360:
        return (f"M{f(cx + r)} {f(cy)}A{f(r)} {f(r)} 0 1 0 {f(cx - r)} {f(cy)}"
                f"A{f(r)} {f(r)} 0 1 0 {f(cx + r)} {f(cy)}")
    p0 = (cx + r * math.cos(math.radians(a0)), cy + r * math.sin(math.radians(a0)))
    p1 = (cx + r * math.cos(math.radians(a1)), cy + r * math.sin(math.radians(a1)))
    large = 1 if abs(a1 - a0) > 180 else 0
    sweep = 1 if a1 > a0 else 0
    return f"M{f(p0[0])} {f(p0[1])}A{f(r)} {f(r)} 0 {large} {sweep} {f(p1[0])} {f(p1[1])}"


def wordmark_svg_group(color_cv: str, color_ora: str) -> tuple[str, float]:
    glyphs, width = wordmark_glyphs()
    common = f'fill="none" stroke-width="{f(WM_STROKE)}" stroke-linecap="round" stroke-linejoin="round"'
    parts = []
    for i, g in enumerate(glyphs):
        c = color_cv if i < 2 else color_ora
        d = "".join(stroke_to_svg(st) for st in g)
        parts.append(f'<path d="{d}" stroke="{c}" {common}/>')
    return "".join(parts), width


# --------------------------------------------------------------------------
# SVG writers
# --------------------------------------------------------------------------
def svg_doc(w: float, h: float, body: str, title: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {f(w)} {f(h)}" '
            f'width="{f(w)}" height="{f(h)}" role="img" aria-label="{title}">'
            f'<title>{title}</title>{body}</svg>\n')


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_svgs() -> None:
    W = COLORS
    variants = {
        "cvora-mark-on-dark": (W["soft-white"], W["violet-400"], STROKE),
        "cvora-mark-on-light": (W["charcoal-900"], W["violet-600"], STROKE),
        "cvora-mark-mono-white": (W["soft-white"], W["soft-white"], STROKE),
        "cvora-mark-mono-black": (W["charcoal-900"], W["charcoal-900"], STROKE),
        "cvora-mark-small-on-dark": (W["soft-white"], W["violet-400"], STROKE_SMALL),
        "cvora-mark-small-on-light": (W["charcoal-900"], W["violet-600"], STROKE_SMALL),
    }
    for name, (c, t, sw) in variants.items():
        write(OUT_SVG / f"{name}.svg", svg_doc(100, 100, mark_svg_paths(c, t, sw), "CVora"))

    # App icon tile (Windows 11 style rounded square)
    k, ox, oy = fit_transform(100, APP_INK, STROKE)
    tile = (f'<rect width="100" height="100" rx="23" fill="{W["charcoal-900"]}"/>'
            f'<g transform="translate({f(ox)} {f(oy)}) scale({k:.4f})">'
            f'{mark_svg_paths(W["soft-white"], W["violet-400"])}</g>')
    write(OUT_SVG / "cvora-app-icon.svg", svg_doc(100, 100, tile, "CVora"))

    # Wordmarks
    for name, (cv, ora) in {
        "cvora-wordmark-on-dark": (W["soft-white"], W["soft-white"]),
        "cvora-wordmark-on-light": (W["charcoal-900"], W["charcoal-900"]),
    }.items():
        g, w = wordmark_svg_group(cv, ora)
        write(OUT_SVG / f"{name}.svg", svg_doc(w, WM_H, g, "CVora"))

    # Horizontal lockups: mark scaled so its ink is ~1.15x cap height, centred on cap centre
    scale = 1.5
    mark_box = 100 * scale
    gap = 18
    for name, (c, t) in {
        "cvora-lockup-on-dark": (W["soft-white"], W["violet-400"]),
        "cvora-lockup-on-light": (W["charcoal-900"], W["violet-600"]),
    }.items():
        g, w = wordmark_svg_group(c, c)
        y_mark = WM_H / 2 - mark_box / 2
        ink_left = (ARC_CX - ARC_R - STROKE / 2) * scale  # trim the mark's empty left margin
        ink_right = (tick_points()[1][0] + STROKE / 2) * scale
        x_word = ink_right - ink_left + gap
        total_w = x_word + w
        top_pad = -y_mark
        body = (f'<g transform="translate({f(-ink_left)} {f(y_mark + top_pad)}) scale({scale})">'
                f'{mark_svg_paths(c, t)}</g>'
                f'<g transform="translate({f(x_word)} {f(top_pad)})">{g}</g>')
        write(OUT_SVG / f"{name}.svg", svg_doc(total_w, mark_box, body, "CVora"))


# --------------------------------------------------------------------------
# Raster renderer (supersampled, round caps) - avoids Pillow's ragged thick arcs
# --------------------------------------------------------------------------
SS = 8


def hex_rgba(h: str, a: int = 255) -> tuple[int, int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def draw_polyline(d: ImageDraw.ImageDraw, pts, width: float, color, k: float, ox: float, oy: float):
    P = [(ox + x * k, oy + y * k) for x, y in pts]
    w = width * k
    # Stamp discs along densely sampled segments -> perfect round caps and joins
    step = max(w / 6, 0.5)
    r = w / 2
    for (x0, y0), (x1, y1) in zip(P, P[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            y = y0 + (y1 - y0) * i / n
            d.ellipse((x - r, y - r, x + r, y + r), fill=color)


def render_mark(size: int, c_color: str, tick_color: str, *, tile: str | None = None,
                fill: float = 0.9, stroke: float | None = None) -> Image.Image:
    """Render the mark to an RGBA image of `size` px. `fill` = fraction of the image
    the mark's *ink* (largest dimension) occupies, centred on its ink bounds."""
    S = size * SS
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if tile:
        d.rounded_rectangle((0, 0, S - 1, S - 1), radius=S * 0.23, fill=hex_rgba(tile))
    if stroke is None:
        stroke = STROKE_SMALL if size <= 24 else STROKE
    k, ox, oy = fit_transform(S, fill, stroke)
    draw_polyline(d, arc_points(), stroke, hex_rgba(c_color), k, ox, oy)
    draw_polyline(d, tick_points(), stroke, hex_rgba(tick_color), k, ox, oy)
    return img.resize((size, size), Image.LANCZOS)


APP_SIZES = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256, 512]
EXT_SIZES = [16, 32, 48, 128]
TRAY_SIZES = [16, 20, 24, 32]


def build_pngs() -> dict[int, Image.Image]:
    W = COLORS
    app = {}
    for s in APP_SIZES:
        # small tiles get less padding so the glyph keeps enough pixels
        fill = APP_INK_SMALL if s <= 24 else APP_INK
        im = render_mark(s, W["soft-white"], W["violet-400"], tile=W["charcoal-900"], fill=fill)
        p = OUT_PNG / "app" / f"cvora-app-{s}.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        im.save(p)
        app[s] = im
    for s in EXT_SIZES:
        p = OUT_PNG / "extension" / f"icon-{s}.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        app[s].save(p)
    # Tray: transparent glyph, one variant per Windows taskbar theme
    for s in TRAY_SIZES:
        for theme, (c, t) in {"dark-taskbar": (W["soft-white"], W["violet-400"]),
                              "light-taskbar": (W["charcoal-900"], W["violet-600"])}.items():
            p = OUT_PNG / "tray" / f"tray-{theme}-{s}.png"
            p.parent.mkdir(parents=True, exist_ok=True)
            render_mark(s, c, t, fill=TRAY_INK).save(p)
    # Orb glyph (transparent, high-res, for the desktop orb window)
    for s in (64, 128):
        p = OUT_PNG / "orb" / f"orb-glyph-{s}.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        render_mark(s, W["soft-white"], W["violet-400"], fill=0.94).save(p)
    return app


def build_ico(app: dict[int, Image.Image]) -> None:
    OUT_ICO.mkdir(parents=True, exist_ok=True)
    ico_sizes = [16, 20, 24, 32, 40, 48, 64, 256]
    frames = [app[s] for s in ico_sizes]
    # Save the largest frame with the others appended so each size is our own render
    frames[-1].save(OUT_ICO / "cvora.ico", format="ICO",
                    sizes=[(s, s) for s in ico_sizes], append_images=frames[:-1])
    for theme in ("dark-taskbar", "light-taskbar"):
        fr = [Image.open(OUT_PNG / "tray" / f"tray-{theme}-{s}.png") for s in TRAY_SIZES]
        fr[-1].save(OUT_ICO / f"cvora-tray-{theme}.ico", format="ICO",
                    sizes=[(s, s) for s in TRAY_SIZES], append_images=fr[:-1])


# --------------------------------------------------------------------------
# Tokens + contrast report
# --------------------------------------------------------------------------
def luminance(h: str) -> float:
    r, g, b, _ = hex_rgba(h)
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def build_tokens() -> list[str]:
    OUT_TOK.mkdir(parents=True, exist_ok=True)
    resolved = {m: {k: col(v) for k, v in roles.items()} for m, roles in SEMANTIC.items()}
    tokens = {"palette": COLORS, "semantic": resolved,
              "typography": {"ui": "Inter (bundled locally)",
                             "ui-arabic": "IBM Plex Sans Arabic (bundled locally, future)",
                             "mono": "JetBrains Mono (bundled locally)",
                             "wordmark": "custom monoline outlines - never typeset"},
              "radius": {"sm": 6, "md": 8, "lg": 12, "xl": 16, "icon-tile": "23%"},
              "mark": {"stroke": STROKE, "stroke-small": STROKE_SMALL,
                       "min-size-px": 16, "clear-space": "0.25 x mark width on all sides"}}
    write(OUT_TOK / "tokens.json", json.dumps(tokens, indent=2) + "\n")

    lines = [":root {"]
    for k, v in COLORS.items():
        lines.append(f"  --cv-{k}: {v};")
    lines.append("}")
    for mode, roles in resolved.items():
        sel = ":root, [data-theme=\"dark\"]" if mode == "dark" else "[data-theme=\"light\"]"
        lines.append(f"{sel} {{")
        for k, v in roles.items():
            lines.append(f"  --cv-{k}: {v};")
        lines.append("}")
    write(OUT_TOK / "tokens.css", "\n".join(lines) + "\n")

    report = []
    for mode, roles in resolved.items():
        for role in ("text", "text-secondary", "text-muted", "accent", "success", "warning", "danger"):
            for bg in ("bg", "surface"):
                cr = contrast(roles[role], roles[bg])
                report.append(f"{mode:5} {role:15} on {bg:8} {cr:5.2f}:1 {'AA' if cr >= 4.5 else ('AA-large' if cr >= 3 else 'FAIL')}")
        cr = contrast(roles["on-accent"], roles["accent"])
        report.append(f"{mode:5} {'on-accent':15} on accent  {cr:5.2f}:1 {'AA' if cr >= 4.5 else 'FAIL'}")
    write(OUT_TOK / "contrast-report.txt", "\n".join(report) + "\n")
    return report


if __name__ == "__main__":
    build_svgs()
    app = build_pngs()
    build_ico(app)
    for line in build_tokens():
        print(line)
    print("done")
