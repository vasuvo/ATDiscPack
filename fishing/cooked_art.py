"""Cooked-dish and journal textures, made from existing hand-made textures by simple per-pixel rules (no AI art).

Used by sync_art.py. The rules are the ones the user picked on the demo page (server/fishing-catalogue/cooked_demo.py,
2026-12-23): every dish by its name ("By name" column, the page's default sliders), and Tide's fishing journal recoloured:
teal with Tide's blue emblem for the Angler's Journal, crimson with a cream emblem for the Alchemist's Journal. Keep the two in
step: a change here should be tried on the demo page first.
"""
import colorsys
import math
import re

from PIL import Image

# The demo page's default sliders
P = {"gamma": 1.5, "strength": 0.65, "bright": 1.0, "warmHue": 30, "warmPull": 0.7, "sat": 0.7, "val": 0.85, "grill": 0,
     "grillGap": 4, "grillDark": 0.4, "edge": 0.15, "eye": 1, "tideKeep": 0.45}


def clamp(v):
    return max(0, min(255, math.floor(v + 0.5)))


def mix(a, b, t):
    return a + (b - a) * t


def lum(c):
    return (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255


class Img:
    """A 16x16 RGBA image as a list of [r, g, b, a] (the first frame of an animated texture)."""

    def __init__(self, path_or_img):
        im = path_or_img if isinstance(path_or_img, Image.Image) else Image.open(path_or_img)
        im = im.convert("RGBA")
        if im.size != (16, 16):
            im = im.crop((0, 0, 16, 16))
        self.w, self.h = im.size
        self.px = [list(im.getpixel((x, y))) for y in range(self.h) for x in range(self.w)]

    def copy(self):
        c = Img.__new__(Img)
        c.w, c.h, c.px = self.w, self.h, [p[:] for p in self.px]
        return c

    def opaque(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h and self.px[y * self.w + x][3] > 0

    def image(self):
        im = Image.new("RGBA", (self.w, self.h))
        im.putdata([tuple(p) for p in self.px])
        return im


def palette(img):
    seen = []
    for p in img.px:
        if p[3] > 0 and tuple(p[:3]) not in seen:
            seen.append(tuple(p[:3]))
    return sorted(seen, key=lum)


def ramp(pal, t):
    if len(pal) == 1:
        return pal[0]
    f = max(0.0, min(1.0, t)) * (len(pal) - 1)
    i = min(len(pal) - 2, math.floor(f))
    u = f - i
    return [mix(pal[i][k], pal[i + 1][k], u) for k in range(3)]


def lum_range(img):
    ls = [lum(p) for p in img.px if p[3] > 0]
    lo, hi = min(ls, default=1), max(ls, default=0)
    return lo, max(hi, lo + 1e-3)


def finish(src, out, p, cook):
    for y in range(src.h):
        for x in range(src.w):
            o = out.px[y * src.w + x]
            if o[3] == 0:
                continue
            edge = not (src.opaque(x - 1, y) and src.opaque(x + 1, y) and src.opaque(x, y - 1) and src.opaque(x, y + 1))
            k = 1
            if edge:
                k *= 1 - p["edge"]
            elif p["grill"] > 0 and (x + y) % round(p["grillGap"]) == 0:
                k *= 1 - p["grillDark"] * p["grill"]
            for c in range(3):
                o[c] = clamp(o[c] * k * p["bright"])
    if p["eye"]:  # a dark single pixel inside the body: the eye, cooked white
        for y in range(1, src.h - 1):
            for x in range(1, src.w - 1):
                s = src.px[y * src.w + x]
                if s[3] == 0:
                    continue
                if not all(src.opaque(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    continue
                around = sum(lum(src.px[(y + dy) * src.w + x + dx]) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))) / 4
                if around - lum(s) > 0.3 and y < src.h * 0.75:
                    c = ramp(cook, 0.95)
                    out.px[y * src.w + x][:3] = [clamp(mix(c[0], 255, .4)), clamp(mix(c[1], 255, .4)), clamp(mix(c[2], 240, .4))]
    return out


def shade(src, p_, lo, hi, p):
    return ((lum(p_) - lo) / (hi - lo)) ** p["gamma"]


def brown_rule(src, p, cook):
    out, (lo, hi) = src.copy(), lum_range(src)
    for i, o in enumerate(out.px):
        if o[3]:
            c = ramp(cook, shade(src, src.px[i], lo, hi, p))
            o[:3] = [clamp(mix(src.px[i][k], c[k], p["strength"])) for k in range(3)]
    return finish(src, out, p, cook)


def warm_rule(src, p, cook):
    out = src.copy()
    for o in out.px:
        if o[3]:
            h, s, v = colorsys.rgb_to_hsv(o[0] / 255, o[1] / 255, o[2] / 255)
            h *= 360
            d = ((p["warmHue"] - h + 540) % 360) - 180
            h = (h + d * p["warmPull"] + 360) % 360
            s = min(1, s * p["sat"] + (0.25 * p["warmPull"] if s < 0.08 else 0))
            v *= p["val"]
            o[:3] = [clamp(c * 255) for c in colorsys.hsv_to_rgb(h / 360, s, v)]
    return finish(src, out, p, cook)


def tide_rule(src, shape, p, keep):
    """Tide's cooked shape in the fish's own colours (its palette, dark to light), mixed with Tide's own."""
    pal = [c for c in palette(src) if lum(c) > 0.06]
    out, (lo, hi) = shape.copy(), lum_range(shape)
    if not pal:
        return out
    for o in out.px:
        if o[3]:
            c = ramp(pal, (lum(o) - lo) / (hi - lo))
            o[:3] = [clamp(mix(c[k], o[k], keep) * p["bright"]) for k in range(3)]
    return out


# (pattern, rule's name, function(src, p, cook, tide shapes) -> (Img, uses Tide's shape))
NAME_RULES = [
    (r"sashimi", "raw slice", lambda s, p, ck, T: tide_rule(s, T["cooked_fish_slice"], p, 0)),
    (r"steak|fillet", "steak", lambda s, p, ck, T: tide_rule(s, T["cooked_fish_slice"], p, 0.55)),
    (r"smoked", "smoked", lambda s, p, ck, T: warm_rule(s, {**p, "warmHue": 12, "warmPull": 0.8, "val": 0.72, "sat": 0.85, "grill": 0}, ck)),
    (r"fried|fry|crisps|bites|snack", "fried", lambda s, p, ck, T: brown_rule(s, {**p, "strength": 0.85, "bright": 1.12, "edge": 0.3, "grill": 0}, ck)),
    (r"charred|hand-warmer", "charred", lambda s, p, ck, T: brown_rule(s, {**p, "strength": 0.8, "bright": 0.8, "edge": 0.45, "grill": 1, "grillGap": 3}, ck)),
    (r"grilled|seared|flame|roast", "grilled", lambda s, p, ck, T: brown_rule(s, {**p, "grill": 1}, ck)),
    (r"stew|gumbo|supper", "stew", lambda s, p, ck, T: brown_rule(s, {**p, "strength": 0.75, "bright": 0.85, "edge": 0.05, "grill": 0}, ck)),
    (r"feast", "feast", lambda s, p, ck, T: tide_rule(s, T["large_cooked_fish"], p, p["tideKeep"])),
    (r"candied|glazed|almondine", "glazed", lambda s, p, ck, T: warm_rule(s, {**p, "sat": 1.15, "val": 0.95, "warmPull": 0.5, "grill": 0}, ck)),
    (r"steamed|baked", "steamed", lambda s, p, ck, T: brown_rule(s, {**p, "strength": 0.5, "bright": 1.15, "edge": 0.05, "grill": 0}, ck)),
    (r".", "browned", lambda s, p, ck, T: brown_rule(s, p, ck)),
]
TIDE_SHAPE_RULES = {"raw slice", "steak", "feast"}


def cooked(fish_png, dish_name, tide_dir):
    """(PIL image, rule name, whether Tide's cooked shape is in it) for a dish of this fish."""
    tide = {n: Img(tide_dir / f"tide_{n}.png") for n in ("cooked_fish", "cooked_fish_slice", "large_cooked_fish")}
    cook = palette(tide["cooked_fish"])
    pattern, name, fn = next(r for r in NAME_RULES if re.search(r[0], dish_name, re.I))
    return fn(Img(fish_png), P, cook, tide).image(), name, name in TIDE_SHAPE_RULES


# Tide's journal: the cover is blue (hue 190-260), its emblem the lighter blue pixels
# journal -> (cover hue, emblem (hue, saturation factor) or None for Tide's own blue); teal and crimson are the demo page's
JOURNAL_COVERS = {"angler": (175, None), "alchemist": (350, (40, 0.35))}  # the alchemist's emblem cream


def journal(tide_dir, cover_hue, emblem):
    img = Img(tide_dir / "tide_fishing_journal.png")
    for o in img.px:
        if not o[3]:
            continue
        h, s, v = colorsys.rgb_to_hsv(o[0] / 255, o[1] / 255, o[2] / 255)
        h *= 360
        if not (190 <= h <= 260 and s > 0.15):
            continue
        if v >= 0.5:  # the emblem: keep its light and shade, change its colour (or keep it)
            if emblem is None:
                continue
            h, s, v = emblem[0], min(1, 0.62 * emblem[1]), min(1, v * 1.2)
        else:  # the cover, as the demo page recolours it
            h = (h - 225 + cover_hue + 360) % 360
        o[:3] = [clamp(c * 255) for c in colorsys.hsv_to_rgb(h / 360, s, v)]
    return img.image()
