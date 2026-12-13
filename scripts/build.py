#!/usr/bin/env python3
"""Builds the SVGs in assets/ used by the profile README.

GitHub serves README images with a CSP that blocks web fonts, so all text is
shaped with HarfBuzz and written out as vector outlines. Each asset is emitted
in a dark and a light variant, using the palette from kartikgoyal.org.

    pip install uharfbuzz fonttools
    python scripts/build.py

Edit the content tables at the bottom of the file, rerun, commit assets/.
"""
import random
import urllib.request
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
FONTS = Path(__file__).resolve().parent / ".fonts"
GF = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
FONT_URLS = {
    "bricolage.ttf": GF + "bricolagegrotesque/BricolageGrotesque%5Bopsz,wdth,wght%5D.ttf",
    "plexsans.ttf": GF + "ibmplexsans/IBMPlexSans%5Bwdth,wght%5D.ttf",
    "plexmono.ttf": GF + "ibmplexmono/IBMPlexMono-Regular.ttf",
    "plexmono-medium.ttf": GF + "ibmplexmono/IBMPlexMono-Medium.ttf",
}

THEMES = {
    "dark": dict(
        bg="#0b1426", fg="#eef2f6", muted="#8a97ab", surface="#111d33",
        border="#1f2d47", accent="#7fe3b8", glow="#7fe3b8", glow_op=0.17,
        star="#dbe7f7", star_op=1.0,
    ),
    "light": dict(
        bg="#f2efea", fg="#1c2119", muted="#6a6e64", surface="#f8f6f2",
        border="#dcd8cf", accent="#07794a", glow="#07794a", glow_op=0.10,
        star="#1c2119", star_op=0.45,
    ),
}

W = 840  # viewBox width of every full-width asset


# ---------------------------------------------------------------- text

_faces = {}


def _face(file, **variations):
    key = (file, tuple(sorted(variations.items())))
    if key not in _faces:
        path = FONTS / file
        if not path.exists():
            FONTS.mkdir(exist_ok=True)
            urllib.request.urlretrieve(FONT_URLS[file], path)
        face = hb.Face(hb.Blob.from_file_path(str(path)))
        font = hb.Font(face)
        if variations:
            font.set_variations(variations)
        _faces[key] = (font, face.upem)
    return _faces[key]


def display(size):  # Bricolage Grotesque as set on the site: wdth 85, semibold
    return _face("bricolage.ttf", wdth=85, wght=600, opsz=max(12, min(96, size)))


def sans(size, weight=400):
    return _face("plexsans.ttf", wght=weight, wdth=100)


def mono(size, weight=400):
    return _face("plexmono-medium.ttf" if weight >= 500 else "plexmono.ttf")


def _n(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def glyphs(s, face, size, tracking=0.0):
    """Shape `s`; return ([(path_d_at_origin, x_offset)], total_width)."""
    font, upem = face(size)
    buf = hb.Buffer()
    buf.add_str(s)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    k = size / upem
    x, out = 0.0, []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        pen = SVGPathPen(None, ntos=_n)
        font.draw_glyph_with_pen(
            info.codepoint,
            TransformPen(pen, (k, 0, 0, -k, x + pos.x_offset * k, -pos.y_offset * k)),
        )
        d = pen.getCommands()
        if d:
            out.append((d, x))
        x += pos.x_advance * k + tracking * size
    return out, x - tracking * size


def width(s, face, size, tracking=0.0):
    return glyphs(s, face, size, tracking)[1]


def text(s, face, size, x, y, fill, tracking=0.0, anchor="start", opacity=None):
    gl, w = glyphs(s, face, size, tracking)
    if anchor == "end":
        x -= w
    elif anchor == "middle":
        x -= w / 2
    d = "".join(g for g, _ in gl)
    op = f' opacity="{opacity}"' if opacity is not None else ""
    return f'<path transform="translate({_n(x)} {_n(y)})" fill="{fill}"{op} d="{d}"/>'


def arrow(x, y, size, color):  # north-east arrow, drawn so it never depends on a glyph
    s = size
    return (
        f'<path transform="translate({_n(x)} {_n(y)})" fill="none" stroke="{color}" '
        f'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" '
        f'd="M0 0L{_n(s)} {_n(-s)}M{_n(s * 0.25)} {_n(-s)}H{_n(s)}V{_n(-s * 0.25)}"/>'
    )


def svg(w, h, body, label):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" '
        f'height="{h}" role="img" aria-label="{label}"><title>{label}</title>{body}</svg>\n'
    )


# ---------------------------------------------------------------- assets


