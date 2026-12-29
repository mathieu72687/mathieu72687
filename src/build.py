"""Draws the whole profile page: python3 src/build.py   (Python 3.9 or later, nothing to install)

Writes README.md and assets/*.svg. Every picture exists four times: desktop and phone, dark and light.

type.json    outlines of the letters (Archivo and JetBrains Mono, SIL Open Font License), so that no font is loaded
scenes.json  numbers computed by the projects themselves: a visit in mini-pod's simulator, one run of two-rovers,
             the battery change of cold-watch
node.json    the small turning board of "On the bench"
days.csv     contributions per day, blurred on purpose for privacy

The animated pictures, assets/*.avif and *.webp, are 3D scenes rendered separately.
"""
import base64
import csv
import json
import math
import random
import re
from datetime import date
from pathlib import Path

SHOW_BACK_OFFICE = True  # the eighth card

SRC = Path(__file__).resolve().parent
ROOT = SRC.parent
OUT = ROOT / "assets"
TYPE = json.loads((SRC / "type.json").read_text())
DATA = json.loads((SRC / "scenes.json").read_text())
NODE = json.loads((SRC / "node.json").read_text())
USER = "https://github.com/mathieu72687"

INK, PAPER, ORANGE = "#0B0D0E", "#ECEAE4", "#FF6A3D"
THEMES = {
    "dark": dict(card="#16191B", line="#272C2F", text="#F1EFE9", muted="#A0A7A9", signal="#FF6A3D"),
    "light": dict(card="#F3F0E8", line="#DFDACE", text="#121517", muted="#596063", signal="#D9480F"),
}
R, INSET, GAP = 20, 10, 16  # radius of a card, margin around its scene, space under it
EASE = "cubic-bezier(.65,0,.35,1)"


# ---------------------------------------------------------------- small tools
def num(v, digits=1):
    s = f"{v:.{digits}f}"
    s = s.rstrip("0").rstrip(".") if "." in s else s
    return "0" if s == "-0" else s


def line(points):
    return "M" + "L".join(f"{num(x)} {num(y)}" for x, y in points)


def measure(s, size, font="text", track=0):
    f = TYPE[font]
    w = sum(f["glyphs"][c][0] + track for c in s) + sum(f["kern"].get(a + b, 0) for a, b in zip(s, s[1:]))
    return (w - track) * size / 1000


def text(s, x, y, size, fill, font="text", anchor=0, track=0, extra=""):
    """A line of text, letter by letter; svg() adds the outlines. anchor: 0 left, .5 centre, 1 right."""
    f, at, d = TYPE[font], 0, ""
    for i, c in enumerate(s):
        if c != " ":
            d += f'<use href="#{font[0]}{ord(c):x}" x="{at}"/>'
        at += f["glyphs"][c][0] + track + f["kern"].get(s[i:i + 2], 0)
    x -= measure(s, size, font, track) * anchor
    return f'<g transform="translate({num(x)} {num(y)}) scale({num(size / 1000, 4)})" fill="{fill}"{extra}>{d}</g>'


def display(s, x, y, size, fill, anchor=0, extra=""):
    return text(s, x, y, size, fill, "display", anchor, -14, extra)


def wrap(s, width, size, font="text"):
    lines, now = [], ""
    for word in s.split():
        longer = f"{now} {word}".strip()
        if now and measure(longer, size, font) > width:
            lines.append(now)
            now = word
        else:
            now = longer
    return lines + [now]


def frames(name, loop, steps):
    """@keyframes from (seconds, css) steps."""
    return f"@keyframes {name}{{" + "".join(f"{num(100 * t / loop, 2)}%{{{css}}}" for t, css in steps) + "}"


def during(name, loop, spans, on="opacity:1", off="opacity:0", fade=.25):
    """Something that is there only during some spans (start, end), in seconds."""
    steps = [(0, on if spans[0][0] <= 0 else off)]
    for a, b in spans:
        if a > 0:
            steps += [(a, off), (a + fade, on)]
        if b < loop:
            steps += [(b, on), (b + fade, off)]
    steps.append((loop, steps[-1][1]))
    return frames(name, loop, steps)


def outlines(body):
    """The letters used in a picture, each once."""
    fonts = {f[0]: TYPE[f]["glyphs"] for f in TYPE}
    return "<defs>" + "".join(f'<path id="{f}{code}" d="{"".join(f"M{x} {y}{rest}z" for x, y, rest in fonts[f][chr(int(code, 16))][1])}"/>'
                              for f, code in sorted(set(re.findall(r'<use href="#([dstm])([0-9a-f]+)" x', body)))) + "</defs>"


def svg(name, theme, w, h, title, style, body):
    (OUT / f"{name}-{theme}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{num(w)}" height="{num(h)}" viewBox="0 0 {num(w)} {num(h)}" role="img" '
        f'aria-labelledby="t"><title id="t">{title}</title><style>{style}'
        f"@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>{outlines(body)}{body}</svg>\n")


def arrow(x, y, colour, s=15):
    """The mark of everything that can be opened."""
    return (f'<path d="M{num(x)} {num(y)}l{s} -{s}m-{num(s * .82)} 0h{num(s * .82)}v{num(s * .82)}" fill="none" stroke="{colour}" '
            f'stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>')


def badge(kind, x, y, c):
    """Did it run on something real? A tick. Only simulated? An open ring."""
    if kind == "real":
        return (f'<circle cx="{x}" cy="{y}" r="9" fill="{c["signal"]}"/><path d="M{x - 4} {y + .4}l3 3l5.4 -6.4" fill="none" '
                f'stroke="{c["card"]}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>')
    if kind == "private":  # a padlock
        return (f'<rect x="{x - 7}" y="{y - 1.5}" width="14" height="10" rx="2.5" fill="{c["signal"]}"/><path d="M{x - 4} {y - 1}v-3.500a4 4 0 0 1 8 0v3.500" fill="none" '
                f'stroke="{c["signal"]}" stroke-width="2.4"/>')
    return f'<circle cx="{x}" cy="{y}" r="7.8" fill="none" stroke="{c["signal"]}" stroke-width="2.4" stroke-dasharray="3.1 3.03"/>'


LANG = {"C": "#8C979B", "Python": "#4E8FC7"}


# ---------------------------------------------------------------- a very small 3D renderer
# x to the right, y away from us, z up. No perspective: a circle stays an ellipse, and things can slide.
LIGHT = (-.42, -.55, .72)


def mix(a, b, t):
    a, b = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (a, b))
    return "#" + "".join(f"{round(p + (q - p) * t):02X}" for p, q in zip(a, b))


def shade(colour, normal):
    k = sum(a * b for a, b in zip(normal, LIGHT))
    return mix(colour, "#FFFFFF", .16 * (k - .6) / .4) if k > .6 else mix(colour, "#000000", min(.42, .30 * (.6 - k)))


def hull(points):
    points = sorted(set(points))

    def half(seq):
        out = []
        for p in seq:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return half(points) + half(points[::-1])


class Camera:
    def __init__(self, turn, tilt, scale, ox, oy):
        t, p = math.radians(turn), math.radians(tilt)
        self.c, self.s, self.cp, self.sp, self.k, self.ox, self.oy = math.cos(t), math.sin(t), math.cos(p), math.sin(p), scale, ox, oy

    def __call__(self, x, y, z=0):
        u, v = x * self.c - y * self.s, x * self.s + y * self.c
        return self.ox + u * self.k, self.oy - (v * self.sp + z * self.cp) * self.k

    def faces_us(self, n):
        v = n[0] * self.s + n[1] * self.c
        return -v * self.cp + n[2] * self.sp > .01

    def depth(self, x, y, z):
        return (x * self.s + y * self.c) * self.cp - z * self.sp

    def poly(self, points, fill, extra="", soft=1.2):
        edge = f' stroke="{fill}" stroke-width="{soft}" stroke-linejoin="round"' if soft and fill.startswith("#") else ""
        return f'<path d="{line([self(*p) for p in points])}z" fill="{fill}"{edge}{extra}/>'

    def on(self, origin, u, v):
        """The transform that draws flat things on a plane: 1 unit to the right is u, 1 unit down is v."""
        o, a, b = self(0, 0, 0), self(*u), self(*v)
        p = self(*origin)
        return f'transform="matrix({num(a[0] - o[0], 4)} {num(a[1] - o[1], 4)} {num(b[0] - o[0], 4)} {num(b[1] - o[1], 4)} {num(p[0])} {num(p[1])})"'

    def box(self, x, y, z, dx, dy, dz, colour, spin=0, at=(0, 0), soft=1.2, only=None):
        """A box from its low corner, turned by `spin` degrees around `at`."""
        c, s = math.cos(math.radians(spin)), math.sin(math.radians(spin))
        turn = lambda p: (at[0] + p[0] * c - p[1] * s, at[1] + p[0] * s + p[1] * c, p[2])
        X, Y, Z = (x, x + dx), (y, y + dy), (z, z + dz)
        faces = {"front": ((0, -1, 0), [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)]), "back": ((0, 1, 0), [(0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)]),
                 "left": ((-1, 0, 0), [(0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)]), "right": ((1, 0, 0), [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)]),
                 "top": ((0, 0, 1), [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)])}
        out = ""
        for name, (n, corners) in faces.items():
            n = (n[0] * c - n[1] * s, n[0] * s + n[1] * c, n[2])
            if self.faces_us(n) and (only is None or name in only):
                out += self.poly([turn((X[i], Y[j], Z[k])) for i, j, k in corners], shade(colour, n), soft=soft)
        return out

    def shadow(self, x, y, dx, dy, dz, z=0, spin=0, at=(0, 0), dark=.2):
        c, s = math.cos(math.radians(spin)), math.sin(math.radians(spin))
        pts = []
        for i in (x, x + dx):
            for j in (y, y + dy):
                for k in (z, z + dz):
                    a, b = at[0] + i * c - j * s, at[1] + i * s + j * c
                    pts.append(self(a - LIGHT[0] / LIGHT[2] * k, b - LIGHT[1] / LIGHT[2] * k))
        pts = hull([(round(a, 1), round(b, 1)) for a, b in pts])
        return f'<path d="{line(pts)}z" fill="#000" fill-opacity="{dark}"/>'

    def drum(self, x, y, z, r, h, colour, top=None, uid="d"):
        """A cylinder that stands up."""
        (cx, y0), (_, y1) = self(x, y, z), self(x, y, z + h)
        a, b = r * self.k, r * self.k * self.sp
        return (f'<linearGradient id="{uid}"><stop stop-color="{mix(colour, "#FFFFFF", .10)}"/><stop offset=".3" stop-color="{mix(colour, "#FFFFFF", .22)}"/><stop offset="1" stop-color="{mix(colour, "#000000", .38)}"/></linearGradient>'
                f'<path d="M{num(cx - a)} {num(y1)}V{num(y0)}A{num(a)} {num(b)} 0 0 0 {num(cx + a)} {num(y0)}V{num(y1)}z" fill="url(#{uid})"/>'
                f'<ellipse cx="{num(cx)}" cy="{num(y1)}" rx="{num(a)}" ry="{num(b)}" fill="{top or mix(colour, "#FFFFFF", .2)}"/>')


HIDE = ' opacity="0"'


def says(items, loop, style, x, y, size, fill, still, anchor=0, prefix="s"):
    """Sentences that take turns. items: (sentence, spans)."""
    body = ""
    for i, (t, spans) in enumerate(items):
        style += during(f"{prefix}{i}", loop, spans, fade=.01)
        body += f'<g class="k" style="animation-name:{prefix}{i}"{"" if i == still else HIDE}>' + text(t, x, y, size, fill, "semi", anchor) + "</g>"
    return style, body


# ---------------------------------------------------------------- the scenes
# Each returns (style, body), drawn on W x H. The colours are the same on a dark and a light page.
W, H = 412, 250


