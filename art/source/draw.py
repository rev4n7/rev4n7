"""Draws the profile pictures in ../ and needs nothing but Python 3.

    python3 draw.py

header   the REV4N7 black hole bending a real waveform: the Mealy machine in rev4n7/seq-detector reading
         "rev4n7" in ASCII and flagging every 1011. The waves come from header.vcd, which tb_header.v writes:
             iverilog -o header.vvp tb_header.v seq_mealy.v && vvp header.vvp
stats    uptime, repos and commits charted like stocks, and languages as a bus signal, from stats.json.
         .github/scripts/update_stats.py refreshes it every day and redraws only these pictures.
"""
import bisect
import datetime
import json
import math
import pathlib

THEMES = {   # paper matches GitHub's page, so the images have no visible edge
    "dark": dict(paper="#0d1117", line="#F6E2E6", soft="#B7A8AD", faint="#857A80", tick="#38363D", hole="#000000", near="#E0566F", up="#3FB950"),
    "light": dict(paper="#ffffff", line="#16130F", soft="#5E5750", faint="#8F8880", tick="#D8D3CB", hole="#16130F", near="#C4244A", up="#1A7F37"),
}

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent


# ---------------------------------------------------------------- pens

def num(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def poly(points, close=False):
    return "M" + "L".join(f"{num(x)} {num(y)}" for x, y in points) + ("Z" if close else "")


def pen(color, width):
    return f'fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"'


FONT = json.loads((HERE / "lettering.json").read_text(encoding="utf-8"))


def text_width(s, cap, track=0):
    return sum(FONT["glyphs"][c][0] * cap / FONT["cap"] + track for c in s) - track


def text(s, x, y, cap, track=0, anchor="start", warp=None):
    """Path data for s, with its baseline at y. warp bends every point."""
    k = cap / FONT["cap"]
    if anchor != "start":
        x -= text_width(s, cap, track) * (1 if anchor == "end" else .5)
    out = []
    for c in s:
        advance, strokes = FONT["glyphs"][c]
        for op, *v in strokes:
            pts = [(x + v[i] * k, y + (v[i + 1] - FONT["baseline"]) * k) for i in range(0, len(v), 2)]
            if warp:
                pts = [warp(*p) for p in pts]
            out.append(op + " ".join(f"{num(a)} {num(b)}" for a, b in pts))
        x += advance * k + track
    return "".join(out)


def svg(width, height, title, body, defs="", style=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
            f'role="img"><title>{title}</title>'
            + (f"<style>{style}</style>" if style else "") + (f"<defs>{defs}</defs>" if defs else "") + body + "</svg>\n")


# ---------------------------------------------------------------- header

def read_vcd(path):
    """Signal name -> [(time, value), ...]"""
    names, waves, scope, now = {}, {}, [], 0
    for line in path.read_text(encoding="utf-8").splitlines():
        w = line.split()
        if not w:
            continue
        if w[0] == "$scope":
            scope.append(w[2])
        elif w[0] == "$upscope":
            scope.pop()
        elif w[0] == "$var":
            names[".".join(scope + [w[4]])] = w[3]
        elif w[0][0] == "#":
            now = int(w[0][1:])
        elif w[0][0] == "b" and len(w) == 2:
            waves.setdefault(w[1], []).append((now, w[0][1:]))
        elif w[0][0] in "01xz":
            waves.setdefault(w[0][1:], []).append((now, w[0][0]))
    return {name: waves.get(key, []) for name, key in names.items()}


def one_bit(bus, n):
    """Bit n of a bus as its own wave."""
    out = []
    for t, v in bus:
        b = v.rjust(n + 1, "0")[-1 - n]
        if not out or out[-1][1] != b:
            out.append((t, b))
    return out


class Header:
    """The logo pans left and right over the waveform, and the signals bend around wherever it is.

    Lensing: a horizontal line `d` away from the axis is seen at height Y, where Y (1 - E^2 / (X^2 + Y^2)) = d
    and E is the Einstein radius. That is the point-mass lens equation, so every signal follows a true lensed
    curve and stays outside the logo. Along the curve the bits are only fanned out a little, to stay readable.
    """
    BIT, FIRST = 10, 15          # simulation time per clock, and when the first bit of the name is on the wire
    PAN, STEP = 24, 20           # seconds for left, right and back, one turn of the swirl; pixels between keyframes
    FINE = 2                     # paths are written in half pixels, as short whole numbers

    def __init__(self, theme, w, h, x0, bit, top, pitch, amp, size, einstein, pan, rest, pens, letter, label, step=8, clock=True):
        self.c, self.w, self.h, self.x0, self.bit = theme, w, h, x0, bit
        self.top, self.pitch, self.amp, self.step = top, pitch, amp, step
        self.size, self.e, self.pan, self.rest = size, einstein, pan, rest
        self.wire, self.thin, self.letter, self.label = *pens, letter, label
        v, dut = read_vcd(HERE / "header.vcd"), "tb_header.dut."
        state = v[dut + "p_state"]                      # out is high when both state bits and in are
        self.lanes = ([("clk", v[dut + "clk"])] if clock else []) + [
            ("in", v[dut + "in"]), ("p_state[1]", one_bit(state, 1)), ("p_state[0]", one_bit(state, 0)), ("out", v[dut + "out"])]
        above = 3 if clock else 2                       # signals that pass above the logo
        self.cy = top + (above - 1) * pitch + amp + (pitch - amp) / 2
        self.bottom = top + (len(self.lanes) - 1) * pitch + amp
        self.stops, self.times = self.journey()

    def journey(self):
        """Logo positions and their moments: an easy swing between both ends, starting from `rest`."""
        left, right = self.pan
        mid, half = (left + right) / 2, (right - left) / 2
        n = math.ceil(2 * half / (self.STEP * self.w / 846))
        places = [right - 2 * half * i / n for i in range(n + 1)]
        swing = [(p, math.acos(max(-1, min(1, (p - mid) / half))) / (2 * math.pi)) for p in places]
        swing += [(p, 1 - t) for p, t in reversed(swing[1:-1])]                       # and back again
        start = min(range(n), key=lambda i: abs(swing[i][0] - self.rest))
        zero = swing[start][1]
        turn = swing[start:] + swing[:start]
        return [p for p, _ in turn] + [turn[0][0]], [(t - zero) % 1 for _, t in turn] + [1]

    def x(self, t):
        return self.x0 + (t - self.FIRST) / self.BIT * self.bit

    def lens(self, x, y, seal):
        dx, dy = x - seal, y - self.cy
        fixed = 1 - math.exp(-((x - self.x0) / (self.w * .08)) ** 2)      # the signals start where their names end
        wide = dx * (1 + .45 * fixed * math.exp(-(dx * dx + dy * dy) / (1.3 * self.e * self.e)))
        d, e2, x2 = abs(dy), self.e ** 2, wide * wide
        high = d + self.e + 1
        for _ in range(40):                             # largest root of the lens equation, by Newton from above
            f = high ** 3 - d * high ** 2 + (x2 - e2) * high - d * x2
            new = high - f / (3 * high ** 2 - 2 * d * high + x2 - e2)
            if abs(new - high) < 1e-4:
                break
            high = new
        return seal + wide, self.cy + math.copysign(max(high, 0), dy)

    def frame(self, lines, seal, close=False):
        """Bent path data for some polylines, as whole numbers of half pixels."""
        out = ""
        for points in lines:
            bent = [tuple(round(v * self.FINE) for v in self.lens(x, y, seal)) for x, y in points]
            out += f"M{bent[0][0]} {bent[0][1]}l"
            out += " ".join(f"{b[0] - a[0]} {b[1] - a[1]}" for a, b in zip(bent, bent[1:])).replace(" -", "-")
            out += "z" if close else ""
        return out

    def moving(self, attribute, values, kind=""):
        tag = f'animateTransform attributeName="transform" type="{kind}"' if kind else f'animate attributeName="{attribute}"'
        return (f'<{tag} dur="{self.PAN}s" repeatCount="indefinite" keyTimes="{";".join(f"{t:.4f}".rstrip("0").rstrip(".") for t in self.times)}" '
                f'values="{";".join(values)}"/>')

    def morph(self, lines, look, close=False):
        frames = {s: self.frame(lines, s, close) for s in set(self.stops)}
        first = frames[self.stops[0]]
        return f'<path d="{first}" {look}/>', f'<path d="{first}" {look}>{self.moving("d", [frames[s] for s in self.stops])}</path>'

    def carry(self, art, x, y):
        """Something small that is pushed along by the lens without being bent itself."""
        at = {}
        for s in set(self.stops):
            across, down = self.lens(x, y, s)
            at[s] = num(across if x > self.x0 else x) + " " + num(down)
        still = f'<g transform="translate({at[self.stops[0]]})">{art}'
        return still + "</g>", still + self.moving("", [at[s] for s in self.stops], "translate") + "</g>"

    def wave(self, signal, low, high):
        start, end = self.FIRST - .75 * self.BIT, self.FIRST + (self.w - self.x0) / self.bit * self.BIT
        level = low
        for t, v in signal:
            if t <= start:
                level = high if v == "1" else low
        points = [(self.x(start), level)]

        def run(to):
            x = points[-1][0]
            n = max(1, round((to - x) / self.step))
            points.extend((x + (to - x) * i / n, level) for i in range(1, n + 1))

        for t, v in signal:
            new = high if v == "1" else low
            if start < t < end and new != level:
                run(self.x(t))
                level = new
                points.append((self.x(t), level))
        run(self.w + 6)
        return points

    def logo(self):
        """The black hole from the REV4N7 logo, without the lettering. Its arms turn once every 24 seconds."""
        c, arms = self.c, json.loads((HERE / "logo.json").read_text(encoding="utf-8"))["swirl"]
        ring = lambda side: f'd="M-92 0A92 15 0 0 {side} 92 0" transform="rotate(-8)"'
        return (f'<g transform="scale({self.size})"><g class="swirl"><path transform="translate(-100 -100)" d="{arms}" {pen(c["line"], 2.3)}/></g>'
                f'<path d="M-41.6 5.8A42 42 0 0 1 41.6 -5.8M20 19.8A28.1 28.1 0 0 1 -13.8 24.6" {pen(c["line"], 2.4)}/>'
                f'<path {ring(1)} {pen(c["line"], 2.6)}/><circle r="25" fill="{c["hole"]}" mask="url(#gap)"/><path {ring(0)} {pen(c["line"], 2.6)}/></g>')

    def draw(self):
        c, k = self.c, self.FINE
        bent, loose = [], []                            # in half pixels, and in plain pixels
        up, down = self.cy - self.top + 6, self.bottom + 8 - self.cy
        rows = [r for r in (.5, 8, 20, 38, 60, 85) if r < min(up, down) - 5]
        ticks = []
        for n in range(1, 6):
            x = self.x0 + n * 8 * self.bit
            ticks += [[(x, self.cy - r) for r in reversed(rows + [up])], [(x, self.cy + r) for r in rows + [down]]]
        bent.append(self.morph(ticks, pen(c["tick"], k)))
        for i, (name, signal) in enumerate(self.lanes):
            low = self.top + i * self.pitch + self.amp
            color, width = (c["faint"], self.thin) if name == "clk" else ("url(#shift)", self.wire)
            bent.append(self.morph([self.wave(signal, low, low - self.amp)], pen(color, width * k)))
            loose.append(self.carry(f'<path d="{text(name, -self.x0 * .7, self.label * .5, self.label)}" {pen(c["soft"], self.thin)}/>', self.x0 * .7, low - self.amp / 2))
        blocks, signal = [], self.lanes[-1][1]
        for i, (t, v) in enumerate(signal):
            if v == "1":
                a, b, high = self.x(t), self.x(signal[i + 1][0]), self.bottom - self.amp
                blocks.append([(a, self.bottom), (a, high), ((a + b) / 2, high), (b, high), (b, self.bottom), ((a + b) / 2, self.bottom)])
        bent.append(self.morph(blocks, 'fill="url(#shift)"', True))
        for n, letter in enumerate("rev4n7"):
            loose.append(self.carry(f'<path d="{text(letter, 0, self.letter / 2, self.letter, anchor="middle")}" {pen(c["line"], self.wire)}/>',
                                    self.x0 + (n * 8 + 4) * self.bit, self.top - self.letter * 1.4))
        spot = [f"{num(s)} {num(self.cy)}" for s in self.stops]
        body = lambda i, ride, glow: (f'<g transform="scale({1 / k})" stroke-linejoin="round">{"".join(p[i] for p in bent)}</g>{"".join(p[i] for p in loose)}'
                                      f'<g transform="translate({spot[0]})">{ride}{self.logo()}</g>')
        reach = self.e + self.w * .17
        shift = (f'<radialGradient id="shift" gradientUnits="userSpaceOnUse" cx="{num(self.stops[0] * k)}" cy="{num(self.cy * k)}" r="{num(reach * k)}">'
                 f'<stop offset="{self.e / reach:.2f}" stop-color="{c["near"]}"/><stop offset="1" stop-color="{c["line"]}"/>'
                 f'{self.moving("cx", [num(s * k) for s in self.stops])}</radialGradient>'
                 '<mask id="gap" maskUnits="userSpaceOnUse" x="-30" y="-30" width="60" height="60"><path d="M-30 -30h60v60h-60z" fill="#fff"/>'
                 '<path d="M-92 0A92 15 0 0 0 92 0" transform="rotate(-8)" fill="none" stroke="#000" stroke-width="9"/></mask>')
        return svg(self.w, self.h, "REV4N7", f'<rect width="{self.w}" height="{self.h}" fill="{c["paper"]}"/>'
                   f'<g class="move">{body(1, self.moving("", spot, "translate"), True)}</g><g class="still">{body(0, "", False)}</g>', shift,
                   ".swirl{animation:turn 24s linear infinite;transform-origin:0 0}@keyframes turn{to{transform:rotate(360deg)}}.still{display:none}"
                   "@media (prefers-reduced-motion:reduce){.move{display:none}.still{display:inline}.swirl{animation:none}}")


def header(theme):
    return Header(theme, 846, 392, x0=84, bit=15.75, top=109, pitch=38, amp=20, size=1.16, einstein=124, pan=(268, 690), rest=610,
                  pens=(1.8, 1.1), letter=12.5, label=8.8).draw()


def header_phone(theme):
    return Header(theme, 360, 242, x0=63, bit=6.15, top=73, pitch=30, amp=15, size=.67, einstein=73, pan=(138, 276), rest=250,
                  pens=(1.5, 1), letter=10, label=7.4, step=5, clock=False).draw()


# ---------------------------------------------------------------- stats

STATS = HERE / "stats.json"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def age(start, end):
    years, months, days = end.year - start.year, end.month - start.month, end.day - start.day
    if days < 0:
        months -= 1
        days += (end.replace(day=1) - datetime.timedelta(days=1)).day
    if months < 0:
        years -= 1
        months += 12
    return years, months, days


class Stats:
    """Uptime, repos and commits charted like stocks, with the total as the price."""

    def __init__(self, theme, w, names, tall, gap, label, value, small, phone=False):
        self.c, self.w, self.names, self.tall, self.gap = theme, w, names, tall, gap
        self.label, self.value, self.small, self.phone = label, value, small, phone
        self.left, self.right = (2 if phone else names), w - (34 if phone else 44)
        self.data = json.loads(STATS.read_text(encoding="utf-8"))
        self.day = datetime.date.fromisoformat
        self.today = self.day(self.data["today"])
        self.body, self.defs, self.y = [], "", 9

    def write(self, words, x, y, cap, color, width, anchor="start"):
        self.body.append(f'<path d="{text(words, x, y, cap, anchor=anchor)}" {pen(self.c[color], width)}/>')

    def quote(self, ticker, price, change, period):
        """The ticker, the price and how far it moved. Returns the top and bottom of the chart beside it."""
        up = change is not None
        words = f"{change} {period}" if up else f"no change {period}"
        color, small = "up" if up else "soft", self.small + 1
        if self.phone:
            self.write(ticker, 0, self.y + self.value, self.label, "soft", 1.1)
            self.write(price, self.w, self.y + self.value, self.value, "line", 1.7, "end")
            line, x = self.y + self.value + 13, self.w - text_width(words, small)
            self.y += self.value + 22
        else:
            self.write(ticker, 0, self.y + self.label, self.label, "soft", 1.15)
            self.write(price, -1, self.y + self.label + self.value + 11, self.value, "line", 1.9)
            line, x = self.y + self.label + self.value + 26, 0
        if up:
            x += 0 if self.phone else 12
            self.body.append(f'<path d="M{num(x - 12)} {num(line)}h8l-4 -7z" fill="{self.c["up"]}"/>')
        self.write(words, x, line, small, color, 1.1)
        top, bottom = self.y, self.y + self.tall
        self.y = bottom + self.gap
        return top, bottom

    def chart(self, key, start, closes, ticks, tag, top, bottom):
        """closes: (date, total) at the end of each week or month. ticks: (total, label) for the price axis."""
        c, last = self.c, closes[-1][1]
        span = max(1, (self.today - start).days)
        x = lambda d: self.left + (self.right - self.left) * (d - start).days / span
        y = lambda v: bottom - (bottom - top - 5) * v / last
        for v, words in ticks:
            below = y(v) - y(last)                      # nothing under the last price line, or behind its tag
            if below > 3:
                self.body.append(f'<path d="M{self.left} {num(y(v))}H{self.right}" fill="none" stroke="{c["tick"]}" stroke-width="1" stroke-dasharray="1 5" stroke-linecap="round"/>')
            if below > self.small + 7:
                self.write(words, self.right + 8, y(v) + self.small / 2, self.small, "soft", .95)
        path = [(self.left, y(0))] + [(x(d), y(v)) for d, v in closes]
        self.defs += (f'<linearGradient id="{key}" x1="0" y1="{num(top)}" x2="0" y2="{num(bottom)}" gradientUnits="userSpaceOnUse">'
                      f'<stop offset="0" stop-color="{c["up"]}" stop-opacity=".34"/><stop offset="1" stop-color="{c["up"]}" stop-opacity="0"/></linearGradient>')
        self.body.append(f'<path d="{poly(path)}V{num(bottom)}H{self.left}Z" fill="url(#{key})"/><path d="{poly(path)}" {pen(c["up"], 1.9)}/>')
        px, py = path[-1]
        self.body.append(f'<path d="M{self.left} {num(py)}H{self.right}" fill="none" stroke="{c["up"]}" stroke-width="1" stroke-dasharray="4 4" opacity=".55"/>')
        self.body.append(f'<circle class="live" cx="{num(px)}" cy="{num(py)}" r="3" {pen(c["up"], 1.4)}><animate attributeName="r" values="3;13" dur="2.4s" repeatCount="indefinite"/>'
                         f'<animate attributeName="opacity" values=".9;0" dur="2.4s" repeatCount="indefinite"/></circle>')
        wide = self.w - self.right - 3
        self.body.append(f'<path d="M{num(self.right + 1)} {num(py)}l5 -8.5h{num(wide - 5)}v17h{num(5 - wide)}z" fill="{c["up"]}"/>')
        self.write(tag, self.right + 6 + (wide - 5) / 2, py + self.small / 2 + .3, self.small + .3, "paper", 1.25, "middle")

    def dates(self, start, marks, y):
        span = max(1, (self.today - start).days)
        for d, words in marks:
            x, half = self.left + (self.right - self.left) * (d - start).days / span, text_width(words, self.small) / 2
            self.write(words, max(self.left, min(self.right - 2 * half, x - half)), y, self.small, "soft", .95)

    def uptime(self):
        born = self.day(self.data["created"])
        y, m, d = age(born, self.today)
        days = (self.today - born).days
        top, bottom = self.quote("uptime", f"{y}y {m}m {d}d", f"1 day ({100 / days:.2f}%)", "today")
        closes, n = [], 1
        while True:                                     # one close a month
            year, month = divmod(born.month - 1 + n, 12)
            d2 = datetime.date(born.year + year, month + 1, min(born.day, 28))
            if d2 >= self.today:
                break
            closes.append((d2, (d2 - born).days))
            n += 1
        closes.append((self.today, days))
        self.chart("a", born, closes, [(365.25 * k, f"{k}y") for k in range(0, y + 1, 2)], f"{days / 365.25:.1f}y", top, bottom)
        self.dates(born, [(datetime.date(k, 1, 1), str(k)) for k in range(born.year + 1, self.today.year + 1)], bottom + self.small + 8)
        self.y += self.small + 8

    def traded(self, key, ticker, dates, start, show_dates):
        """A total that grows by one on each date."""
        total, recent = len(dates), sum(1 for d in dates if (self.today - d).days < 91)
        top, bottom = self.quote(ticker, str(total), f"{recent} ({100 * recent / max(1, total - recent):.0f}%)" if recent else None, "past 3 months")
        span = (self.today - start).days
        size = 7 if span <= 7 * 130 else 30             # weekly closes, or monthly once there are years of them
        closes = []
        for i in range(1, span // size + 2):
            end = start + datetime.timedelta(days=i * size)
            closes.append((min(end, self.today), bisect.bisect_left(dates, end)))
        nice = next(s for s in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10 ** 9) if total / s <= 3.2)
        self.chart(key, start, closes, [(v, str(v)) for v in range(0, total + 1, nice)], str(total), top, bottom)
        if show_dates:
            marks, every, month = [], 6 if self.phone or span > 900 else 3, start
            while month <= self.today:
                if (month.month - 1) % every == 0:
                    marks.append((month, f"{MONTHS[month.month - 1]} {month.year}"))
                month = (month.replace(day=28) + datetime.timedelta(days=5)).replace(day=1)
            self.dates(start, marks, bottom + self.small + 8)
            self.y += self.small + 8

    def languages(self):
        """A bus signal. Each value is as long as its share of the repos."""
        c, tall, edge = self.c, self.value * 2 + 2, self.w - 1
        count, room = sorted(self.data["languages"].items(), key=lambda kv: (-kv[1], kv[0])), edge - self.left
        fit = lambda name, n: min(self.label + .6, 7 * (room * n / sum(v for _, v in count) - tall * .4 - 7) / text_width(name, 7))
        while fit(*count[-1]) < 6.6:                    # too short a share to be named: leave it out
            count.pop()
        total = sum(n for _, n in count)
        if self.phone:
            self.write("languages", 0, self.y + self.label, self.label, "soft", 1.1)
            self.y += self.label + 10
        else:
            self.write("languages", 0, self.y + tall / 2 + self.label / 2, self.label, "soft", 1.15)
        x, middle, point = self.left, self.y + tall / 2, tall * .2
        line = words = ""
        for name, n in count:
            end, size = x + room * n / total, fit(name, n)
            line += poly([(x, middle), (x + point, self.y), (end - point, self.y), (end, middle), (end - point, self.y + tall), (x + point, self.y + tall)], True)
            words += text(name, (x + end) / 2, middle + size / 2, size, anchor="middle")
            x = end
        self.body.append(f'<path d="{line}" {pen(c["line"], 1.6)}/><path d="{words}" {pen(c["line"], 1.35)}/>')
        self.y += tall + 2

    def draw(self):
        repos = sorted(self.day(d) for d in self.data["repos"])
        commits = sorted(self.day(d) for d, n in self.data["commits"].items() for _ in range(n))
        start = min(repos + commits).replace(day=1)     # both on one time axis, from the first month of public work
        self.uptime()
        self.traded("b", "repos", repos, start, False)
        self.traded("c", "commits", commits, start, True)
        self.languages()
        height = math.ceil(self.y)
        return svg(self.w, height, "GitHub stats", f'<rect width="{self.w}" height="{height}" fill="{self.c["paper"]}"/>' + "".join(self.body), self.defs,
                   "@media (prefers-reduced-motion:reduce){.live{display:none}}")


def stats(theme):
    return Stats(theme, 846, 164, tall=74, gap=22, label=8.8, value=15, small=6.6).draw()


def stats_phone(theme):
    return Stats(theme, 360, 0, tall=62, gap=20, label=8.6, value=13, small=6.6, phone=True).draw()


def save(*pictures):
    for picture in pictures:
        for name, theme in THEMES.items():
            file = OUT / (picture.__name__.replace("_", "-") + "-" + name + ".svg")
            file.write_text(picture(theme), encoding="utf-8", newline="\n")
            print(f"{file.name:26}{file.stat().st_size / 1024:6.1f} KB")


if __name__ == "__main__":
    save(header, header_phone, stats, stats_phone)
