"""Builds the profile SVGs. Run: python tools/fetch.py, then python tools/build.py
(needs fonttools and brotli). .github/workflows/charts.yml does this every hour.

The banner is a real hex dump: DUMP below is the message, one row of 16 bytes per
line, and the bytes under the K8 mask are drawn as "patched". Edit DUMP to change it.
"""
import base64, datetime, io, json, random
from pathlib import Path
from xml.sax.saxutils import escape
from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "tools" / "fonts"
DATA = json.loads((ROOT / "tools" / "data.json").read_text(encoding="utf-8"))
OUT = ROOT / "assets"
OUT.mkdir(exist_ok=True)

BG, LINE, DIM, MID, INK, RED = "#0f1214", "#252b2f", "#4d5960", "#98a4aa", "#f1f3ee", "#ff4b3e"
GREEN, BLUE, AMBER, PINK, VIOLET = "#35d07f", "#4d9dff", "#ffb52e", "#ff6ac1", "#a78bfa"
PROJECT = {"MW32011NCP": RED, "TF3OpenAPI": AMBER, "FUT13Enhanced": GREEN, "OneEncode": BLUE, "VI-MW3-Emotes": PINK}
CYCLE = [RED, AMBER, GREEN, BLUE, VIOLET, PINK]
ROW_COLOR = {0: PINK, 5: RED, 6: GREEN, 7: AMBER}
MONO = "ui-monospace,'Cascadia Mono',Consolas,'SF Mono',Menlo,'DejaVu Sans Mono',monospace"

DUMP = ["OfficialK8", "Reverse Engineer", "Game Developer", "YouTuber", "",
        "MW3 (2011)", "FIFA 13", "Transport Fever", "", "C++ Rust TS Lua", "Still Patching"]

K8 = ["................",
      ".##...##..####..",
      ".##..##..##..##.",
      ".##.##...##..##.",
      ".####....##..##.",
      ".###......####..",
      ".####....##..##.",
      ".##.##...##..##.",
      ".##..##..##..##.",
      ".##...##..####..",
      "................"]


def font_css(weights, text):
    css = ""
    for name, weight in weights:
        f = TTFont(FONTS / f"IsothermSans-{name}.ttf", recalcTimestamp=False)
        o = subset.Options()
        o.layout_features = ["kern", "liga"]
        s = subset.Subsetter(o)
        s.populate(text=text)
        s.subset(f)
        f.flavor = "woff2"
        b = io.BytesIO()
        f.save(b)
        data = base64.b64encode(b.getvalue()).decode()
        css += f"@font-face{{font-family:Iso;font-weight:{weight};src:url(data:font/woff2;base64,{data}) format('woff2')}}"
    return css