def scene_pod(phone=False):
    """An 8-minute visit in the simulator, 12 minutes of booth time in one loop."""
    loop = 16
    visit = DATA["pod"]  # [seconds, state, ppm, fan %]
    first = {s: next(r[0] for r in visit if r[1] == s) for s in ("occupied", "grace", "purge")}
    end = next(r[0] for r in visit if r[0] > first["purge"] and r[1] == "free")
    marks = [(0, 0), (first["occupied"], 1), (first["grace"], 8), (first["purge"], 9.6), (end, 13.4), (visit[-1][0] + 1, 14.4)]

    def clock(t):
        for (a, x), (b, y) in zip(marks, marks[1:]):
            if t <= b:
                return x + (t - a) / (b - a) * (y - x)
        return marks[-1][1]

    sit, grace, purge, free = (clock(t) for t in (first["occupied"], first["grace"], first["purge"], end))
    w, h = (380, 440) if phone else (860, 320)
    style = f".k{{animation:{loop}s linear -6.6s infinite both}}"
    body = f'<rect width="{w}" height="{h}" fill="{ORANGE}"/>'

    # The booth, 1.0 x 1.0 x 2.1 m as in the simulator, seen through its glass door.
    cam = Camera(-24, 24, 92, 62, 232) if phone else Camera(-24, 24, 113, 66, 282)
    shell, wood = "#23292B", "#33211A"
    body += cam.shadow(-.05, -.05, 1.1, 1.1, 2.2, dark=.16)
    body += cam.box(-.06, -.06, 0, 1.12, 1.12, .09, shell)
    body += cam.box(0, 1, .09, 1, .04, 1.98, wood, only=("front",)) + cam.box(-.04, 0, .09, .04, 1, 1.98, mix(wood, "#000000", .1), only=("right",)) + cam.box(1, 0, .09, .04, 1, 1.98, mix(wood, "#000000", .2), only=("left",))
    body += cam.poly([(0, 0, .09), (1, 0, .09), (1, 1, .09), (0, 1, .09)], "#4B3226")
    style += during("lit", loop, [(sit, purge)], fade=.5) + ".lit{animation-name:lit}"
    room = hull([cam(x, y, z) for x in (0, 1) for y in (0, 1) for z in (.09, 2.07)])
    body += f'<clipPath id="in"><path d="{line([cam(0, 0, .09), cam(1, 0, .09), cam(1, 0, 2.07), cam(0, 0, 2.07)])}z"/></clipPath>'
    body += f'<g clip-path="url(#in)"><g class="k lit"><path d="{line(room)}z" fill="#FFB673" fill-opacity=".26"/>'
    a, b, c, d = cam(.3, .5, 2.05), cam(.7, .5, 2.05), cam(1.05, .4, .1), cam(-.1, .4, .1)
    body += f'<path d="{line([a, b, c, d])}z" fill="#FFE2B8" fill-opacity=".34"/></g>'
    # The CO2 inside, as a halftone: the more of it, the larger the dots.
    classes, (x0, y0), (x1, y1) = {}, cam(0, 0, 2.07), cam(1, 0, .09)
    head, pitch = cam(.42, .5, 1.32), 9.6 if phone else 11.4
    for i in range(int((x1 - x0) / pitch) + 2):
        for j in range(int((y1 - y0) / pitch) + 2):
            if (i + j) % 2 == 0:
                x, y = x0 + i * pitch, y0 + j * pitch
                classes.setdefault(round(4 * max(0, 1 - math.hypot(x - head[0], (y - head[1]) * .8) / (150 if phone else 190))), []).append((x, y))
    some = visit[::10] + [visit[-1]]
    for k, dots in classes.items():
        size = lambda ppm: max(0, (ppm - 600) / 383) ** .8 * (2.6 + 1.15 * k) * pitch / 11.4
        style += frames(f"c{k}", loop, [(clock(r[0]), f"stroke-width:{num(size(r[2]))}px") for r in some] + [(loop, "stroke-width:0px")])
        body += (f'<path class="k" style="animation-name:c{k}" d="{"".join(f"M{num(x)} {num(y)}h0" for x, y in dots)}" '
                 f'stroke="{ORANGE}" stroke-width="{num(size(960))}" stroke-linecap="round"/>')
    # Who is inside: a seat, a table, a person made of round limbs.
    limb = lambda pts, wide, colour: f'<path d="{line([cam(*p) for p in pts])}" stroke="{colour}" stroke-width="{num(wide * cam.k)}"/>'
    body += cam.box(.12, .3, .09, .32, .4, .42, "#8A5A3C") + cam.box(.78, .2, .72, .22, .62, .05, "#B98256") + cam.box(.86, .42, .09, .06, .1, .63, "#8A5A3C")
    style += during("sat", loop, [(sit - .35, grace - .2)], "opacity:1;transform:none", "opacity:0;transform:translateX(-18px)", .45) + ".sat{animation-name:sat}"
    far = "#BDB7A8"
    body += '<g class="k sat" fill="none" stroke-linecap="round" stroke-linejoin="round">'
    body += limb([(.30, .60, .60), (.62, .60, .60), (.66, .60, .16), (.76, .60, .14)], .13, far)
    body += limb([(.34, .62, 1.06), (.52, .64, .84), (.78, .58, .86)], .085, far)
    body += limb([(.28, .5, .62), (.32, .5, 1.04)], .25, PAPER) + limb([(.31, .5, .72), (.33, .5, .98)], .1, "#FFFFFF")
    body += limb([(.30, .42, .60), (.60, .42, .60), (.64, .42, .16), (.74, .42, .14)], .14, PAPER)
    body += limb([(.34, .38, 1.06), (.50, .36, .82), (.76, .44, .86)], .09, PAPER)
    hx, hy = cam(.37, .5, 1.36)
    body += f'<circle cx="{num(hx)}" cy="{num(hy)}" r="{num(.135 * cam.k)}" fill="{PAPER}"/><circle cx="{num(hx - 3)}" cy="{num(hy - 4)}" r="{num(.07 * cam.k)}" fill="#fff"/></g>'
    body += cam.box(.80, .42, .77, .02, .24, .17, "#CFD6D8") + cam.box(.74, .40, .77, .1, .28, .015, "#9AA3A6") + "</g>"
    # The outside: posts, a side panel with its sensor, the glass, the roof.
    body += cam.box(1, 0, .09, .04, 1.04, 1.98, shell, only=("right",))
    for i in range(7):
        body += cam.poly([(1.045, .16 + i * .115, .35), (1.045, .20 + i * .115, .35), (1.045, .20 + i * .115, 1.75), (1.045, .16 + i * .115, 1.75)], "#30383B", soft=0)
    for x in (-.045, 1.0):
        body += cam.box(x, -.045, .09, .045, .045, 1.98, "#2B3335")
    body += cam.poly([(.10, -.01, 2.07), (.34, -.01, 2.07), (.02, -.01, .9), (.0, -.01, 1.5)], "#fff", ' fill-opacity=".12"', 0) + cam.poly([(.44, -.01, 2.07), (.52, -.01, 2.07), (.10, -.01, .5), (.05, -.01, .62)], "#fff", ' fill-opacity=".10"', 0)
    body += cam.box(.86, -.07, .95, .03, .03, .32, PAPER)
    body += cam.box(-.06, -.06, 2.07, 1.12, 1.12, .11, shell)
    # The fan on the roof turns as fast as the firmware asks.
    turn, steps = 0, []
    for p, q in zip(visit, visit[1:]):
        steps.append((clock(p[0]), turn))
        turn += (clock(q[0]) - clock(p[0])) * p[3] * 6
    total = math.ceil(turn / 360) * 360
    style += frames("fan", loop, [(t, f"transform:rotate({num(v * total / turn, 0)}deg)") for t, v in steps[::5]] + [(marks[-1][1], f"transform:rotate({total}deg)"), (loop, f"transform:rotate({total}deg)")])
    body += (f'<g {cam.on((.5, .5, 2.18), (.01, 0, 0), (0, -.01, 0))}><circle r="36" fill="#0F1213"/><g class="k" style="animation-name:fan" fill="{PAPER}">'
             + "".join(f'<path transform="rotate({v})" d="M0 0C-16 -8 -18 -28 0 -32C10 -26 9 -12 0 0z"/>' for v in range(0, 360, 72))
             + f'</g><circle r="6" fill="{ORANGE}"/><circle r="36" fill="none" stroke="#3A4346" stroke-width="4"/></g>')

    # The gateway, at the other end of the CAN cable.
    gx, gy = (1.62, .1) if phone else (1.85, .18)
    s0, s1 = cam(1.05, .25, .3), cam(gx, gy + .15, .12)
    cable = f"M{num(s0[0])} {num(s0[1])}C{num(s0[0] + 24)} {num(s0[1] + 2)} {num(s0[0] + 8)} {num(s1[1] + 2)} {num(s1[0])} {num(s1[1])}"
    body += cam.shadow(gx, gy, .4, .3, .2, dark=.16) + f'<path d="{cable}" fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>'
    style += "@keyframes bit{to{stroke-dashoffset:-32}}.bit{animation:bit 1.6s linear infinite}"
    body += f'<path class="bit" d="{cable}" fill="none" stroke="{PAPER}" stroke-width="2.4" stroke-dasharray="7 25" stroke-linecap="round"/>'
    body += cam.box(gx, gy, 0, .42, .3, .2, "#2B3335")
    q = cam(gx + .34, gy + .24, .2)
    body += f'<path d="M{num(q[0])} {num(q[1])}v-{num(.36 * cam.k)}" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>'
    style += "@keyframes led{0%,45%{opacity:1}55%,95%{opacity:.25}to{opacity:1}}.led{animation:led 1.6s linear infinite}"
    for i in range(2):
        q = cam(gx + .08 + i * .09, gy - .01, .1)
        body += f'<circle class="{"led" if i else ""}" cx="{num(q[0])}" cy="{num(q[1])}" r="3.200" fill="{(ORANGE, "#7BE0A6")[i]}"/>'
    q = cam(gx + .2, gy, 0)
    if phone:
        body += text("gateway", q[0] + 34, q[1] - 6, 16.5, INK, "semi")
    else:
        body += text("gateway", q[0] + 47, q[1] - 10, 16.5, INK, "semi") + text("CAN bus", s0[0] + 48, s0[1] - 6, 16.5, INK, "semi")

    # What the firmware decides.
    words = [("Free", "Nobody inside", [(0, sit), (free, loop)]), ("Occupied", "Light on, fan follows the CO₂", [(sit, grace)]),
             ("Grace", "Waits 30 s, they may return", [(grace, purge)]), ("Purge", "Fresh air for the next person", [(purge, free)])]
    x0, x1 = (20, 360) if phone else (424, 832)
    for i, (word, why, spans) in enumerate(words):
        style += during(f"s{i}", loop, spans, fade=.01)
        body += f'<g class="k" style="animation-name:s{i}"{"" if i == 1 else HIDE}>'
        if phone:
            body += display(word, 212, 52, 31, INK) + "".join(text(l, 213, 78 + 21 * n, 16.5, INK, "semi") for n, l in enumerate(wrap(why, 150, 16.5, "semi")))
        else:
            body += display(word, x0 - 2, 62, 42, INK) + text(why, x0, 90, 18, INK, "semi")
        body += "</g>"
    shown = [visit[0]]
    for r in visit[1:]:
        if abs(r[2] - shown[-1][2]) >= 38 or r[3] == 80 and shown[-1][3] != 80 or r[3] == 0 and shown[-1][3] != 0:
            shown.append(r)
    best = max(range(len(shown)), key=lambda i: shown[i][2] if shown[i][1] == "occupied" else 0)
    for i, r in enumerate(shown):
        spans = [(clock(r[0]) if i else 0, clock(shown[i + 1][0]) if i + 1 < len(shown) else loop)]
        style += during(f"r{i}", loop, spans, fade=.01)
        body += f'<g class="k" style="animation-name:r{i}"{"" if i == best else HIDE}>'
        body += display(str(r[2]), 212, 158, 27, INK) + display(f"{r[3]}%", 306, 158, 27, INK) if phone else display(str(r[2]), 745, 58, 29, INK, 1) + display(f"{r[3]}%", x1, 58, 29, INK, 1)
        body += "</g>"
    if phone:
        body += text("ppm CO₂", 213, 179, 16, INK, "semi") + text("fan", 307, 179, 16, INK, "semi")
    else:
        body += text("ppm CO₂", 745, 82, 16, INK, "semi", 1) + text("fan", x1, 82, 16, INK, "semi", 1)

    # The curve of the visit.
    top, bottom = (296, 396) if phone else (134, 262)
    X = lambda t: x0 + clock(t) / marks[-1][1] * (x1 - x0 - 46)
    Y = lambda ppm: bottom - (ppm - 600) / 400 * (bottom - top)
    for ppm in (800, 700):
        body += f'<path d="M{x0} {num(Y(ppm))}H{x1 - 34}" stroke="{INK}" stroke-width="2" stroke-dasharray=".1 7" stroke-linecap="round" opacity=".6"/>' + text(str(ppm), x1, Y(ppm) + 5.5, 16, INK, "semi", 1)
    curve = line([(X(r[0]), Y(r[2])) for r in visit[::4]])
    width = x1 - x0 - 38  # its right edge follows the dot
    style += frames("cut", loop, [(0, f"transform:translateX(-{width - 8}px)"), (marks[-1][1], "transform:none"), (loop, "transform:none")])
    pts = [(clock(r[0]), X(r[0]) - x0, Y(r[2]) - bottom) for r in visit[::6]] + [(loop, X(visit[-1][0]) - x0, Y(visit[-1][2]) - bottom)]
    style += frames("dot", loop, [(t, f"transform:translate({num(x)}px,{num(y)}px)") for t, x, y in pts])
    still = visit[80]
    body += (f'<clipPath id="cut"><rect class="k" style="animation-name:cut" x="{x0 - 8}" y="{top - 20}" width="{width}" height="{bottom - top + 40}"/></clipPath>'
             f'<path id="cv" d="{curve}" fill="none" stroke="{INK}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" clip-path="url(#cut)"/>'
             f'<path d="{curve}" fill="none" stroke="{INK}" stroke-opacity=".2" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>'
             f'<g transform="translate({x0} {bottom})"><circle class="k" style="animation-name:dot" transform="translate({num(X(still[0]) - x0)} {num(Y(still[2]) - bottom)})" '
             f'r="9" fill="{PAPER}" stroke="{INK}" stroke-width="5"/></g>')
    cap = bottom + 28
    body += text("sits down", X(first["occupied"]) - 6, cap, 16, INK, "semi") + text("leaves", X(first["grace"]), cap, 16, INK, "semi", .5)
    return style, body