def hero(t, theme):
    h = 312
    rnd = random.Random(11)
    stars = []
    for i in range(90):
        x, y = rnd.uniform(8, W - 8), rnd.uniform(8, h - 8)
        r = rnd.choice([0.6, 0.7, 0.8, 0.9, 1.1, 1.4])
        op = round(rnd.uniform(0.18, 0.7) * t["star_op"], 2)
        tw = ""
        if i % 6 == 0:
            tw = f' class="tw" style="animation-delay:-{rnd.uniform(0, 5):.1f}s"'
        stars.append(f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{r}" opacity="{op}"{tw}/>')

    size, x0 = 58, 48
    lines = [
        text("Hi, I’m Kartik", display, size, x0, 96, t["fg"], tracking=-0.02),
        text("and I work on", display, size, x0, 153, t["muted"], tracking=-0.02),
    ]
    words = ["post training", "inference", "systems", "low latency"]
    hold = 3.0
    rot = []
    for wi, word in enumerate(words):
        gl, _ = glyphs(word, display, size, tracking=-0.02)
        for gi, (d, _) in enumerate(gl):
            rot.append(
                f'<g transform="translate({x0} 210)"><path class="w w{wi}" '
                f'style="animation-delay:{wi * hold + gi * 0.035:.3f}s" d="{d}"/></g>'
            )
    total = hold * len(words)
    p = 100 / len(words)  # share of the cycle each word owns
    css = (
        f".w{{fill:{t['accent']};opacity:0;animation:w {total}s cubic-bezier(.2,.7,.2,1) infinite both}}"
        f"@keyframes w{{0%{{opacity:0;transform:translateY(16px)}}"
        f"{p * 0.16:.1f}%,{p * 0.84:.1f}%{{opacity:1;transform:translateY(0)}}"
        f"{p:.1f}%,100%{{opacity:0;transform:translateY(-12px)}}}}"
        ".tw{animation:tw 5s ease-in-out infinite}"
        "@keyframes tw{50%{opacity:.08}}"
        "@media (prefers-reduced-motion:reduce){.w,.tw{animation:none}.w0{opacity:1}}"
    )
    body = (
        f"<style>{css}</style>"
        f'<defs><radialGradient id="g" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" '
        f'gradientTransform="translate(170 90) scale(420 300)">'
        f'<stop offset="0" stop-color="{t["glow"]}" stop-opacity="{t["glow_op"]}"/>'
        f'<stop offset="1" stop-color="{t["glow"]}" stop-opacity="0"/></radialGradient></defs>'
        f'<rect width="{W}" height="{h}" rx="20" fill="{t["bg"]}"/>'
        f'<rect width="{W}" height="{h}" rx="20" fill="url(#g)"/>'
        f'<g fill="{t["star"]}">{"".join(stars)}</g>'
        + "".join(lines)
        + "".join(rot)
        + f'<rect x="{x0}" y="250" width="{W - 2 * x0}" height="1" fill="{t["border"]}"/>'
        + text("Third-year at IIT Roorkee. Incoming intern at NK Securities Research.",
               sans, 15.5, x0, 282, t["muted"])
        + text("kartikgoyal.org", mono, 14, W - x0 - 16, 282, t["accent"], anchor="end")
        + arrow(W - x0 - 9, 281, 8, t["accent"])
    )
    label = ("Hi, I'm Kartik and I work on post training, inference, systems and low latency. "
             "Third-year at IIT Roorkee. Incoming intern at NK Securities Research.")
    return svg(W, h, body, label)


def pill(t, theme, label):
    size, h, px = 13.5, 40, 18
    tw = width(label, mono, size)
    w = round(tw + 2 * px + 15)
    body = (
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{h / 2 - .5}" '
        f'fill="{t["surface"]}" stroke="{t["border"]}"/>'
        + text(label, mono, size, px, 25, t["fg"])
        + arrow(px + tw + 7, 24, 7.5, t["accent"])
    )
    return svg(w, h, body, label)


# ---------------------------------------------------------------- content

PILLS = {"website": "kartikgoyal.org", "blog": "Blog", "linkedin": "LinkedIn", "email": "Email"}


def main():
    OUT.mkdir(exist_ok=True)
    for theme, t in THEMES.items():
        files = {"hero": hero(t, theme)}
        files |= {f"pill-{k}": pill(t, theme, v) for k, v in PILLS.items()}
        for name, content in files.items():
            (OUT / f"{name}-{theme}.svg").write_text(content)
            print(f"{name}-{theme}.svg  {len(content) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
