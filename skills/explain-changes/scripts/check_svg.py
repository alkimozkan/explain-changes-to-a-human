#!/usr/bin/env python3
"""Check inline SVG diagrams in an explain-changes HTML page for size and format problems.

Usage: python check_svg.py <page.html> [--forbid-font NAME ...]

  --forbid-font NAME  fail if the font family NAME appears anywhere in the page
                      (repeatable; e.g. a house style that bans a font).

Prints one line per problem and exits 1, or prints OK and exits 0.
"""
import re
import sys
from html.parser import HTMLParser

MIN_W, MAX_W = 320, 760
TEXT_MAX_W = 640          # drawings with text wider than this get unreadable on a phone
MIN_FONT = 13             # viewBox units
CHAR_FACTOR = 0.6         # average glyph width / font-size for a sans-serif face
BOX_PADDING = 16


def num(value, default=None):
    """Parse a number from an attribute like '14', '14px'; None if absent or not numeric."""
    if value is None:
        return default
    m = re.match(r"\s*(-?\d+(?:\.\d+)?)\s*(px)?\s*$", value)
    return float(m.group(1)) if m else default


class Page(HTMLParser):
    """Collect SVGs with their rects/texts and the figure/figcaption structure."""

    def __init__(self):
        super().__init__()
        self.svgs = []
        self.svg = None
        self.text = None
        self.figure_depth = 0
        self.figures = []          # [{'caption': bool, 'svgs': int}]
        self.font_stack = []       # inherited font-size inside the current svg

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "figure":
            self.figures.append({"caption": False, "svgs": 0})
            self.figure_depth += 1
        elif tag == "figcaption" and self.figures:
            self.figures[-1]["caption"] = True
        elif tag == "svg" and self.svg is None:
            self.svg = {"attrs": a, "rects": [], "texts": [], "line": self.getpos()[0],
                        "in_figure": self.figure_depth > 0, "forbidden": set()}
            if self.figures and self.figure_depth > 0:
                self.figures[-1]["svgs"] += 1
            self.font_stack = [num(a.get("font-size"), 16.0)]
        elif self.svg is not None:
            if tag in ("script", "style", "foreignobject", "image"):
                self.svg["forbidden"].add(tag)
            inherited = self.font_stack[-1] if self.font_stack else 16.0
            size = num(a.get("font-size"), inherited)
            m = re.search(r"font-size\s*:\s*(\d+(?:\.\d+)?)", a.get("style", ""))
            if m:
                size = float(m.group(1))
            if tag == "g":
                self.font_stack.append(size)
            elif tag == "rect":
                self.svg["rects"].append({k: num(a.get(k), 0.0) for k in ("x", "y", "width", "height")})
            elif tag == "text":
                self.text = {"x": num(a.get("x"), 0.0), "y": num(a.get("y"), 0.0),
                             "size": size, "anchor": a.get("text-anchor", "start"), "s": ""}

    def handle_endtag(self, tag):
        if tag == "figure":
            self.figure_depth -= 1
        elif self.svg is not None:
            if tag == "text" and self.text is not None:
                self.svg["texts"].append(self.text)
                self.text = None
            elif tag == "g" and len(self.font_stack) > 1:
                self.font_stack.pop()
            elif tag == "svg":
                self.svgs.append(self.svg)
                self.svg = None

    def handle_data(self, data):
        if self.text is not None:
            self.text["s"] += data.strip()


def containing_rect(text, rects):
    """Return the smallest rect whose area contains the text anchor point, or None."""
    hits = [r for r in rects
            if r["x"] <= text["x"] <= r["x"] + r["width"] and r["y"] <= text["y"] <= r["y"] + r["height"]]
    return min(hits, key=lambda r: r["width"] * r["height"]) if hits else None


def check(path, forbidden_fonts=()):
    html = open(path, encoding="utf-8").read()
    problems = []
    for font in forbidden_fonts:
        if re.search(r"\b" + re.escape(font) + r"\b", html, re.IGNORECASE):
            problems.append(f"page: '{font}' found — this font is not allowed")
    page = Page()
    page.feed(html)
    for i, s in enumerate(page.svgs, 1):
        tag = f"svg #{i} (line {s['line']})"
        a = s["attrs"]
        vb = a.get("viewbox")
        w = None
        if not vb:
            problems.append(f"{tag}: missing viewBox")
        else:
            parts = vb.replace(",", " ").split()
            if len(parts) == 4:
                w = float(parts[2])
                if not MIN_W <= w <= MAX_W:
                    problems.append(f"{tag}: viewBox width {w:g} outside {MIN_W}-{MAX_W}")
                elif s["texts"] and w > TEXT_MAX_W:
                    problems.append(f"{tag}: viewBox width {w:g} > {TEXT_MAX_W} with text — "
                                    "labels too small on a phone; stack vertically")
        for dim in ("width", "height"):
            v = a.get(dim)
            if v is not None and not v.strip().endswith("%"):
                problems.append(f"{tag}: fixed {dim}='{v}' — size via viewBox + CSS only")
        if not a.get("role") == "img":
            problems.append(f"{tag}: missing role=\"img\"")
        if not a.get("aria-label"):
            problems.append(f"{tag}: missing aria-label")
        if not s["in_figure"]:
            problems.append(f"{tag}: not inside <figure>")
        for f in sorted(s["forbidden"]):
            problems.append(f"{tag}: <{f}> not allowed inside SVG")
        for t in s["texts"]:
            label = t["s"][:30]
            if t["size"] < MIN_FONT:
                problems.append(f"{tag}: text '{label}' font-size {t['size']:g} < {MIN_FONT}")
            r = containing_rect(t, s["rects"])
            if r is None:
                continue
            est = len(t["s"]) * CHAR_FACTOR * t["size"]
            if est + BOX_PADDING > r["width"]:
                problems.append(f"{tag}: text '{label}' ~{est:.0f}px wide does not fit box "
                                f"{r['width']:g}px (needs {est + BOX_PADDING:.0f})")
    for j, f in enumerate(page.figures, 1):
        if f["svgs"] and not f["caption"]:
            problems.append(f"figure #{j}: missing <figcaption>")
    return problems


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, ValueError):
            pass
    argv = sys.argv[1:]
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        sys.exit(0)
    fonts = []
    while "--forbid-font" in argv:
        i = argv.index("--forbid-font")
        if i + 1 >= len(argv):
            sys.exit(__doc__)
        fonts.append(argv[i + 1])
        del argv[i:i + 2]
    if len(argv) != 1:
        sys.exit(__doc__)
    found = check(argv[0], fonts)
    for p in found:
        print(p)
    count = open(argv[0], encoding="utf-8").read().lower().count("<svg")
    print(f"OK ({count} SVG figure{'s' if count != 1 else ''})" if not found else f"{len(found)} problem(s)")
    sys.exit(1 if found else 0)