def rover(cam, spin, colour):
    """A tracked robot, 245 x 225 mm, seen by the camera with its nose at `spin` degrees."""
    c, s = math.cos(math.radians(spin)), math.sin(math.radians(spin))
    at = lambda x, y, z: (x * c - y * s, x * s + y * c, z)
    out = cam.shadow(-122, -112, 245, 225, 95, spin=spin)
    parts = []
    for side in (-1, 1):
        y = 68 if side > 0 else -112
        t = cam.box(-122, y, 6, 245, 44, 62, "#1A1E20", spin, soft=5)
        n = (-s * side, c * side, 0)
        if cam.faces_us(n):
            edge = y + 44 + 2 if side > 0 else y - 2
            for x, z, r in ((-92, 37, 23), (92, 37, 23), (-32, 26, 13), (0, 26, 13), (32, 26, 13)):
                ring = [cam(*at(x + r * math.cos(a), edge, z + r * math.sin(a))) for a in (i * math.pi / 6 for i in range(12))]
                t += f'<path d="{line(ring)}z" fill="{"#8E999D" if r > 20 else "#566064"}"/>'
        parts.append((cam.depth(*at(0, y + 22, 30)), t))
    parts.append((cam.depth(*at(0, 0, 40)), cam.box(-108, -66, 26, 216, 132, 52, colour, spin, soft=3)))
    out += "".join(p for _, p in sorted(parts, key=lambda p: -p[0]))
    out += cam.box(-70, -44, 84, 104, 88, 8, "#1D6B52", spin) + cam.box(-34, -16, 92, 34, 34, 8, "#14181A", spin, soft=.5)
    # A white mark says where the nose is.
    out += cam.poly([at(62, -30, 80), at(96, 0, 80), at(62, 30, 80)], "#FFFFFF")
    foot, tip = cam(*at(-88, 40, 78)), cam(*at(-88, 40, 210))
    return out + f'<path d="{line([foot, tip])}" stroke="{INK}" stroke-width="3.400" stroke-linecap="round"/><circle cx="{num(tip[0])}" cy="{num(tip[1])}" r="3.600" fill="{INK}"/>'


def scene_rovers():
    """The end of one run of the simulator: the drive of A, the radio frames and their fate, the drive of B."""
    loop, d = 14, DATA["rovers"]
    lime = "#C9E265"
    cam, here = Camera(14, 46, .232, -216, 252), Camera(14, 46, .232, 0, 0)
    style = f".k{{animation:{loop}s linear -12.3s infinite both}}.p{{animation-timing-function:step-end}}"
    body = f'<rect width="{W}" height="{H}" fill="{lime}"/>'
    grid = "".join(line([cam(500 * i, -2500), cam(500 * i, 3500)]) for i in range(-3, 9)) + "".join(line([cam(-1500, 500 * j), cam(4500, 500 * j)]) for j in range(-5, 7))
    body += f'<path d="{grid}" stroke="{INK}" stroke-opacity=".13" stroke-width="2"/>'
    e = [float(v) for v in d["end"]]
    a = d["a"] + [[e[0], e[1], e[2]]]
    b = [[-500, 0, 0]] + d["b"] + [[e[3], e[4], e[5]]]
    times = dict(a=(.2, 4.6), b=(6.4, 12))
    colour, shown = dict(a=ORANGE, b="#FFFFFF"), {}
    for who, pts in (("b", b), ("a", a)):
        t0, t1 = times[who]
        pts = pts[next(i for i, p in enumerate(pts) if cam(p[0], p[1])[0] > -45):]  # what the picture can show
        xy = [cam(p[0], p[1]) for p in pts]
        far = [0]
        for p, q in zip(xy, xy[1:]):
            far.append(far[-1] + math.dist(p, q))
        at = [t0 + (t1 - t0) * i / (len(pts) - 1) for i in range(len(pts))]
        place = lambda i: f"transform:translate({num(xy[i][0])}px,{num(xy[i][1])}px)"
        style += frames(f"{who}m", loop, [(0, place(0))] + [(at[i], place(i)) for i in range(len(pts))] + [(loop, place(len(pts) - 1))])
        style += frames(f"{who}l", loop, [(0, f"stroke-dashoffset:{num(far[-1])}")]
                        + [(at[i], f"stroke-dashoffset:{num(far[-1] - far[i])}") for i in range(len(pts))] + [(loop, "stroke-dashoffset:0")])
        body += f'<path class="k" style="stroke-dasharray:{num(far[-1])};animation-name:{who}l" d="{line(xy)}" fill="none" stroke="{INK if who == "a" else "#FFFFFF"}" stroke-width="{4 if who == "a" else 4.5}" stroke-linejoin="round"/>'
        # One drawing for every 9 degrees; only the right one is visible.
        turn = [round(math.degrees(p[2]) / 9) * 9 for p in pts]
        shown[who] = f'<g class="k" style="animation-name:{who}m" transform="translate({num(xy[-1][0])} {num(xy[-1][1])})">'
        for v in sorted(set(turn)):
            steps = [(0, turn[0] == v)] + [(at[i], turn[i] == v) for i in range(len(pts))]
            steps = [s for i, s in enumerate(steps) if i == 0 or s[1] != steps[i - 1][1]]
            name = f"{who}{v}".replace("-", "n")
            style += frames(name, loop, [(t, f"opacity:{int(on)}") for t, on in steps] + [(loop, f"opacity:{int(turn[-1] == v)}")])
            shown[who] += f'<g class="k p" style="animation-name:{name}"{"" if v == turn[-1] else HIDE}>{rover(here, v, colour[who])}</g>'
        shown[who] += "</g>"
    # The distance, on the floor.
    y = -300
    p, q = cam(e[3], y), cam(e[0], y)
    style += during("cm", loop, [(12, loop)])
    assert round(e[6] / 10) == 51
    body += (f'<g class="k" style="animation-name:cm"><path d="{line([p, q])}{line([cam(e[3], y - 50), cam(e[3], y + 50)])}{line([cam(e[0], y - 50), cam(e[0], y + 50)])}" stroke="{INK}" stroke-width="2.6" stroke-linecap="round"/>'
             + text("51 cm", (p[0] + q[0]) / 2 + 8, (p[1] + q[1]) / 2 + 24, 19, INK, "semi", .5) + "</g>")
    body += shown["a"] + shown["b"]
    # The path crosses the air towards B, which is still outside the picture. Lost and damaged frames fall.
    ax, ay = cam(e[0] - 88, e[1] + 40, 210)
    for i, (_, _, fate) in enumerate(d["radio"]):
        t, ok = 4.7 + i * .07, fate == "arrived"
        dx, dy = (-ax - 20, 34) if ok else (-ax * .5, 14)
        style += frames(f"f{i}", loop, [(0, "opacity:0;transform:none"), (t, "opacity:0;transform:none"), (t + .02, "opacity:1;transform:none"),
                                        (t + (.9 if ok else .5), f"opacity:1;transform:translate({num(dx)}px,{dy}px)"),
                                        (t + (.92 if ok else 1), f"opacity:0;transform:translate({num(dx * (1 if ok else 1.1))}px,{dy + (0 if ok else 50)}px)"), (loop, "opacity:0;transform:none")])
        body += f'<rect class="k" style="animation-name:f{i}" x="{num(ax - 5)}" y="{num(ay - 5)}" width="10" height="10" rx="2.500" fill="{INK if ok else "#D2331A"}" opacity="0"/>'
    style, t = says([("The first robot drives", [(0, 4.7)]), ("It sends its path by radio", [(4.7, 6.8)]), ("The second one drives it again", [(6.8, 12)]), ("It stops just behind the first", [(12, loop)])],
                    loop, style, 20, 36, 20, INK, 3)
    return style, body + t


