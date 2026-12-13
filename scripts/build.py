#!/usr/bin/env python3
"""Builds the SVGs in assets/ used by the profile README.

GitHub serves README images with a CSP that blocks web fonts, so all text is
shaped with HarfBuzz and written out as vector outlines. Each asset is emitted
in a dark and a light variant, using the palette from kartikgoyal.org.

    pip install uharfbuzz fonttools
    python scripts/build.py

Edit the content tables at the bottom of the file, rerun, commit assets/.
"""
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
    "plexmono.ttf": GF + "ibmplexmono/IBMPlexMono-Regular.ttf",
    "plexmono-medium.ttf": GF + "ibmplexmono/IBMPlexMono-Medium.ttf",
}

THEMES = {
    "dark": dict(
        bg="#0b1426", fg="#eef2f6", muted="#8a97ab", surface="#111d33",
        border="#1f2d47", accent="#7fe3b8",
    ),
    "light": dict(
        bg="#f2efea", fg="#1c2119", muted="#6a6e64", surface="#f8f6f2",
        border="#dcd8cf", accent="#07794a",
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


def mono(size, weight=400):
    return _face("plexmono-medium.ttf" if weight >= 500 else "plexmono.ttf")


def mono_medium(size):
    return mono(size, 500)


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


def text(s, face, size, x, y, fill, tracking=0.0, anchor="start", opacity=None, weight=400):
    if weight >= 500:
        face = mono_medium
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


def terminal(t, theme):
    """A terminal window that types two commands, once, then leaves a blinking cursor."""
    size, lh, x0, bar = 16, 27, 34, 44
    cw = width("0", mono, size)  # Plex Mono is fixed-pitch
    dt = 0.055  # seconds per typed character
    blocks = [
        ("whoami", "kartik goyal, third-year at IIT Roorkee", t["muted"]),
        ("cat focus.txt", "post training · inference · systems · low latency", t["accent"]),
    ]
    parts, css = [], []
    y, clock = bar + 42, 0.7
    for i, (cmd, out, colour) in enumerate(blocks):
        cx = x0 + 2 * cw  # commands start after "$ "
        parts.append(f'<g class="o" style="animation-delay:{clock - 0.25:.2f}s">'
                     + text("$", mono, size, x0, y, t["accent"], weight=500) + "</g>")
        for d, gx in glyphs(cmd, mono, size)[0]:
            at = clock + (round(gx / cw) + 1) * dt
            parts.append(f'<path class="k" style="animation-delay:{at:.3f}s" '
                         f'transform="translate({_n(cx)} {y})" fill="{t["fg"]}" d="{d}"/>')
        typing = len(cmd) * dt
        css.append(f"@keyframes m{i}{{to{{transform:translateX({_n(len(cmd) * cw)}px)}}}}")
        parts.append(
            f'<g transform="translate({_n(cx)} {y - 14})"><rect class="c" width="{_n(cw)}" height="18" '
            f'fill="{t["accent"]}" style="animation:m{i} {typing:.3f}s steps({len(cmd)}) {clock:.2f}s forwards,'
            f'v {typing + 0.3:.3f}s linear {clock - 0.25:.2f}s forwards"/></g>'
        )
        clock += typing + 0.3
        parts.append(f'<g class="o" style="animation-delay:{clock:.2f}s">'
                     + text(out, mono, size, x0, y + lh, colour) + "</g>")
        clock += 0.75
        y += 2 * lh + 10
    parts.append(
        f'<g class="o" style="animation-delay:{clock - 0.25:.2f}s">'
        + text("$", mono, size, x0, y, t["accent"], weight=500)
        + f'<rect class="b" x="{_n(x0 + 2 * cw)}" y="{y - 14}" width="{_n(cw)}" height="18" fill="{t["accent"]}"/></g>'
    )
    h = y + 30
    css = (
        ".k,.o,.c{opacity:0}"
        ".k{animation:on .01s linear forwards}"
        ".o{animation:on .3s ease-out forwards}"
        ".b{animation:bl 1.1s steps(1) infinite}"
        "@keyframes on{to{opacity:1}}"
        "@keyframes v{0%,99%{opacity:1}100%{opacity:0}}"
        "@keyframes bl{50%{opacity:0}}"
        + "".join(css)
        + "@media (prefers-reduced-motion:reduce){.k,.o{animation:none;opacity:1}.c,.b{animation:none}}"
    )
    dots = "".join(f'<circle cx="{26 + 20 * i}" cy="{bar / 2}" r="5.5" fill="{t["border"]}"/>' for i in range(3))
    body = (
        f"<style>{css}</style>"
        f'<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="14" fill="{t["bg"]}" stroke="{t["border"]}"/>'
        f'<path d="M.5 {bar}V14.5a14 14 0 0 1 14-14H{W - 14.5}a14 14 0 0 1 14 14V{bar}z" '
        f'fill="{t["surface"]}" stroke="{t["border"]}"/>'
        + dots
        + text("kartik@github: ~", mono, 13, W / 2, bar / 2 + 4.5, t["muted"], anchor="middle")
        + "".join(parts)
    )
    label = "Terminal: " + " ".join(f"$ {c} → {o}." for c, o, _ in blocks)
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
        files = {"terminal": terminal(t, theme)}
        files |= {f"pill-{k}": pill(t, theme, v) for k, v in PILLS.items()}
        for name, content in files.items():
            (OUT / f"{name}-{theme}.svg").write_text(content)
            print(f"{name}-{theme}.svg  {len(content) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