def svg(w, h, title, css, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
            f"<title>{escape(title)}</title><style>{css}</style>"
            f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="14" fill="{BG}" stroke="{LINE}" stroke-width="2"/>{body}</svg>')


def banner():
    rng = random.Random(8)
    w, rowh, colw = 1200, 38, 42
    x0, y0, ax = 156, 34, 868
    h = y0 * 2 + rowh * len(DUMP)
    css = (f"text{{font:20px {MONO}}}.c{{text-anchor:middle}}"
           ".p{animation:patch .45s steps(2,end) backwards}@keyframes patch{from{opacity:0}}"
           ".f{animation:blip 9s steps(1,end) infinite}@keyframes blip{0%,3%{opacity:0}3.1%,100%{opacity:1}}"
           ".cur{animation:cur 1.1s steps(1,end) infinite}@keyframes cur{50%{opacity:0}}"
           ".h{animation:hue 12s linear infinite}@keyframes hue{" + "".join(f"{i*100/6:.1f}%{{fill:{k}}}" for i, k in enumerate(CYCLE + CYCLE[:1])) + "}"
           ".s{opacity:0;animation:sheen 6s linear infinite}@keyframes sheen{0%,9%,100%{opacity:0}4%{opacity:.6}}"
           ".t{animation:type .7s steps(16,end) backwards}@keyframes type{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}"
           "@media (prefers-reduced-motion:reduce){.p,.f,.cur,.s,.t,.h{animation:none}}")
    b = []
    for r, line in enumerate(DUMP):
        data = line.encode("ascii").ljust(16, b"\0")
        assert len(data) == 16, line
        top = y0 + r * rowh
        base = top + 26
        b.append(f'<text x="36" y="{base}" fill="{DIM}" textLength="96">{0x14008000 + r*16:08X}</text>')
        for c, byte in enumerate(data):
            cx = x0 + c * colw + colw / 2
            hx = f"{byte:02X}"
            b.append(f'<text class="c" x="{cx}" y="{base}" fill="{DIM}">{hx}</text>')
            if K8[r][c] == "#":
                delay = 0.35 + c * 0.07 + r * 0.03 + rng.random() * 0.25
                phase = (c + r) / 26
                cell = (f'<rect class="h" style="animation-delay:{-12*phase:.2f}s" x="{cx-colw/2+1}" y="{top+1}" width="{colw-2}" height="{rowh-2}" rx="3" fill="{CYCLE[int(phase*6)]}"/>'
                        f'<text class="c" x="{cx}" y="{base}" fill="{BG}" font-weight="700">{hx}</text>')
                cell += (f'<rect class="s" style="animation-delay:{3 + (c + r)*0.07:.2f}s" x="{cx-colw/2+1}" y="{top+1}" '
                         f'width="{colw-2}" height="{rowh-2}" rx="3" fill="#fff"/>')
                if rng.random() < 0.22:
                    cell = f'<g class="f" style="animation-delay:{4 + rng.random()*9:.2f}s">{cell}</g>'
                b.append(f'<g class="p" style="animation-delay:{delay:.2f}s">{cell}</g>')
        if line:
            b.append(f'<text x="{ax}" y="{base}" fill="{ROW_COLOR.get(r, INK)}" class="t" style="font-size:28px;animation-delay:{0.3 + r*0.16:.2f}s" xml:space="preserve" '
                     f'textLength="{len(line)*17.4:.1f}">{escape(line)}</text>')
        pad = 16 - len(line)
        if pad:
            b.append(f'<text x="{ax+len(line)*17.4:.1f}" y="{base}" fill="{LINE}" style="font-size:28px" '
                     f'textLength="{pad*17.4:.1f}">{"."*pad}</text>')
    lx = ax + len(DUMP[-1]) * 17.4
    b.append(f'<rect class="cur" x="{lx+2:.1f}" y="{y0+rowh*(len(DUMP)-1)+7}" width="14" height="26" fill="{RED}"/>')
    b.append(f'<path d="M{ax-20} {y0}V{h-y0}" stroke="{LINE}" stroke-width="2"/>')
    (OUT / "banner.svg").write_text(svg(w, h, "OfficialK8: reverse engineer, game developer, YouTuber", css, "".join(b)), encoding="utf-8")


ICONS = {
    "scope": ["......#......", "......#......", "...#######...", "..#...#...#..", ".#....#....#.", ".#.........#.",
              "####..#..####", ".#.........#.", ".#....#....#.", "..#...#...#..", "...#######...", "......#......", "......#......"],
    "ball": ["...#####...", "..#..#..#..", ".#...#...#.", "#...###...#", "#..#####..#", "###.###.###",
             "#...#.#...#", "#..#...#..#", ".###...###.", "..#.....#..", "...#####..."],
    "fan": ["......#####", ".....#.....", ".....#.....", "....#..####", "....#.#....", "######.....",
            "....#.#....", "....#..####", ".....#.....", ".....#.....", "......#####"],
    "train": ["...#####...", ".#########.", ".#...#...#.", ".#...#...#.", ".#...#...#.", ".#########.",
              ".#.#####.#.", ".#########.", "..#######..", "..#.....#..", ".#.......#."],
    "dance": ["....###...#", "....###..##", "....###.##.", ".....####..", "..#####....", ".##.###....",
              "##..###....", ".#..####...", "...##..##..", "..##....##.", ".##.....##."],
}


DANCE2 = ["#...###...#", "##..###..##", ".##.###.##.", "..#######..", "....###....", "....###....",
          "...#####...", "..##...##..", ".##.....##.", "..##...##..", "...#...#..."]

ICON_CSS = {
    "scope": ".i{animation:aim 5s steps(1,end) infinite}@keyframes aim{0%{transform:translate(0,0)}15%{transform:translate(-8px,4px)}"
             "30%{transform:translate(4px,-6px)}45%,60%{transform:translate(0,0)}62%{transform:translate(0,-16px)}66%{transform:translate(0,-8px)}70%{transform:translate(0,0)}}"
             ".hit{opacity:0;animation:hit 5s steps(1,end) infinite}@keyframes hit{0%{opacity:0}62%{opacity:1}72%{opacity:0}}",
    "ball": ".i{transform-box:fill-box;transform-origin:center;animation:roll 4s cubic-bezier(.5,0,.3,1) infinite}"
            "@keyframes roll{0%,20%{transform:translateY(0) rotate(0)}45%{transform:translateY(-22px) rotate(180deg)}70%,100%{transform:translateY(0) rotate(360deg)}}",
    "fan": ".i rect{animation:flow 1.8s linear infinite}@keyframes flow{0%,45%,100%{opacity:.35}15%{opacity:1}}",
    "train": ".i{animation:bob .5s steps(2,end) infinite}@keyframes bob{50%{transform:translateY(-3px)}}"
             ".rail{animation:rail .8s linear infinite}@keyframes rail{to{transform:translateX(-30px)}}",
    "dance": ".d1{animation:d 1.6s steps(1,end) infinite}.d2,.d3,.d4{opacity:0;animation:d 1.6s steps(1,end) infinite}"
             ".d2{animation-delay:.4s}.d3{animation-delay:.8s}.d4{animation-delay:1.2s}@keyframes d{0%{opacity:1}25%{opacity:0}}",
}
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def pixels(rows, x, y, cell, color, flow=False):
    return "".join(f'<rect x="{x+c*cell}" y="{y+r*cell}" width="{cell-2}" height="{cell-2}" rx="1.5" fill="{color}"'
                   + (f' style="animation-delay:{c*0.1:.1f}s"' if flow else "") + "/>"
                   for r, row in enumerate(rows) for c, ch in enumerate(row) if ch == "#")


def icon(name, x, y, cell, color):
    rows = ICONS[name]
    if name == "dance":
        frames = [rows, DANCE2, [r[::-1] for r in rows], DANCE2]
        return "".join(f'<g class="d{i+1}">{pixels(f, x, y, cell, color)}</g>' for i, f in enumerate(frames))
    out = f'<g class="i">{pixels(rows, x, y, cell, color, name == "fan")}</g>'
    size = len(rows) * cell
    if name == "scope":
        m = x + size / 2 - 1
        n = y + size / 2 - 1
        out += "".join(f'<path class="hit" d="M{m+a*24} {n+b*24}L{m+a*48} {n+b*48}" stroke="{INK}" stroke-width="7"/>'
                       for a in (-1, 1) for b in (-1, 1))
    if name == "train":
        dashes = "".join(f'<rect x="{x-15+i*30}" y="{y+size+8}" width="16" height="6" rx="1.5" fill="{DIM}"/>' for i in range(6))
        out += (f'<clipPath id="r"><rect x="{x-15}" y="{y+size}" width="{size+30}" height="20"/></clipPath>'
                f'<g clip-path="url(#r)"><g class="rail">{dashes}</g></g>')
    return out


def card(file, name, lines, foot, ic, wide=False):
    color = PROJECT[name]
    w, h = (1200, 270) if wide else (590, 250)
    size, body, lead = (56, 26, 38) if wide else (36, 22, 30)
    cell = 16 if wide else 10
    pad = 40 if wide else 30
    n = len(ICONS[ic])
    css = font_css([("ExtraBold", 800), ("Medium", 500)], name + "".join(lines) + "".join(foot)) + "text{font-family:Iso,system-ui,sans-serif}" + ICON_CSS[ic]
    ty = 88 if wide else 66
    b = [f'<text x="{pad}" y="{ty}" fill="{INK}" font-size="{size}" font-weight="800">{escape(name)}</text>']
    for i, l in enumerate(lines):
        b.append(f'<text x="{pad}" y="{ty + (52 if wide else 42) + i*lead}" fill="{MID}" font-size="{body}" font-weight="500">{escape(l)}</text>')
    turn = 3 * len(foot)
    if len(foot) > 1:
        share = 100 / len(foot)
        css += (f".r{{opacity:0;animation:r {turn}s infinite}}.r0{{opacity:1}}@keyframes r{{0%{{opacity:0;transform:translateY(10px)}}"
                f"3%,{share-3:.0f}%{{opacity:1;transform:none}}{share:.0f}%,100%{{opacity:0;transform:translateY(-10px)}}}}")
    for i, l in enumerate(foot):
        cls = f' class="r r{i}" style="animation-delay:{i*3}s"' if len(foot) > 1 else ""
        b.append(f'<text{cls} x="{pad}" y="{h-pad+4}" fill="{color}" font-size="{body-3}" font-weight="500">{escape(l)}</text>')
    css += STILL
    iy = (h - n * cell) / 2 if wide else pad
    b.append(icon(ic, w - pad - n * cell, iy, cell, color))
    b.append(f'<rect x="{pad}" y="0" width="{120 if wide else 70}" height="6" fill="{color}"/>')
    (OUT / file).write_text(svg(w, h, name, css, "".join(b)), encoding="utf-8")


FACE = "text{font-family:Iso,system-ui,sans-serif;font-weight:500}.x{font-weight:800}"


def fonts(text):
    return font_css([("ExtraBold", 800), ("Medium", 500)], text) + FACE


def day(iso):
    return datetime.date.fromisoformat(iso)


def activity():
    days = [(day(d), n, p) for d, n, p in DATA["days"]]
    asof = days[-1][0]
    # A season runs 1 July to 30 June, so the chart starts over every July.
    start = datetime.date(asof.year if asof.month >= 7 else asof.year - 1, 7, 1)
    days = [x for x in days if x[0] >= start]
    slots = max(len(days), 92)  # early in a season, leave room for three months
    w, h, pad, base, tall = 1200, 490, 40, 372, 160
    step = (w - 2 * pad) / slots
    total = sum(n for _, n, _ in days)
    peak = max(max(n for _, n, _ in days), 1)
    big, sub = f"{total:,}", "contributions since July"
    note = f"Last updated {asof.day} {asof:%B %Y}. Each bar is a day, coloured by the project with the most commits."
    pk = next((i for i, x in enumerate(days) if x[1] == peak), None)
    label = f"{peak} on {days[pk][0].day} {days[pk][0]:%B}" if pk is not None else ""
    axis = [start + datetime.timedelta(i) for i in range(slots)]
    months = [(i, f"{a:%b}") for i, a in enumerate(axis) if a.day == 1 and i < slots - 8]
    legend = [(n, c) for n, c in PROJECT.items()] + [("Other", VIOLET)]
    css = fonts(big + sub + note + label + "".join(m for _, m in months) + "".join(n for n, _ in legend))
    css += (f".b{{transform-origin:0 {base}px;animation:grow .7s cubic-bezier(.2,.8,.2,1) backwards}}@keyframes grow{{from{{transform:scaleY(0)}}}}"
            ".k{animation:show .4s 2.6s backwards}@keyframes show{from{opacity:0}}"
            f".w{{animation:sweep 7s 4s linear infinite}}@keyframes sweep{{0%{{transform:translateX(0);opacity:.9}}45%{{transform:translateX({w-2*pad}px);opacity:.9}}46%,100%{{transform:translateX({w-2*pad}px);opacity:0}}}}") + STILL
    b = [f'<text class="x" x="{pad}" y="104" fill="{INK}" font-size="84">{big}</text>',
         f'<text x="{pad}" y="146" fill="{INK}" font-size="30">{sub}</text>',
         f'<text x="{pad}" y="180" fill="{MID}" font-size="20">{note}</text>',
         f'<path d="M{pad} {base+1}H{w-pad}" stroke="{LINE}" stroke-width="2"/>']
    for i, (a, n, p) in enumerate(days):
        x = pad + i * step
        if n:
            bh = max(3, n / peak * tall)
            b.append(f'<rect class="b" style="animation-delay:{0.2+i*2/len(days):.2f}s" x="{x:.1f}" y="{base-bh:.1f}" width="{max(step-1.4, 1.5):.1f}" height="{bh:.1f}" rx="1" fill="{PROJECT.get(p, VIOLET)}"/>')
    if pk is not None:
        right = pk < slots * 0.75
        b.append(f'<text class="k" x="{pad+pk*step+(step+8 if right else -8):.1f}" y="{base-tall+18}" text-anchor="{"start" if right else "end"}" fill="{INK}" font-size="23">{label}</text>')
    for i, m in months:
        b.append(f'<text x="{pad+i*step:.1f}" y="{base+30}" fill="{MID}" font-size="20">{m}</text>')
    x = pad
    for n, c in legend:
        b.append(f'<rect x="{x}" y="{h-46}" width="16" height="16" rx="3" fill="{c}"/><text x="{x+24}" y="{h-31}" fill="{INK}" font-size="20">{escape(n)}</text>')
        x += 24 + len(n) * 11.4 + 40
    b.append(f'<rect class="w" x="{pad}" y="{base-tall}" width="2" height="{tall}" fill="{INK}" opacity="0"/>')
    (OUT / "activity.svg").write_text(svg(w, h, f"{big} {sub}", css, "".join(b)), encoding="utf-8")


def flexes():
    counts = [n for _, n, _ in DATA["days"]]
    week = max(sum(counts[i:i+7]) for i in range(len(counts) - 6))
    tiles = [(sum(DATA["commits"].values()), f"commits in {sum(1 for v in DATA['commits'].values() if v)} public repos", RED),
             (sum(DATA["downloads"].values()), "release downloads", AMBER),
             (sum(DATA["releases"].values()), "releases shipped", GREEN),
             (week, "contributions in my best week", BLUE),
             (max(counts), "contributions in one day", VIOLET),
             (sum(n >= 100 for n in counts), "days with 100+ contributions", PINK)]
    w, h, tw, th, gap = 1200, 420, 386, 200, 21
    size, adv, line = 84, 53, 96
    css = fonts("0123456789," + "".join(t for _, t, _ in tiles)) + ".n{animation:roll 1.8s cubic-bezier(.15,.8,.2,1) backwards}@keyframes roll{from{transform:translateY(0)}}" + STILL
    b = []
    for i, (value, text, color) in enumerate(tiles):
        x, y = (i % 3) * (tw + gap), (i // 3) * (th + 20)
        b.append(f'<rect x="{x+1}" y="{y+1}" width="{tw-2}" height="{th-2}" rx="14" fill="{color}"/>')
        b.append(f'<clipPath id="c{i}"><rect x="{x}" y="{y+28}" width="{tw}" height="{line-4}"/></clipPath><g clip-path="url(#c{i})">')
        cx = x + 28
        for j, ch in enumerate(f"{value:,}"):
            if ch == ",":
                b.append(f'<text class="x" x="{cx}" y="{y+104}" fill="{BG}" font-size="{size}">,</text>')
                cx += 25
                continue
            strip = [str(k % 10) for k in range(10 + int(ch) + 1)]
            col = "".join(f'<text class="x" x="{cx+adv/2}" y="{y+104+k*line}" text-anchor="middle" fill="{BG}" font-size="{size}">{s}</text>' for k, s in enumerate(strip))
            up = -(len(strip) - 1) * line
            b.append(f'<g class="n" style="transform:translateY({up}px);animation-delay:{0.2+i*0.12+j*0.1:.2f}s">{col}</g>')
            cx += adv
        b.append(f'</g><text x="{x+30}" y="{y+162}" fill="{BG}" font-size="23">{escape(text)}</text>')
    # no outer panel here: the tiles are the panel
    title = "; ".join(f"{v:,} {t}" for v, t, _ in tiles)
    (OUT / "flexes.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
        f"<title>{escape(title)}</title><style>{css}</style>{''.join(b)}</svg>", encoding="utf-8")


def languages():
    top = DATA["languages"][:6]
    rest = 1 - sum(v for _, v in top)
    rows = [(n, v, c) for (n, v), c in zip(top, [BLUE, RED, GREEN, AMBER, VIOLET, PINK])]
    if rest > 0.005:
        rows.append(("Other", rest, DIM))
    w, h, pad = 1200, 250, 40
    head, note = "What I write", "Average share of each language across my public projects"
    css = fonts(head + note + "0123456789%" + "".join(n for n, _, _ in rows))
    css += ".g{transform-origin:40px 0;animation:g 1.4s .3s cubic-bezier(.2,.8,.2,1) backwards}@keyframes g{from{transform:scaleX(0)}}" + STILL
    b = [f'<text class="x" x="{pad}" y="66" fill="{INK}" font-size="36">{head}</text>',
         f'<text x="{pad}" y="98" fill="{MID}" font-size="20">{note}</text>', '<g class="g">']
    x, span = pad, w - 2 * pad
    for n, v, c in rows:
        b.append(f'<rect x="{x:.1f}" y="124" width="{max(v*span-3, 2):.1f}" height="38" rx="4" fill="{c}"/>')
        x += v * span
    b.append("</g>")
    slot = span / len(rows)
    for i, (n, v, c) in enumerate(rows):
        lx = pad + i * slot
        b.append(f'<rect x="{lx:.1f}" y="188" width="14" height="14" rx="3" fill="{c}"/><text x="{lx+22:.1f}" y="202" fill="{INK}" font-size="20">{escape(n)}</text>'
                 f'<text x="{lx+22:.1f}" y="227" fill="{MID}" font-size="20">{v*100:.0f}%</text>')
    (OUT / "languages.svg").write_text(svg(w, h, head, css, "".join(b)), encoding="utf-8")


def made(name):
    return f"{DATA['commits'][name]:,} commits"


banner()
flexes()
activity()
languages()
card("ncp.svg", "MW32011NCP",
     ["Native patches for Modern Warfare 3 (2011). Controller support,", "Vulkan and DLSS, netcode security fixes and a plugin API."],
     ["DLSS in a 2011 game", f"{DATA['downloads']['MW32011NCP']:,} downloads", made("MW32011NCP"), f"{DATA['releases']['MW32011NCP']} releases"], "scope", wide=True)
card("fut13.svg", "FUT13Enhanced", ["FIFA 13 Ultimate Team, revived", "after EA shut it down. A local", "server stands in for EA's."], ["Rust, pre-alpha", made("FUT13Enhanced")], "ball")
card("oneencode.svg", "OneEncode", ["Decode a stream once, send it", "to every platform, and rerun", "old streams while you're away."], ["TypeScript, beta", made("OneEncode")], "fan")
card("tf3.svg", "TF3OpenAPI", ["An expansion for Transport", "Fever 3, built inside the", "game's own process."], ["C++ and Lua, pre-release", made("TF3OpenAPI")], "train")
card("emotes.svg", "VI-MW3-Emotes", ["Fortnite-style emotes for GTA VI", "and MW3. Nearby soldiers put", "their guns down and dance."], ["C++, maintained fork", "1,200+ emotes for a 2011 game"], "dance")
print({p.name: p.stat().st_size for p in OUT.glob("*.svg")})