def scene_piano():
    """The board, its eight plates and a finger. The frequencies are the ones noted on the board."""
    loop = 12
    teal, copper, glow = "#0F6A6C", "#D9824A", "#FFC08A"
    notes = [("G", 4, 15500, 9815), ("A", 5, 15254, 9812), ("B", 6, 15081, 9822)]
    cam = Camera(-13, 44, 1.96, 34, 214)
    style = f".k{{animation:{loop}s {EASE} -1.7s infinite both}}@keyframes go{{to{{transform:translateX(-31px)}}}}.go{{animation:go 1.8s linear infinite}}"
    body = f'<rect width="{W}" height="{H}" fill="{teal}"/>'
    body += cam.shadow(0, 0, 166, 92, 10, dark=.3) + cam.box(0, 0, 4, 166, 92, 4, "#191E20", soft=3)
    flat = lambda x, y, dx, dy, colour, z=8.2, extra="": cam.poly([(x, y, z), (x + dx, y, z), (x + dx, y + dy, z), (x, y + dy, z)], colour, extra, 2)
    left, pitch, wide, deep = 6, 19.6, 16, 46
    # Traces, from each plate to the switch, then the oscillator and the STM32 board.
    for i in range(8):
        x, tx = left + i * pitch + wide / 2, 58 + i * 3
        body += f'<path d="{line([cam(x, 5 + deep, 8.2), cam(x, 56 + abs(i - 3.5) * 1.1, 8.2), cam(tx, 56 + abs(i - 3.5) * 1.1, 8.2), cam(tx, 68, 8.2)])}" fill="none" stroke="{copper}" stroke-width="1.700" stroke-linejoin="round"/>'
    body += "".join(cam.box(56 + i * 3.4, y, 8, 1.4, 3, 1, "#C9CFD1", soft=0) for i in range(8) for y in (65, 78)) + cam.box(54, 68, 8, 28, 10, 5, "#0B0D0E")
    body += cam.box(92, 70, 8, 13, 9, 4, "#0B0D0E") + cam.box(22, 70, 8, 9, 9, 9, "#3E6DB0") + cam.box(36, 72, 8, 6, 4, 3, "#C9A15A")
    body += f'<path d="{line([cam(82, 73, 8.2), cam(92, 73, 8.2)])}{line([cam(105, 74, 8.2), cam(114, 74, 8.2)])}" stroke="{copper}" stroke-width="1.700"/>'
    body += cam.box(113, 61, 8, 50, 25, 8, "#262C2E") + cam.box(113, 61, 16, 50, 25, 2, "#F1EFE9") + cam.box(130, 68, 18, 11, 11, 2.5, "#0B0D0E", soft=.5) + cam.box(157, 69, 18, 9, 9, 4, "#AEB7BA")
    body += "".join(f'<circle cx="{num(p[0])}" cy="{num(p[1])}" r="1.300" fill="{copper}"/>' for p in (cam(116 + i * 3.6, y, 18) for i in range(12) for y in (63, 84)))
    # The plates.
    for i, n in enumerate("CDEFGABC"):
        x = left + i * pitch
        body += flat(x, 5, wide, deep, copper)
        hit = next((k for k, v in enumerate(notes) if v[1] == i), None)
        if hit is not None:
            style += during(f"p{hit}", loop, [(hit * 4 + .7, hit * 4 + 3.4)], fade=.22)
            body += f'<g class="k" style="animation-name:p{hit}"{"" if hit == 0 else HIDE}>{flat(x, 5, wide, deep, glow)}</g>'
        body += f'<g {cam.on((x + wide / 2, 41, 8.4), (1, 0, 0), (0, -1, 0))}>' + text(n, 0, 3, 11.5, INK, "display", .5) + "</g>"
    # The finger stays above the plate; its shadow says how far.
    steps, dark = [(0, 4, 0)], []
    for k, n in enumerate(notes):
        steps += [(4 * k + .25, n[1], 0), (4 * k + .75, n[1], 1), (4 * k + 3.4, n[1], 1), (4 * k + 3.9, n[1], 0)]
    steps += [(loop, 4, 0)]
    spot = lambda i: cam(left + i * pitch + wide / 2, 20, 8)
    style += frames("fg", loop, [(t, f"transform:translate({num(spot(i)[0])}px,{num(spot(i)[1] - (4 if low else 74))}px)") for t, i, low in steps])
    style += frames("sh", loop, [(t, f"transform:translate({num(spot(i)[0] + (3 if low else 16))}px,{num(spot(i)[1] + (1 if low else 3))}px) scale({1 if low else 1.5});opacity:{.5 if low else .14}") for t, i, low in steps])
    x, y = spot(4)
    body += f'<ellipse class="k" style="animation-name:sh" transform="translate({num(x + 3)} {num(y + 1)})" rx="17" ry="10" opacity=".5"/>'
    body += (f'<linearGradient id="sk"><stop stop-color="#F7CDB0"/><stop offset=".45" stop-color="#EDB894"/><stop offset="1" stop-color="#B97B58"/></linearGradient>'
             f'<g class="k" style="animation-name:fg" transform="translate({num(x)} {num(y - 4)})"><g transform="rotate(-16)"><path d="M-15 190V6a15 15 0 0 1 30 0V190z" fill="url(#sk)"/>'
             f'<path d="M-8.500 7V0a8.500 8.500 0 0 1 17 0v7q-8.500 5 -17 0z" fill="#FBE3D3"/><path d="M-7 32q7 4 14 0M-6 38q6 3 12 0" fill="none" stroke="#9C6344" stroke-width="1.800" stroke-linecap="round"/></g></g>')
    # What the STM32 hears: a wave that gets longer.
    wave = "M0 52" + "q7.750 -17 15.500 0t15.500 0" * 30
    ratio = notes[0][2] / notes[0][3]
    style += during("wv", loop, [(4 * k + .7, 4 * k + 3.4) for k in range(3)], f"transform:scaleX({num(ratio, 3)})", "transform:none", .25)
    body += f'<g class="k" style="animation-name:wv" transform="scale({num(ratio, 3)} 1)"><path class="go" d="{wave}" transform="translate(0 8)" fill="none" stroke="{PAPER}" stroke-width="2.400" stroke-opacity=".9"/></g>'
    for k, (n, _, away, on) in enumerate(notes):
        style += during(f"n{k}", loop, [(4 * k + .7, 4 * k + 3.4)], fade=.01)
        body += f'<g class="k" style="animation-name:n{k}"{"" if k == 0 else HIDE}>' + text(f"Finger on {n}: {on:,} Hz", 20, 36, 20, PAPER, "semi") + "</g>"
        spans = [(4 * k - .6 if k else 0, 4 * k + .7)] + ([(11.4, loop)] if k == 0 else [])
        style += during(f"m{k}", loop, spans, fade=.01)
        body += f'<g class="k" style="animation-name:m{k}" opacity="0">' + text(f"Finger away from {n}: {away:,} Hz", 20, 36, 20, PAPER, "semi") + "</g>"
    return style, body


def scene_strip():
    """A colour, its six bytes, and the strip that takes it, from the controller to the reel."""
    loop, delay = 12, 2.9
    jobs = [("ff0000", "#FF3B26"), ("00ff88", "#19F58B"), ("0000ff", "#4A62FF")]
    style = f".k{{animation:{loop}s linear -{delay}s infinite both}}"
    body = f'<rect width="{W}" height="{H}" fill="#101317"/>'

    def hue(prop, name):
        steps = [(0, 2)] + [s for k in range(3) for s in ((4 * k + 1.1, k - 1), (4 * k + 1.3, k))] + [(loop, 2)]
        return frames(name, loop, [(t, f"{prop}:{jobs[c][1]}") for t, c in steps]) + f".{name}{{animation-name:{name}}}"
    style += hue("stroke", "hs") + hue("fill", "hf")
    cam = Camera(0, 34, 1, 86, 190)
    red = jobs[0][1]
    # The strip stands on its edge: a reel, then a long wavy tail.
    r, tall = 58, 26
    tail = [(r * math.sin(a), -r * math.cos(a)) for a in (math.radians(v) for v in range(-90, 1, 5))]
    tail += [(x, -r + 17 * math.sin((x + 0) / 236 * 2 * math.pi) * min(1, x / 60)) for x in range(6, 250, 4)]
    ground = lambda dy, z=0: line([cam(x, y + dy, z) for x, y in tail])
    body += '<filter id="b" x="-30%" y="-80%" width="160%" height="260%"><feGaussianBlur stdDeviation="16"/></filter>'
    body += f'<path class="k hs" d="{ground(-22)}" fill="none" stroke="{red}" stroke-width="42" opacity=".62" filter="url(#b)"/>'
    x, y = cam(0, 0, 0)
    body += f'<ellipse cx="{x}" cy="{num(y - tall * cam.cp)}" rx="{r}" ry="{num(r * cam.sp)}" fill="#1B2024"/>'
    for i in range(1, 6):
        q = r - i * 6.5
        body += f'<ellipse cx="{x}" cy="{num(y - tall * cam.cp)}" rx="{q}" ry="{num(q * cam.sp)}" fill="none" stroke="#3B444A" stroke-width="2"/>'
    body += f'<ellipse class="k hf" cx="{x}" cy="{num(y - tall * cam.cp)}" rx="{r}" ry="{num(r * cam.sp)}" fill="{red}" fill-opacity=".10"/>'
    body += f'<ellipse cx="{x}" cy="{num(y - tall * cam.cp)}" rx="17" ry="{num(17 * cam.sp)}" fill="#101317"/>'
    low, high = [cam(a, b, 0) for a, b in tail], [cam(a, b, tall) for a, b in tail]
    body += f'<path d="{line(low + high[::-1])}z" fill="#2A3136"/><path d="{line(high)}" fill="none" stroke="#5B666C" stroke-width="2"/>'
    far = [0]
    for p, q in zip(tail, tail[1:]):
        far.append(far[-1] + math.dist(p, q))
    n = 14
    for i in range(n):
        s = far[-1] * (i + .45) / n
        j = max(k for k in range(len(far)) if far[k] <= s)
        (ax, ay), (bx, by) = tail[j], tail[min(j + 1, len(tail) - 1)]
        L = math.dist((ax, ay), (bx, by)) or 1
        t = (s - far[j]) / L
        lag = f"animation-delay:{num(-delay + (n - i) * .05, 2)}s"
        body += (f'<g {cam.on((ax + (bx - ax) * t, ay + (by - ay) * t, tall / 2), ((bx - ax) / L, (by - ay) / L, 0), (0, 0, -1))}><rect x="-8.500" y="-8.500" width="17" height="17" rx="2.500" fill="#F4F1EA"/>'
                 f'<circle class="k hf" style="{lag}" r="6.200" fill="{red}"/><circle r="2.400" fill="#fff"/></g>')
    # The controller.
    end = tail[-1]
    body += cam.box(end[0] - 2, end[1] - 16, 0, 62, 34, 28, "#E4E1D8", soft=3)
    body += f'<g {cam.on((end[0] + 29, end[1] - 16.5, 10), (1, 0, 0), (0, 0, -1))}>' + text("L7161", 0, 2, 15, INK, "semi", .5) + "</g>"
    # The command and its frame.
    m = measure("00", 21, "mono")
    for k, (rgb, colour) in enumerate(jobs):
        style += during(f"j{k}", loop, [(4 * k, 4 * k + 4)], fade=.01)
        body += f'<g class="k" style="animation-name:j{k}"{"" if k == 0 else HIDE}>' + text(f"ledctl color {rgb}", 20, 38, 20, PAPER, "mono")
        for b in range(3):
            body += text(rgb[2 * b:2 * b + 2], 20 + (3 + b) * (m + 12), 72, 21, colour, "mono")
        body += "</g>"
    for b, v in enumerate(("55", "07", "01")):
        body += text(v, 20 + b * (m + 12), 72, 21, "#8A9498", "mono")
    # The frame flies to the controller.
    gx, gy = cam(end[0] + 28, end[1], 34)
    x = 20 + 6 * (m + 12)
    way = f"M{num(x)} 65H{num(gx - 14)}q14 0 14 14V{num(gy - 6)}"
    style += frames("go", loop, [s for k in range(3) for s in ((4 * k, "stroke-dashoffset:26"), (4 * k + .3, "stroke-dashoffset:26"), (4 * k + 1.05, "stroke-dashoffset:-240"), (4 * k + 3.99, "stroke-dashoffset:-240"))] + [(loop, "stroke-dashoffset:26")])
    body += (f'<path d="{way}" fill="none" stroke="#4A555B" stroke-width="2.400" stroke-dasharray=".1 7" stroke-linecap="round"/>'
             f'<path class="k" style="animation-name:go" d="{way}" fill="none" stroke="{PAPER}" stroke-width="4" stroke-dasharray="24 400" stroke-dashoffset="26" stroke-linecap="round"/>')
    return style, body


def scene_bulb():
    """One frame of the made-up example: 26 rings for 26 bytes. It runs over the floor and the bulb obeys."""
    one, loop = 4, 12
    lilac = "#B9A9FF"
    frame = bytes.fromhex("0bc0de0001002905f76acfa4c2ca7d13aa9d106089035904a381")
    cam = Camera(-22, 30, 1, 82, 196)
    style = f".k{{animation:{loop}s linear -2.9s infinite both}}"
    body = f'<rect width="{W}" height="{H}" fill="{lilac}"/>'
    jobs = [("red", "#FF4B33"), ("blue", "#2E56F5"), ("green", "#1FB768")]
    bx, by, turn = 294, 206, 2.2
    steps = [(0, jobs[2][1])] + [s for k in range(3) for s in ((k * one + turn, jobs[k - 1][1]), (k * one + turn + .3, jobs[k][1]))] + [(loop, jobs[2][1])]
    style += frames("glass", loop, [(t, f"fill:{c}") for t, c in steps]) + ".glass{animation-name:glass}"
    red = jobs[0][1]
    body += f'<radialGradient id="fl"><stop stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient><mask id="m"><ellipse cx="{bx}" cy="{by}" rx="200" ry="104" fill="url(#fl)"/></mask>'
    body += f'<g mask="url(#m)"><rect class="k glass" width="{W}" height="{H}" fill="{red}" fill-opacity=".75"/></g>'
    # The frame, on the floor.
    sx, sy = 84, 186
    style += f"@keyframes ring{{0%{{r:20px;opacity:0}}5%{{opacity:.9}}70%{{opacity:.9}}86%,to{{r:480px;opacity:0}}}}.r{{animation:ring {one}s linear infinite both}}"
    body += f'<linearGradient id="up" x1="0" y1="0" x2="0" y2="1"><stop offset=".20" stop-color="#000"/><stop offset=".42" stop-color="#fff"/></linearGradient><mask id="sky"><rect width="{W}" height="{H}" fill="url(#up)"/></mask>'
    body += f'<g mask="url(#sky)"><g transform="translate({sx} {sy}) scale(1 {num(cam.sp, 3)})" fill="none" stroke="{INK}">'
    for i, b in enumerate(frame):
        body += f'<circle class="r" style="animation-delay:{num(-2.9 + i * .046, 2)}s" r="{num(330 - i * 6.6)}" stroke-width="{num(.8 + b / 255 * 3.6)}" opacity=".9"/>'
    body += "</g></g>"
    # The computer.
    body += cam.shadow(-34, -24, 74, 50, 5, dark=.22) + cam.box(-34, -24, 0, 74, 50, 4, "#D8D5CC", soft=3)
    body += cam.poly([(-27, -4, 4.3), (33, -4, 4.3), (33, 17, 4.3), (-27, 17, 4.3)], "#6E777B", soft=2)
    lid = lambda u, v: (-34 + 74 * u, 26 + 16 * v, 4 + 47 * v)
    body += cam.poly([lid(0, 0), lid(1, 0), lid(1, 1), lid(0, 1)], "#C6C3BA", soft=4) + cam.poly([lid(.05, .08), lid(.95, .08), lid(.95, .93), lid(.05, .93)], "#14181A", soft=1)
    for k, (name, colour) in enumerate(jobs):
        style += during(f"j{k}", loop, [(one * k, one * k + one)], fade=.01)
        body += f'<g class="k" style="animation-name:j{k}"{"" if k == 0 else HIDE}>' + cam.poly([lid(.3, .28), lid(.7, .28), lid(.7, .74), lid(.3, .74)], colour, soft=5)
        body += text(f"The computer sends “{name}”", 20, 36, 20, INK, "semi") + "</g>"
    # The bulb, in its holder.
    body += (f'<radialGradient id="g3" cx=".34" cy=".28" r=".85"><stop stop-color="#fff" stop-opacity=".95"/><stop offset=".22" stop-color="#fff" stop-opacity=".28"/><stop offset=".6" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".38"/></radialGradient>'
             f'<linearGradient id="mt"><stop stop-color="#9BA5A9"/><stop offset=".3" stop-color="#F3F5F5"/><stop offset="1" stop-color="#5D676B"/></linearGradient>')
    body += f'<ellipse cx="{bx + 16}" cy="{by + 6}" rx="58" ry="24" fill="#000" fill-opacity=".22"/>'
    stand = Camera(0, 30, 1, bx, by)
    body += stand.drum(0, 0, 0, 44, 9, "#23292B", uid="s1") + stand.drum(0, 0, 9, 25, 24, "#2F3739", uid="s2")
    body += f'<path d="M{bx - 18} {by - 52}h36v20a18 8 0 0 1 -36 0z" fill="url(#mt)"/><path d="M{bx - 18} {by - 46}q18 9 36 0M{bx - 18} {by - 38}q18 9 36 0" fill="none" stroke="#6A7478" stroke-width="2"/>'
    shape = f"M{bx - 20} {by - 50}C{bx - 21} {by - 68} {bx - 47} {by - 78} {bx - 47} {by - 111}a47 47 0 0 1 94 0C{bx + 47} {by - 78} {bx + 21} {by - 68} {bx + 20} {by - 50}q-20 9 -40 0z"
    body += f'<path class="k glass" d="{shape}" fill="{red}"/><path d="{shape}" fill="url(#g3)"/>'
    return style, body


def scene_cold():
    """The battery change of the simulator's story: probe 37 stops, 204 starts, and the board has to understand."""
    loop, delay = 13, 11.6
    ice = "#BFE4EF"
    pts = DATA["cold"]  # [id, minutes from the battery change, degrees]
    before = [t for n, _, t in pts if n == 37][-1]
    after = next(t for n, m, t in pts if n == 204 and m >= 15)
    deg = lambda v: f"{v:.1f}°".replace("-", "−")
    style = f".k{{animation:{loop}s linear -{delay}s infinite both}}"
    body = f'<rect width="{W}" height="{H}" fill="{ice}"/><path d="M0 128H{W}V{H}H0z" fill="#A5D3E1"/>'
    off, back, sure = 3.4, 5.6, 9
    cam = Camera(-20, 20, 1.1, 24, 176)

    def fridge(x, food, door):
        w, d, h = 62, 50, 112
        s = cam.shadow(x, 0, w, d, h, dark=.13) + cam.box(x, 0, 0, w, d, h, "#F4F3EF", soft=3)
        s += cam.poly([(x + 5, -.2, 8), (x + w - 5, -.2, 8), (x + w - 5, -.2, h - 6), (x + 5, -.2, h - 6)], "#7FAFC0", soft=2)
        for i, colour in enumerate(food):
            row, col = divmod(i, 3)
            z = 12 + row * 24
            s += cam.box(x + 9 + col * 15.5, 2, z, 12, 1, (13, 17, 11)[(i + row) % 3], colour, only=("front",), soft=1.5)
        for z in (11, 35, 59):
            s += cam.poly([(x + 6, -.4, z), (x + w - 6, -.4, z), (x + w - 6, -.4, z - 1.6), (x + 6, -.4, z - 1.6)], "#EAF6FA", soft=0)
        return s + cam.box(x + w - 9, -3, 40, 2.4, 2.4, 34, "#59656A", soft=1)

    def probe(x, value, ident, extra=""):
        g = f'<g {cam.on((x + 31, -5, 87), (1, 0, 0), (0, 0, -1))}{extra}><rect x="-25" y="-17" width="50" height="35" rx="5" fill="#fff" stroke="#8DA0A8" stroke-width="1.200"/>'
        return g + (text(value, 0, -1.5, 15, INK, "semi", .5) + text(f"no. {ident}", 0, 13, 12.5, "#59656A", "semi", .5) if value else "") + "</g>"
    red, amber, green, blue = "#D25A45", "#E9B44C", "#5E9C6B", "#5C86B8"
    body += fridge(0, (red, amber, green, blue, red, amber), 1) + fridge(76, (blue, blue, red, green, amber, blue), 1)
    body += probe(0, "4.0°", "90")
    style += during("p0", loop, [(0, off)]) + during("p1", loop, [(off, back)], fade=.15) + during("p2", loop, [(back, loop)])
    body += f'<g class="k" style="animation-name:p0" opacity="0">{probe(76, deg(before), "37")}</g><g class="k" style="animation-name:p1" opacity="0">{probe(76, "", "")}</g>'
    # Radio: rings that leave the probe of the freezer.
    px, py = cam(76 + 31, -5, 87)
    style += "@keyframes u{0%{transform:scale(.16);opacity:0}15%{opacity:.9}to{transform:scale(1);opacity:0}}.u{animation:u 3.6s linear infinite both}" + during("tx", loop, [(0, off), (back, loop)]) + ".tx{animation-name:tx}"
    body += '<g class="k tx">' + "".join(f'<g transform="translate({num(px)} {num(py)})"><circle class="u" style="animation-delay:{num(-1.2 * i - .5)}s" r="150" transform="scale({num(.25 + .25 * i, 2)})" fill="none" stroke="#E2471A" stroke-width="4" opacity=".55"/></g>' for i in range(3)) + "</g>"
    body += f'<g class="k" style="animation-name:p2">{probe(76, deg(after), "204")}</g>'
    # The board: a small receiver with its screen and antenna.
    c2 = Camera(16, 24, 1.28, 214, 226)
    w, h = 128, 62
    body += c2.shadow(-4, -6, w + 10, 28, 40, dark=.18) + c2.box(-6, -8, 0, w + 12, 26, 7, "#E5B67C", soft=4)
    a, b = c2(w - 10, 8, h), c2(w - 10, 8, h + 54)
    body += f'<path d="{line([a, b])}" stroke="{INK}" stroke-width="8" stroke-linecap="round"/><path d="{line([c2(w - 10, 8, h - 4), c2(w - 10, 8, h + 7)])}" stroke="#E0A83E" stroke-width="9"/>'
    body += c2.box(0, 4, 7, w, 5, h, "#1E2527", soft=3)
    face = c2.on((0, 3.8, 7 + h), (1, 0, 0), (0, 0, -1))
    body += f'<g {face}><path d="' + "".join(f"M{6 + i * 6.1:.1f} 3.500h0M{6 + i * 6.1:.1f} {h - 3.5}h0" for i in range(20)) + f'" stroke="#E0A83E" stroke-width="2.600" stroke-linecap="round"/>'
    body += f'<rect x="7" y="8.500" width="92" height="45" rx="3" fill="#05080A" stroke="#3B464A" stroke-width="1.500"/><rect x="104" y="18" width="18" height="22" rx="2" fill="#C5CCCE"/>'
    lines = [("freezer_1", deg(before) + "C", "#7FD3F0", [(0, off + .6)]), ("freezer_1", "no signal", "#FF8A66", [(off + .6, back + .8)]),
             ("Who sent this?", "ID 204", "#FFD27A", [(back + .8, sure)]), ("freezer_1", deg(after) + "C", "#7FD3F0", [(sure, loop)])]
    for i, (one, two, colour, spans) in enumerate(lines):
        one = "new probe" if i == 2 else one
        style += during(f"o{i}", loop, spans, fade=.01)
        body += f'<g class="k" style="animation-name:o{i}"{"" if i == 3 else HIDE}>' + text(one, 13, 25, 14, "#C9D3D6", "semi") + text(two, 13, 45, 18, colour, "semi") + "</g>"
    body += "</g>"
    style, t = says([("Probe 37 is in the freezer", [(0, off)]), ("Its battery is changed", [(off, back)]), ("It comes back as number 204", [(back, sure)]), ("Recognised: it is still freezer_1", [(sure, loop)])],
                    loop, style, 20, 32, 19.5, INK, 3)
    return style, body + t


def scene_streams():
    """One camera, two streams: the large pictures are stored, only the small ones are opened and looked at."""
    wine, pink = "#6B1839", "#F3B8C6"
    cam = Camera(-12, 26, 1, 96, 134)
    style = ""
    body = f'<rect width="{W}" height="{H}" fill="{wine}"/>'
    wall = lambda x, y, z=0: cam.on((x, y, z), (1, 0, 0), (0, 0, -1))  # an upright sheet, facing us
    rnd, code = random.Random(4), ""
    for r in range(4):
        x = 10
        while x < 74:
            n = min(rnd.choice((4, 8, 12, 17)), 84 - x)
            code += f"M{x} {11 + r * 10}h{n}"
            x += n + 6

    def yard(w, walker):
        """Somebody in a yard, 16:9."""
        h, u = w * 9 / 16, w / 116
        p = (f'<rect width="{num(w)}" height="{num(h)}" rx="{num(max(2, 5 * u))}" fill="{ice}"/><path d="M0 {num(h * .7)}H{num(w)}V{num(h - 4 * u)}q0 {num(4 * u)} -{num(4 * u)} {num(4 * u)}H{num(4 * u)}q-{num(4 * u)} 0 -{num(4 * u)} -{num(4 * u)}z" fill="#6FA66B"/>'
             f'<path d="M{num(20 * u)} {num(h * .74)}v-{num(17 * u)}" stroke="#5E3B28" stroke-width="{num(4 * u)}"/><circle cx="{num(20 * u)}" cy="{num(h * .36)}" r="{num(12 * u)}" fill="#2F6B46"/>')
        return p + (f'<path d="M{num(64 * u)} {num(h * .5)}v{num(17 * u)}" stroke="{INK}" stroke-width="{num(10 * u)}" stroke-linecap="round"/>' if walker else "")
    ice = "#BFE4EF"
    big, small = 92, 23  # 2560 is four times 640
    body += f'<defs><g id="big"><path d="M3 {num(big * 9 / 16 + 1)}h{big}l26 9h-{big}z" fill="#000" fill-opacity=".2"/><rect width="{big}" height="{num(big * 9 / 16)}" rx="5" fill="{pink}"/><path d="{code}" stroke="{wine}" stroke-width="3.600" stroke-linecap="round" stroke-opacity=".55"/></g><g id="tiny">{yard(small, True)}</g></defs>'
    slide = lambda d: "translate({}px,{}px)".format(*(num(a - b, 2) for a, b in zip(cam(d, 0), cam(0, 0))))
    style += f"@keyframes a{{to{{transform:{slide(118)}}}}}.a{{animation:a 5s linear infinite}}@keyframes b{{to{{transform:{slide(40)}}}}}.b{{animation:b 1.8s linear infinite}}"
    rail = lambda y, x0, x1: f'<path d="{line([cam(x0, y), cam(x1, y)])}" stroke="{pink}" stroke-opacity=".3" stroke-width="3" stroke-linecap="round"/>'
    # The recorder, a box with two disks, far; the large pictures go in.
    body += rail(40, 0, 230) + '<g class="a">' + "".join(f'<use href="#big" {wall(-105 + 118 * i, 40, big * 9 / 16)}/>' for i in range(-1, 3)) + "</g>"
    body += cam.shadow(214, 14, 76, 60, 74, dark=.25) + cam.box(214, 14, 0, 76, 60, 78, "#2A3033", soft=3)
    style += "@keyframes led{0%,40%{opacity:1}50%,90%{opacity:.25}to{opacity:1}}.led{animation:led 1.2s linear infinite}"
    body += f'<g {wall(214, 13.5, 78)}>'
    for i in range(2):
        body += f'<rect x="{8 + i * 31}" y="9" width="28" height="60" rx="3" fill="#15191B" stroke="#475155" stroke-width="1.500"/><circle class="led" style="animation-delay:-{i * .5}s" cx="{22 + i * 31}" cy="60" r="2.600" fill="{ORANGE}"/><path d="M{14 + i * 31} 18h16M{14 + i * 31} 24h16" stroke="#475155" stroke-width="2"/>'
    body += "</g>"
    # The detector, near: it opens the small pictures.
    body += rail(-70, -20, 170) + f'<clipPath id="near"><path d="M0 120H{num(cam(172, -70)[0])}V{H}H0z"/></clipPath><g clip-path="url(#near)"><g class="b">' + "".join(f'<use href="#tiny" {wall(-60 + 40 * i, -70, small * 9 / 16 + 3)}/>' for i in range(-1, 7)) + "</g></g>"
    body += cam.shadow(168, -78, 122, 14, 74, dark=.25) + cam.box(200, -84, 0, 56, 26, 4, "#2A3033", soft=2) + cam.box(166, -76, 8, 124, 6, 74, "#14181A", soft=4)
    style += "@keyframes walk{from{transform:translateX(0)}to{transform:translateX(40px)}}.walk{animation:walk 5s cubic-bezier(.45,0,.55,1) infinite alternate}@keyframes leg{from{transform:rotate(-20deg)}to{transform:rotate(20deg)}}"
    style += ".l1{animation:leg .55s ease-in-out infinite alternate}.l2{animation:leg .55s ease-in-out infinite alternate-reverse}"
    body += (f'<g {wall(170, -76.5, 78)}>{yard(116, False)}<g class="walk"><g transform="translate(50 29)" stroke="{INK}" stroke-linecap="round"><circle cy="-6" r="4.600" fill="{INK}" stroke="none"/><path d="M0 3v9" stroke-width="7.500"/>'
             f'<g transform="translate(0 14)"><path class="l1" d="M0 0v11" stroke-width="3.600"/><path class="l2" d="M0 0v11" stroke-width="3.600"/></g></g>'
             f'<rect x="38" y="14" width="24" height="44" rx="3" fill="none" stroke="{ORANGE}" stroke-width="3.600"/></g></g>')
    # The camera, on its arm.
    body += (f'<linearGradient id="cy" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#fff"/><stop offset=".5" stop-color="#E9E6DE"/><stop offset="1" stop-color="#8F8A80"/></linearGradient>'
             f'<path d="M-4 128H30" stroke="#C9C4B8" stroke-width="13"/><path d="M24 128V104" stroke="#AFA99C" stroke-width="13" stroke-linecap="round"/><rect x="-6" y="106" width="12" height="44" rx="4" fill="#E9E6DE"/>'
             f'<g transform="translate(24 80) rotate(9)"><path d="M-34 -27H54a16 27 0 0 1 0 54H-34a16 27 0 0 1 0 -54z" fill="url(#cy)"/><path d="M-42 -31H72l-6 8H-42z" fill="#fff"/><ellipse cx="54" rx="16" ry="27" fill="#2A3033"/><ellipse cx="56" rx="12" ry="21" fill="#0B0D0E"/>'
             f'<ellipse cx="58" rx="7.500" ry="13" fill="#27408F"/><ellipse cx="56" cy="-5" rx="2.600" ry="4" fill="#fff"/><circle class="led" cx="57" cy="20" r="2.400" fill="{ORANGE}"/></g>')
    body += text("Large pictures: stored", 392, 30, 18.5, PAPER, "semi", 1) + text("Small ones: analysed", 20, 228, 18.5, PAPER, "semi")
    return style, body


def scene_office(phone=False):
    """Stock, invoices and staff meet on one screen. A drawing with invented amounts, not a picture of the application."""
    loop = 10
    sun = "#FFC22E"
    w, h = (380, 330) if phone else (860, 300)
    style = f".k{{animation:{loop}s {EASE} -6.5s infinite both}}"
    body = f'<rect width="{w}" height="{h}" fill="{sun}"/>'
    # Stock: boxes on a shelf. One leaves.
    cam = Camera(-24, 24, .92, 26, 176) if phone else Camera(-24, 24, 1.3, 56, 244)
    cols, card_board = (4, "#C98B52") if phone else (6, "#C98B52")
    wide = 32 * cols + 8
    body += cam.shadow(0, 0, wide, 40, 120, dark=.12)
    for z in (0, 58):
        body += cam.box(0, 0, z, wide, 40, 6, "#2A3033", soft=2)
        for i in range(cols):
            t = cam.box(6 + 32 * i, 6, z + 6, 27, 27, 26 if (i + z) % 3 else 38, (card_board, "#E8E3D7", card_board, ORANGE)[(i + z // 29) % 4], soft=2)
            if z and i == cols - 1:
                style += frames("sold", loop, [(0, "transform:none;opacity:1"), (1.4, "transform:none;opacity:1"), (2.4, "transform:translateY(-40px);opacity:0"), (8.8, "transform:translateY(-40px);opacity:0"), (9.4, "transform:none;opacity:1"), (loop, "transform:none;opacity:1")])
                t = f'<g class="k" style="animation-name:sold" opacity="0">{t}</g>'
            body += t
    # Invoices: a printer.
    c2 = Camera(-24, 24, .9, 40, 290) if phone else Camera(-24, 24, 1.3, 676, 176)
    body += c2.shadow(0, 0, 76, 50, 30, dark=.12) + c2.box(0, 0, 0, 76, 50, 30, "#2A3033", soft=4)
    x, y = c2(38, 25, 30)
    style += frames("print", loop, [(0, "transform:translateY(90px)"), (2.6, "transform:translateY(90px)"), (4.4, "transform:none"), (8.8, "transform:none"), (9.5, "transform:translateY(90px)"), (loop, "transform:translateY(90px)")])
    body += (f'<g transform="translate({num(x)} {num(y)}) scale({c2.k})"><path d="M-29 -6h58v7h-58z" fill="{INK}"/><clipPath id="slot"><path d="M-40 -110H40V-3H-40z"/></clipPath><g clip-path="url(#slot)"><g class="k" style="animation-name:print">'
             f'<path d="M-24 0V-76H24V0z" fill="#fff"/><path d="M-16 -62h18M-16 -48h32M-16 -37h32M-16 -26h20" stroke="{INK}" stroke-opacity=".4" stroke-width="4" stroke-linecap="round"/></g></g></g>')
    # Staff: three people.
    c3 = Camera(-24, 24, .8, 262, 300) if phone else Camera(-24, 24, 1.1, 664, 262)
    for i, colour in enumerate((ORANGE, PAPER, "#2E7D6B")):
        x, y = c3(i * 44, 0, 0)
        k = c3.k
        body += f'<g transform="translate({num(x)} {num(y)}) scale({k})"><ellipse cx="7" cy="1" rx="22" ry="8" fill="#000" fill-opacity=".14"/><path d="M-15 0V-22a15 15 0 0 1 30 0V0a15 6 0 0 1 -30 0z" fill="{colour}"/><path d="M5 -35a15 15 0 0 1 10 13V0a15 6 0 0 1 -10 4z" fill="#000" fill-opacity=".16"/><circle cy="-46" r="11.500" fill="#8A5A3C"/></g>'
    # The one place: a screen.
    c4 = Camera(-24, 24, .84, 196, 150) if phone else Camera(-24, 24, 1.22, 368, 206)
    body += c4.shadow(0, 0, 170, 12, 122, dark=.14) + c4.box(60, -10, 0, 50, 34, 4, "#2A3033", soft=2) + c4.box(78, 4, 4, 14, 6, 20, "#2A3033", soft=1) + c4.box(0, 0, 14, 170, 7, 112, "#14181A", soft=5)
    body += f'<g {c4.on((6, -.5, 120), (1, 0, 0), (0, 0, -1))}><rect width="158" height="100" rx="3" fill="#fff"/><path d="M0 33.500H158M0 66.500H158" stroke="#DAD6CB" stroke-width="1.500"/>'
    for i, (name, a, b, t) in enumerate((("Stock", "61", "60", 2.2), ("Invoices", "8", "9", 4.4), ("Staff", "3", "3", 5))):
        yy = 23 + 33 * i
        body += text(name, 9, yy, 18, INK, "semi")
        style += during(f"a{i}", loop, [(0, t), (9.2, loop)], fade=.01) + during(f"b{i}", loop, [(t, 9.2)], fade=.01)
        body += f'<g class="k" style="animation-name:a{i}" opacity="0">{text(a, 149, yy, 19, INK, "display", 1)}</g><g class="k" style="animation-name:b{i}">{text(b, 149, yy, 19, "#D9480F" if a != b else INK, "display", 1)}</g>'
    return style, body + "</g>"


# ---------------------------------------------------------------- cards
def film(name, theme, w, h):
    """If src/pictures/<name>-<theme>.webp exists, it takes the place of the drawing (<name>-<theme>-still.webp when motion is
    reduced). It goes inside the card, because GitHub doesn't let a picture load another one: keep it under 300 KB."""
    def image(end, cls):
        f = SRC / "pictures" / f"{name}-{theme}{end}.webp"
        data = f'data:image/webp;base64,{base64.b64encode(f.read_bytes()).decode()}' if f.exists() else ""
        return data and f'<image class="{cls}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice" href="{data}"/>'
    moving = image("", "mv")
    still = image("-still", "st")
    return moving and ("@media (prefers-reduced-motion:reduce){.mv{display:none}}" if still else "", still + moving)


def card(name, scene, title, words, langs, state, side=None, tall=False):
    """A project. side: None for the full width, 0 left, 1 right. On a phone, everything is full width."""
    kind, status = state
    for phone in (False, True):
        if phone:
            w, total, x0 = 400, 400, 0
        elif side is None:
            w, total, x0 = 880, 880, 0
        else:
            w, total, x0 = 432, 440, 8 * side
        if side is None:
            style, drawn = scene(phone)
            sw, sh = ((380, 440) if phone else (860, 320)) if scene is scene_pod else ((380, 330) if phone else (860, 300))
        else:
            style, drawn = scene()
            sw, sh = W, H
        k = (w - 2 * INSET) / sw
        pad = 22
        y = INSET + sh * k + 42
        size, lead = 18.5, 25.5
        lines = wrap(words, w - 2 * pad, size)
        if side is not None and not phone:
            assert len(lines) == 3, (name, lines)  # two neighbours have the same height
        last = y + 31 + (len(lines) - 1) * lead
        rule = last + 21
        h = rule + 47
        for theme, c in THEMES.items():
            body = f'<rect x="{x0}" width="{w}" height="{num(h)}" rx="{R}" fill="{c["card"]}"/>'
            style, drawn = film(name, theme, sw, sh) or (style, drawn)
            body += (f'<clipPath id="scene"><rect width="{sw}" height="{sh}" rx="{num((R - INSET + 2) / k)}"/></clipPath>'
                     f'<g transform="translate({x0 + INSET} {INSET}) scale({num(k, 4)})"><g clip-path="url(#scene)">{drawn}</g></g>')
            body += display(title, x0 + pad - 1, y, 28, c["text"]) + arrow(x0 + w - pad - 16, y - 1, c["muted"])
            for i, l in enumerate(lines):
                body += text(l, x0 + pad, y + 31 + i * lead, size, c["muted"])
            body += f'<path d="M{x0} {num(rule)}h{w}" stroke="{c["line"]}" stroke-width="2"/>'
            x, fy = x0 + pad, rule + 29.5
            for l in langs:
                if l in LANG:
                    body += f'<circle cx="{num(x + 5.5)}" cy="{num(fy - 6)}" r="5.500" fill="{LANG[l]}"/>'
                    x += 18
                body += text(l, x, fy, 17, c["text"], "semi")
                x += measure(l, 17, "semi") + 16
            right = x0 + w - pad
            sx = right - measure(status, 17, "semi")
            assert sx - 26 > x, (name, phone, "the last line is too long")
            body += text(status, sx, fy, 17, c["text"], "semi") + badge(kind, round(sx - 17), round(fy - 6), c)
            svg(f"{name}{'-phone' if phone else ''}", theme, total, h + GAP, f"{title}. {words} {status}.", style, body)


# ---------------------------------------------------------------- the other pictures
HERO = "I’m a 4th-year engineering student. I make small machines that sense, decide and light up."


def ball(cx, cy, radius, pitch, dark):
    """The sphere of the profile picture: a 45° halftone under a light that slowly turns around."""
    ink = PAPER if dark else INK
    lights = [(.5, -.6), (.12, -.78), (-.16, -.42), (.3, -.18)]
    a = math.radians(45)

    def size(X, Y, light):
        z = math.sqrt(max(0, 1 - X * X - Y * Y))
        n = math.sqrt(light[0] ** 2 + light[1] ** 2 + .64 ** 2)
        d = (X * light[0] + Y * light[1] + z * .64) / n
        t = min(1, max(0, .10 + .72 * d if dark else .78 - .62 * d))
        return 2 * pitch * math.sqrt(t / math.pi) * 1.28 * (.86 if dark else 1)

    groups, spot = {}, None
    m = int(radius / pitch) + 2
    grid = []
    for i in range(-m, m + 1):
        for j in range(-m, m + 1):
            u, v = (i + .5) * pitch, (j + .5) * pitch
            x, y = u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)
            if math.hypot(x, y) < radius + pitch * .7:
                grid.append((x, y))
    spot = min(grid, key=lambda p: math.hypot(p[0] / radius - .13, p[1] / radius + .2))
    for x, y in grid:
        if (x, y) == spot:
            continue
        r = tuple(round(size(x / radius, y / radius, l) / 1.5) * 1.5 for l in lights)
        if max(r) > 0:
            groups.setdefault(r, []).append((x + cx, y + cy))
    style = ("@keyframes h{0%,to{stroke-width:var(--a)}25%{stroke-width:var(--b)}50%{stroke-width:var(--c)}75%{stroke-width:var(--d)}}"
             ".h path{animation:h 16s cubic-bezier(.45,0,.55,1) infinite}"
             "@keyframes o{0%,to{transform:scale(1)}50%{transform:scale(1.22)}}"
             f".o{{animation:o 4s cubic-bezier(.45,0,.55,1) infinite;transform-origin:{num(cx + spot[0])}px {num(cy + spot[1])}px}}")
    body = f'<clipPath id="ball"><circle cx="{cx}" cy="{cy}" r="{radius}"/></clipPath><g class="h" clip-path="url(#ball)" stroke="{ink}" stroke-linecap="round">'
    for r, dots in groups.items():
        body += (f'<path d="{"".join(f"M{num(x)} {num(y)}h0" for x, y in dots)}" stroke-width="{num(r[0])}" '
                 f'style="--a:{num(r[0])}px;--b:{num(r[1])}px;--c:{num(r[2])}px;--d:{num(r[3])}px"/>')
    body += "</g>"
    sx, sy = cx + spot[0], cy + spot[1]
    body += f'<circle cx="{num(sx)}" cy="{num(sy)}" r="{num(pitch * .62)}" fill="{THEMES["dark"]["card"] if dark else "#EBE8DF"}"/><circle class="o" cx="{num(sx)}" cy="{num(sy)}" r="{num(pitch * .42)}" fill="{ORANGE}"/>'
    return style, body


def hero():
    for theme, c in THEMES.items():
        bg = c["card"] if theme == "dark" else "#EBE8DF"
        for phone in (False, True):
            w, h = (400, 408) if phone else (880, 320)
            style, sphere = ball(*((262, 366, 176, 17) if phone else (690, 170, 212, 18.5)), theme == "dark")
            body = f'<clipPath id="c"><rect width="{w}" height="{h}" rx="{R}"/></clipPath><g clip-path="url(#c)"><rect width="{w}" height="{h}" fill="{bg}"/>{sphere}</g>'
            if phone:
                body += display("Mathieu", 22, 72, 58, c["text"])
                body += "".join(text(l, 24, 108 + 27 * i, 20.5, c["text"]) for i, l in enumerate(wrap(HERO, 352, 20.5)))
            else:
                lines = wrap(HERO, 400, 25)
                body += display("Mathieu", 41, 128, 86, c["text"])
                body += "".join(text(l, 45, 176 + 34 * i, 25, c["text"]) for i, l in enumerate(lines))
            svg("hero" + "-phone" * phone, theme, w, h + GAP, "Mathieu. " + HERO, style, body)
    return "Mathieu. " + HERO


def open_card():
    """What I look for, and when: the twelve months of 2027."""
    a, b = (date(2027, 4, 5) - date(2027, 1, 1)).days / 365, (date(2027, 8, 20) - date(2027, 1, 1)).days / 365
    title = "Looking for an embedded or software internship"
    when = "5 April to 20 August 2027 · abroad, on site"
    for theme, c in THEMES.items():
        for phone in (False, True):
            w, h = (400, 168) if phone else (880, 94)
            body = f'<rect width="{w}" height="{h}" rx="{R}" fill="{c["card"]}"/>'
            style = "@keyframes p{0%,to{opacity:1}50%{opacity:.35}}.p{animation:p 4s ease-in-out infinite}"
            if phone:
                for i, l in enumerate(wrap(title, 350, 22, "display")):
                    body += display(l, 22, 40 + 27 * i, 22, c["text"])
                body += text("5 April to 20 August 2027", 22, 97, 18.5, c["muted"]) + text("abroad, on site", 378, 97, 18.5, c["muted"], anchor=1)
                x0, x1, y = 22, 378, 124
            else:
                body += display(title, 24, 42, 23, c["text"]) + text(when, 24, 70, 18.5, c["muted"])
                x0, x1, y = 640, 856, 38
            m = (x1 - x0) / 12
            for i in range(12):
                body += f'<rect x="{num(x0 + i * m + 1.5)}" y="{y}" width="{num(m - 3)}" height="10" rx="3" fill="{c["line"]}"/>'
                body += text("JFMAMJJASOND"[i], x0 + (i + .5) * m, y + 29, 14.5 if not phone else 16, c["text"] if 3 <= i <= 7 else c["muted"], "semi", .5)
            cells = "".join(f'<rect x="{num(x0 + i * m + 1.5)}" y="{y}" width="{num(m - 3)}" height="10" rx="3"/>' for i in range(12))
            body += f'<clipPath id="m">{cells}</clipPath><g clip-path="url(#m)"><rect x="{num(x0 + a * (x1 - x0))}" y="{y}" width="{num((b - a) * (x1 - x0))}" height="10" fill="{c["signal"]}"/></g>'
            svg("open" + "-phone" * phone, theme, w, h + GAP, f"{title}, {when}", "", body)
    return f"{title}, 5 April to 20 August 2027, abroad, on site"


STALL_ALT = ("3D animation. A white and orange two-seat aircraft flies towards us. The camera enters the cabin, where an ESP32 board, an MPU-6050 motion "
             "sensor and a BMP388 pressure sensor are glued to a fixed point. Seen from the side, the nose then goes up little by little, the angle of attack grows, "
             "the air comes off the wing, the aircraft drops its nose and flies again. Three curves without numbers follow: pitch, vertical acceleration and altitude.")


LIFT_ALT = ("Animated drawing, an illustration without numbers. A wing seen from the side in moving air. Its angle of attack grows, and so does the lift, until the air "
            "comes off the top of the wing: that is the stall, and the lift drops. A curve of lift against angle of attack follows the movement.")


def stall():
    """The text under assets/stall-* and assets/lift-*: together they make one card. lift is drawn with Manim."""
    title = "Aircraft stall analysis"
    words = ("We glued an ESP32 and two sensors to a fixed point in the middle of a single-engine two-seater, then stalled it several times, at different altitudes "
             "and speeds, by raising the angle of attack.")
    small = "The curves and the airflow are an illustration, not flight data."
    for theme, c in THEMES.items():
        for phone in (False, True):
            w, pad = (400 if phone else 880), 22
            lines, foot = wrap(words, w - 2 * pad, 18.5), wrap(small, w - 2 * pad, 16)
            y = 42
            low = y + 31 + (len(lines) - 1) * 25.5
            last = low + 28 + (len(foot) - 1) * 21
            rule = last + 21
            tags = [("ESP32", "MPU-6050", "BMP388")] if not phone else [("ESP32", "MPU-6050", "BMP388"), ()]
            h = rule + 47 + 28 * (len(tags) - 1)
            body = f'<path d="M0 0H{w}V{num(h - R)}a{R} {R} 0 0 1 -{R} {R}H{R}a{R} {R} 0 0 1 -{R} -{R}z" fill="{c["card"]}"/>' + display(title, pad - 1, y, 28, c["text"])
            body += "".join(text(l, pad, y + 31 + i * 25.5, 18.5, c["muted"]) for i, l in enumerate(lines))
            body += "".join(text(l, pad, low + 28 + i * 21, 16, c["muted"]) for i, l in enumerate(foot))
            body += f'<path d="M0 {num(rule)}h{w}" stroke="{c["line"]}" stroke-width="2"/>'
            x, fy = pad, rule + 29.5
            for l in tags[0]:
                body += text(l, x, fy, 17, c["text"], "semi")
                x += measure(l, 17, "semi") + 16
            status = "Flown in a real aircraft"
            if phone:
                body += badge("real", pad + 9, round(fy + 22), c) + text(status, pad + 26, fy + 28, 17, c["text"], "semi")
            else:
                sx = w - pad - measure(status, 17, "semi")
                body += text(status, sx, fy, 17, c["text"], "semi") + badge("real", round(sx - 17), round(fy - 6), c)
            svg("stall-text" + "-phone" * phone, theme, w, h + GAP, f"{title}. {words} {small}", "", body)
    return f"{title}. {words} {small} {status}."


def speak():
    rows = [("French", "Fluent", 5), ("English", "Fluent", 5), ("Spanish", "Intermediate", 3), ("Chinese", "Beginner", 1)]
    for theme, c in THEMES.items():
        for phone in (False, True):
            w, cols = (400, 2) if phone else (880, 4)
            cw, ch, gap = (w - 12 * (cols - 1)) / cols, 104, 12
            body = ""
            for i, (name, level, n) in enumerate(rows):
                x, y = (i % cols) * (cw + gap), (i // cols) * (ch + gap)
                body += f'<rect x="{num(x)}" y="{num(y)}" width="{num(cw)}" height="{ch}" rx="16" fill="{c["card"]}"/>'
                body += display(name, x + 18, y + 37, 21, c["text"]) + text(level, x + 18, y + 62, 17, c["muted"])
                s = (cw - 36 - 4 * 5) / 5
                body += "".join(f'<rect x="{num(x + 18 + k * (s + 5))}" y="{num(y + 78)}" width="{num(s)}" height="8" rx="3" fill="{c["signal"] if k < n else c["line"]}"/>' for k in range(5))
            svg("speak" + "-phone" * phone, theme, w, -(-len(rows) // cols) * (ch + gap) + 4, "Languages: " + ", ".join(f"{a} ({b.lower()})" for a, b, _ in rows), "", body)
    return "Languages: " + ", ".join(f"{a} ({b.lower()})" for a, b, _ in rows)


def heading(name, words):
    for theme, c in THEMES.items():
        for phone in (False, True):
            svg(name + "-phone" * phone, theme, 400 if phone else 880, 68 if phone else 74, words, "", display(words, 2 if phone else 1, 42 if phone else 47, 30 if phone else 33, c["text"]))
    return words


def heading_gap():
    for theme in THEMES:
        for phone in (False, True):
            svg("gap" + "-phone" * phone, theme, 400 if phone else 880, GAP, "", "", "")
    return ""


def bench():
    rows = [("LoRaWAN air-quality node", "A sensor on an STM32 that reports over long-range radio."),
            ("RISC-V core", "A pipelined processor, in SystemVerilog.")]
    for theme, c in THEMES.items():
        for phone in (False, True):
            w = 400 if phone else 880
            tw, th = (104, 84) if phone else (150, 84)
            pitch = 104
            h = 2 * pitch
            style = ("@keyframes u{0%{transform:scale(.2);opacity:0}25%{opacity:1}to{transform:scale(1);opacity:0}}.u{animation:u 4.5s linear infinite both}"
                     "@keyframes st{to{transform:translate(-26px,-17px)}}.st{animation:st 2.6s cubic-bezier(.65,0,.35,1) infinite}")
            body = f'<rect width="{w}" height="{h}" rx="{R}" fill="{c["card"]}"/><path d="M0 {pitch}H{w}" stroke="{c["line"]}" stroke-width="2"/>'
            # A small board with an antenna, turning in 3D; the waves leave from the tip of the antenna.
            k, (nw, nh), tip = th / NODE["size"][1], NODE["size"], NODE["tip"]
            style += NODE["css"]
            body += f'<clipPath id="a"><rect x="{INSET}" y="{INSET}" width="{tw}" height="{th}" rx="12"/></clipPath><g clip-path="url(#a)"><rect x="{INSET}" y="{INSET}" width="{tw}" height="{th}" fill="#FFC22E"/>'
            body += f'<g transform="translate({num(INSET + tw / 2 - nw * k / 2)} {num(INSET)}) scale({num(k, 3)})">'
            waves = "".join(f'<circle class="u" style="animation-delay:{num(-1.5 * i - .7)}s" r="104" transform="scale({(i + 1) / 4})" fill="none" stroke="{INK}" stroke-width="3" opacity=".7"/>' for i in range(3))
            path = ";".join(f"{num(a)} {num(b)}" for a, b in tip)
            body += f'<g class="ma" transform="translate({num(tip[0][0])} {num(tip[0][1])})"><animateTransform attributeName="transform" type="translate" values="{path}" dur="{NODE["seconds"]}s" repeatCount="indefinite"/>{waves}</g>'
            body += f'<g class="ms" transform="translate({num(tip[0][0])} {num(tip[0][1])})">{waves}</g>'
            body += f'<g transform="scale(.5)">{NODE["drawing"]}</g></g></g>'
            # Instructions that overlap in time.
            y = pitch + INSET
            body += f'<clipPath id="b"><rect x="{INSET}" y="{y}" width="{tw}" height="{th}" rx="12"/></clipPath><g clip-path="url(#b)"><rect x="{INSET}" y="{y}" width="{tw}" height="{th}" fill="#27408F"/><g class="st">'
            cam = Camera(-14, 40, 1, INSET - 14, y + 2)
            (ax, ay), (bx2, by2) = cam(0, 0), cam(24, -20)
            style = style.replace("translate(-26px,-17px)", f"translate({num(ax - bx2)}px,{num(ay - by2)}px)")
            for i in range(-1, 6):
                body += cam.box(i * 24, -i * 20, 0, 58 if phone else 78, 11, 7, (ORANGE, "#BFE4EF", PAPER)[i % 3], soft=2.5)
            body += "</g></g>"
            tx = INSET + tw + 20
            for i, (name, what) in enumerate(rows):
                y = i * pitch
                if phone:
                    ls = wrap(name, w - tx - 14, 19.5, "display")
                    ws = wrap(("STM32, long-range radio", "Pipelined, SystemVerilog")[i], w - tx - 14, 17)
                    n = len(ls) * 23 + len(ws) * 22
                    top = y + (pitch - n) / 2 + 17
                    for j, l in enumerate(ls):
                        body += display(l, tx, top + 23 * j, 19.5, c["text"])
                    for j, l in enumerate(ws):
                        body += text(l, tx, top + 23 * len(ls) + 1 + 22 * j, 17, c["muted"])
                else:
                    body += display(name, tx, y + 48, 23, c["text"]) + text(what, tx, y + 76, 18.5, c["muted"])
                    body += text("in progress", w - 24, y + 48, 17, c["muted"], "semi", 1)
            svg("bench" + "-phone" * phone, theme, w, h + GAP, "On the bench, in progress. " + " ".join(f"{a}: {b}" for a, b in rows), style, body)
    return "In progress. " + " ".join(f"{a}: {b}" for a, b in rows)


def activity():
    """The graph itself is assets/activity-*.webp. Under it, one line says what it is."""
    words = "My work in private repositories on another account. Days and numbers are blurred for privacy."
    with open(SRC / "days.csv") as f:
        total = sum(int(r["contributions"]) for r in csv.DictReader(f))
    for theme, c in THEMES.items():
        for phone in (False, True):
            w = 400 if phone else 880
            lines = wrap(words, w - 8, 17)
            svg("activity-note" + "-phone" * phone, theme, w, 34 + 24 * len(lines), words, "", "".join(text(l, 4, 30 + 24 * i, 17, c["muted"]) for i, l in enumerate(lines)))
    return f"The contribution graph of the last year, in green squares that rise into towers: more than {total // 100 * 100:,} contributions.", words


LOGOS = [("C", "c", "#5C6BC0", "#A8B9CC"), ("Python", "python", "#3776AB", "#5B9BD5"), ("STM32", "stmicroelectronics", "#03234B", "#5AA2E8"), ("ESP32", "espressif", "#E7352C", "#FF5A50"),
         ("Linux", "linux", "#1C1F22", "#FCC624"), ("Bluetooth LE", "bluetooth", "#0082FC", "#4BA6FF"), ("Zigbee", "zigbee", "#EB0443", "#FF4D78"), ("MQTT", "mqtt", "#660066", "#C77DD9"),
         ("Home Assistant", "homeassistant", "#18BCF2", "#18BCF2"), ("KiCad", "kicad", "#314CB0", "#7F97F0"), ("FFmpeg", "ffmpeg", "#007808", "#4CC552"), ("WebAssembly", "webassembly", "#654FF0", "#9C8CFF")]


def tools():
    """What the projects above are made with. Logos: Simple Icons (CC0)."""
    for theme, c in THEMES.items():
        for phone in (False, True):
            w, cols = (400, 3) if phone else (880, 6)
            cw, ch, gap = (w - 12 * (cols - 1)) / cols, 104, 12
            body = ""
            for i, (name, logo, light, dark) in enumerate(LOGOS):
                x, y = (i % cols) * (cw + gap), (i // cols) * (ch + gap)
                d = re.search(r'<path d="([^"]+)', (SRC / "logos" / f"{logo}.svg").read_text())[1]
                body += (f'<rect x="{num(x)}" y="{num(y)}" width="{num(cw)}" height="{ch}" rx="16" fill="{c["card"]}"/><path transform="translate({num(x + cw / 2 - 17)} {num(y + 20)}) scale(1.4167)" '
                         f'fill="{light if theme == "light" else dark}" d="{d}"/>' + text(name, x + cw / 2, y + 85, 15 if phone else 16, c["text"], "semi", .5))
            rows = -(-len(LOGOS) // cols)
            svg("tools" + "-phone" * phone, theme, w, rows * (ch + gap) + 4, "Tools: " + ", ".join(l[0] for l in LOGOS), "", body)
    return "Tools: " + ", ".join(l[0] for l in LOGOS)


# ---------------------------------------------------------------- the page
def picture(name, alt, link=None, half=False):
    """On a phone every picture takes the whole width. The width of each <source> says it, and no space may stand between two pictures."""
    big = "50%" if half else "100%"
    p = (f'<picture><source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./assets/{name}-phone-dark.svg" width="100%">'
         f'<source media="(max-width: 600px)" srcset="./assets/{name}-phone-light.svg" width="100%">'
         f'<source media="(prefers-color-scheme: dark)" srcset="./assets/{name}-dark.svg" width="{big}">'
         f'<img src="./assets/{name}-light.svg" width="{big}" align="top" alt="{alt}"></picture>')
    return f'<a href="{USER}/{link}">{p}</a>' if link else p


def moving(name, alt, link=None):
    """An animated picture, with a still one for people who asked for less motion. AVIF first, WebP for older browsers.

    The first <source> that fits wins, so the light AVIF comes after both dark ones."""
    f = f"./assets/{name}"
    p = (f'<picture><source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="{f}-dark-still.webp">'
         f'<source media="(prefers-reduced-motion: reduce)" srcset="{f}-light-still.webp">'
         f'<source type="image/avif" media="(prefers-color-scheme: dark)" srcset="{f}-dark.avif"><source media="(prefers-color-scheme: dark)" srcset="{f}-dark.webp">'
         f'<source type="image/avif" srcset="{f}-light.avif">'
         f'<img src="{f}-light.webp" width="100%" align="top" alt="{alt}"></picture>')
    return f'<a href="{USER}/{link}">{p}</a>' if link else p


PROJECTS = [
    ("two-rovers", scene_rovers, "One robot drives and sends its path by radio to a second one, which follows it alone. The code here is a rebuild.",
     ["C"], ("real", "Real demo graded A")),
    ("air-piano", scene_piano, "A piano made of eight copper plates. An STM32 notices a finger just above one, and a computer plays the note.",
     ["C"], ("real", "Original ran on the board")),
    ("ble-led-strip", scene_strip, "I recorded what the phone app sends to my LED strip, so now a small command-line tool can control it too.",
     ["Python"], ("real", "Works on the strip")),
    ("ble-bulb", scene_bulb, "This bulb accepts no connection and only listens. A computer learns the app’s messages and broadcasts them.",
     ["Python"], ("real", "Original ran on the bulb")),
    ("cold-watch", scene_cold, "Radio probes in fridges and freezers, and an alert in Home Assistant when one warms up or goes quiet.",
     ["Python"], ("real", "Setup in use for 3 years")),
    ("two-streams", scene_streams, "Finds security cameras whose large picture is decoded for nothing, when the small one is enough for detection.",
     ["Python"], ("sim", "Tested on invented setups")),
]


def main():
    OUT.mkdir(exist_ok=True)
    film_alt = "Mathieu, 4th-year engineering student. Internship abroad, 5 April to 20 August 2027. The camera then travels past the devices of the projects below."
    top = [moving("film", film_alt), picture("gap", heading_gap())] if (OUT / "film-light.webp").exists() else [picture("hero", hero())]
    page = top + [picture("open", open_card()), picture("projects", heading("projects", "Projects")), moving("stall", STALL_ALT), moving("lift", LIFT_ALT), picture("stall-text", stall())]
    for i, (name, scene, words, langs, state) in enumerate(PROJECTS):
        side = i % 2
        card(name, scene, name, words, langs, state, side)
        page.append(picture(name, f"{name}. {words} {state[1]}.", name, side is not None))
    if SHOW_BACK_OFFICE:
        words = "Stock, invoices and staff in one place, online. Built for small shops in an African country."
        card("back-office", scene_office, "Back office", words, ["Web application"], ("private", "Private code"))
        page.append(picture("back-office", f"Back office. {words}", "back-office"))
    page += [picture("bench-title", heading("bench-title", "On the bench")), picture("bench", bench()),
             picture("tools-title", heading("tools-title", "Tools")), picture("tools", tools()), picture("speak-title", heading("speak-title", "Languages I speak")), picture("speak", speak()), picture("year-title", heading("year-title", "The last year"))]
    graph, note = activity()
    page += [moving("activity", graph, "activity"), picture("activity-note", note)]
    (ROOT / "README.md").write_text("<p>" + "".join(page) + "</p>\n")
    used = {n for n in re.findall(r"assets/([\w-]+\.svg)", "".join(page))}
    for f in OUT.glob("*.svg"):
        if f.name not in used:
            f.unlink()  # a card that was switched off
    for screen in ("-phone", ""):
        for theme in THEMES:
            files = [f for f in used if f.endswith(f"-{theme}.svg") and ("-phone-" in f) == bool(screen)]
            print(f"{screen[1:] or 'desktop'}, {theme}: {len(files)} pictures, {sum((OUT / f).stat().st_size for f in files) / 1000:.0f} kB")


main()
