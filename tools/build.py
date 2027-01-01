"""Builds the profile SVGs. Run: python tools/fetch.py, then python tools/build.py
(needs fonttools and brotli). .github/workflows/charts.yml does this every hour.

Nothing on the page is typed in here. To change what it says, edit it on GitHub:
  banner roles        your profile bio
  card text, badges   each repo's description, topics, releases and README status badge
  channel buttons     the social links on your profile
A repo that draws a banner of its own (banner.svg on its branch readme-live) has that shown, full width, instead of a card.
Cards are ordered by recent commits. The first one is the big one, and new public repos
appear by themselves. picks() chooses the breakout and up-and-coming projects from the
last week of tools/history.json. tools/style.json remembers the colour each repo was given.

The banner is a real hex dump of the text beside it, with the bytes under K8 "patched".
"""
import base64, datetime, hashlib, html, io, json, random, re
from urllib.parse import quote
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
CYCLE = [RED, AMBER, GREEN, BLUE, VIOLET, PINK]
MONO = "ui-monospace,'Cascadia Mono',Consolas,'SF Mono',Menlo,'DejaVu Sans Mono',monospace"

USER = "k8se10"
REPOS = DATA["repos"]
ORDER = sorted(REPOS, key=lambda n: (-REPOS[n]["rank"], -REPOS[n]["stars"], n.lower()))
FEATURED = ORDER[:5]

STYLE = ROOT / "tools" / "style.json"
COLORS = json.loads(STYLE.read_text(encoding="utf-8")) if STYLE.exists() else {}
taken = set()
for _n in ORDER:
    if _n in FEATURED:  # the five in the activity chart must all differ
        if COLORS.get(_n) not in CYCLE or COLORS[_n] in taken:
            keep = {COLORS.get(m) for m in FEATURED if m != _n} | taken
            COLORS[_n] = next(c for c in CYCLE if c not in keep)
        taken.add(COLORS[_n])
    elif _n not in COLORS:
        COLORS[_n] = CYCLE[len(COLORS) % 6]
STYLE.write_text(json.dumps(COLORS, indent=1) + "\n", encoding="utf-8", newline="\n")
PROJECT = {n: COLORS[n] for n in FEATURED}

_medium = TTFont(FONTS / "IsothermSans-Medium.ttf")
_cmap, _hmtx, _upm = _medium.getBestCmap(), _medium["hmtx"], _medium["head"].unitsPerEm


def measure(text, size):
    return sum(_hmtx[_cmap[ord(c)]][0] if ord(c) in _cmap else _upm * 0.6 for c in text) * size / _upm


def wrap(text, size, width):
    lines = [""]
    for word in re.findall(r"\s*[^\s-]*-+(?=\w)|\s*\S+", text):  # may also break after a hyphen
        trial = (lines[-1] + word).strip()
        if measure(trial, size) <= width or not lines[-1]:
            lines[-1] = trial
        else:
            lines.append(word.strip())
    return lines


def fit(text, size, width, most):
    """Whole sentences if they fit, otherwise as many words as fit and an ellipsis."""
    good = []
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    for i in range(1, len(parts) + 1):
        lines = wrap(" ".join(parts[:i]), size, width)
        if len(lines) > most:
            break
        good = lines
    if good:
        return good
    words = parts[0].split()
    while words:
        words.pop()
        lines = wrap(" ".join(words).rstrip(" ,;:-—") + "...", size, width)
        if len(lines) <= most:
            return lines
    return []


def short(text, n=16):
    text = text.encode("ascii", "ignore").decode().strip()
    return text if len(text) <= n else text[:n-2].rstrip() + ".."


def nice(day_):
    return f"{day_.day} {day_:%b}"


HANDLE = (re.search(r"\(([^)]+)\)", DATA["name"]) or [None, DATA["name"]])[1]
ROLES = [" ".join("YouTuber" if w.lower() == "youtuber" else w[:1].upper() + w[1:] for w in part.split())
         for part in re.split(r"\s*(?:,|&|\||/|\band\b)\s*", DATA["bio"].strip().rstrip(".")) if part][:3]


def dump():
    langs = ""
    for n, _ in DATA["languages"]:
        if len(langs) + len(n) + 1 <= 16:
            langs = (langs + " " + n).strip()
    last = "Last push " + nice(datetime.date.fromisoformat(DATA["last_commit"])) if DATA["last_commit"] else ""
    roles = [short(r) for r in ROLES] + [""] * (3 - len(ROLES))
    games = [short(n) for n in ORDER[:3]] + [""] * (3 - len(ORDER[:3]))
    return [short(HANDLE), *roles, "", *games, "", short(langs), last]


DUMP = dump()
ROW_COLOR = {0: PINK, **{5 + i: COLORS[n] for i, n in enumerate(ORDER[:3])}}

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
    (OUT / "banner.svg").write_text(svg(w, h, HANDLE + ": " + ", ".join(ROLES), css, "".join(b)), encoding="utf-8")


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
    # Digits are layers that move on their own; ICON_CSS says how.
    "screens": [".............",
              ".............",
              "######.######",
              "#1...#.#....#",
              "#11..#.#....#",
              "#111.#.#....#",
              "#1...#.#....#",
              "######.######",
              "..##.....##..",
              ".####...####.",
              ".............",
              ".............",
              "............."],
    "archive": ["...1111111...",
              "..111111111..",
              "..11.1.1.11..",
              "..111111111..",
              "...1111111...",
              "....11.......",
              "....1........",
              ".............",
              "##.........##",
              "##.........##",
              "##.........##",
              "#############",
              "#############"],
    "glyph": [".....###.....",
              ".....###.....",
              "....#####....",
              "....##.##....",
              "...##...##...",
              "...##...##...",
              "..##.....##..",
              "..#########..",
              "..#########..",
              ".##.......##.",
              ".##.......##.",
              "##.........##",
              "##.........##"],
    "cube": ["......#......",
              "....##1##....",
              "..##11111##..",
              "##111111111##",
              "#2##11111##3#",
              "#222##1##333#",
              "#22222#33333#",
              "#22222#33333#",
              "#22222#33333#",
              "##2222#3333##",
              "..##22#33##..",
              "....#####....",
              "......#......"],
    "neural": ["###..###.....",
              "###11###.....",
              "###..###1....",
              "...1....1....",
              "....1....1...",
              ".....###..###",
              ".....###11###",
              ".....###..###",
              "....1....1...",
              "...1....1....",
              "###..###1....",
              "###11###.....",
              "###..###....."],
    "markdown": [".............",
              ".............",
              ".............",
              "##...##...1..",
              "###.###...1..",
              "#######...1..",
              "##.#.##...1..",
              "##...##.11111",
              "##...##..111.",
              "##...##...1..",
              ".............",
              ".............",
              "............."],
    "gamepad": [".............",
              ".............",
              "..###...###..",
              ".###########.",
              "###.#####.###",
              "##...###.#.##",
              "###.#####.###",
              "#############",
              "####.....####",
              "###.......###",
              ".#.........#.",
              ".............",
              "............."],
    "terminal": [".............",
              "#############",
              "#############",
              "#...........#",
              "#.#.........#",
              "#..#........#",
              "#...#.......#",
              "#..#........#",
              "#.#..1111...#",
              "#...........#",
              "#...........#",
              "#############",
              "............."],
    "globe": ["....#####....",
              "..##..#..##..",
              ".#...###...#.",
              ".#..#.#.#..#.",
              "#...#.#.#...#",
              "#...#.#.#...#",
              "#############",
              "#...#.#.#...#",
              "#...#.#.#...#",
              ".#..#.#.#..#.",
              ".#...###...#.",
              "..##..#..##..",
              "....#####...."],
    "robot": ["......#......",
              "......#......",
              "..#########..",
              "..#.......#..",
              "..#.1...1.#..",
              "###.1...1.###",
              "###.......###",
              "..#..###..#..",
              "..#.......#..",
              "..#########..",
              "....#...#....",
              "..#########..",
              "............."],
    "phone": ["...#######...",
              "...#..#..#...",
              "...#######...",
              "...#.....#...",
              "...#.111.#...",
              "...#.111.#...",
              "...#.....#...",
              "...#.111.#...",
              "...#.....#...",
              "...#.....#...",
              "...#######...",
              "...###.###...",
              "...#######..."],
    "music": ["....########.",
              "....########.",
              "....#......#.",
              "....#......#.",
              "....#......#.",
              "....#......#.",
              "....#......#.",
              "....#......#.",
              "..###....###.",
              ".####...####.",
              ".####...####.",
              "..##.....##..",
              "............."],
}


THIN_A = ["......#......",
              "......#......",
              ".....#.#.....",
              ".....#.#.....",
              "....#...#....",
              "....#...#....",
              "...#.....#...",
              "...#######...",
              "..#.......#..",
              "..#.......#..",
              ".#.........#.",
              ".#.........#.",
              "#...........#"]
BOLD_A = ["....#####....",
              "....#####....",
              "...#######...",
              "...###.###...",
              "..####.####..",
              "..###...###..",
              "..###...###..",
              ".###########.",
              ".###########.",
              ".###########.",
              "####.....####",
              "####.....####",
              "####.....####"]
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
    # --c is the size of one pixel cell
    "screens": ".l1{fill:#f1f3ee;animation:hop 4s ease-in-out infinite}@keyframes hop{0%,20%,100%{transform:none}50%,70%{transform:translateX(calc(var(--c)*7))}}",
    "archive": ".l1{animation:drop 3s ease-in infinite}@keyframes drop{0%{opacity:0;transform:translateY(calc(var(--c)*-1))}15%,45%{opacity:1;transform:none}75%{opacity:1;transform:translateY(calc(var(--c)*4))}85%,100%{opacity:0;transform:translateY(calc(var(--c)*4))}}",
    "cube": ".l1,.l2,.l3{opacity:.15;animation:face 3s infinite}.l2{animation-delay:1s}.l3{animation-delay:2s}@keyframes face{0%,60%,100%{opacity:.15}20%{opacity:.75}}",
    "markdown": ".l1{animation:dip 1.4s ease-in-out infinite}@keyframes dip{0%,100%{transform:translateY(calc(var(--c)*-1))}50%{transform:translateY(var(--c))}}",
    "terminal": ".l1{animation:blink 1.1s steps(1,end) infinite}@keyframes blink{50%{opacity:0}}",
    "robot": ".l1{animation:blink 3s steps(1,end) infinite}@keyframes blink{0%{opacity:1}90%{opacity:0}96%{opacity:1}}",
    "neural": ".l1{animation:fire 1.6s ease-in-out infinite}@keyframes fire{0%,100%{opacity:.2}50%{opacity:1}}",
    "phone": ".l1{animation:ping 1.8s infinite}@keyframes ping{0%,100%{opacity:.3}50%{opacity:1}}",
    "gamepad": ".i{animation:rumble 2.4s steps(1,end) infinite}@keyframes rumble{0%,20%{transform:none}5%,15%{transform:translateX(3px)}10%{transform:translateX(-3px)}}",
    "music": ".i{animation:beat 1s ease-in-out infinite}@keyframes beat{50%{transform:translateY(-4px)}}",
}
ICON_CSS["glyph"] = ICON_CSS["dance"]
STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def pixels(rows, x, y, cell, color, flow=False, mark="#"):
    return "".join(f'<rect x="{x+c*cell}" y="{y+r*cell}" width="{cell-2}" height="{cell-2}" rx="1.5" fill="{color}"'
                   + (f' style="animation-delay:{c*0.1:.1f}s"' if flow else "") + "/>"
                   for r, row in enumerate(rows) for c, ch in enumerate(row) if ch == mark)


# tools/icons.json says which icon each repo has. A new repo gets the first unused one whose
# words match its name, topics or description, and keeps it. No match means a pixel pattern.
ICON_WORDS = [("robot", "bot|ai|agent|llm|assistant"), ("phone", "android|ios|mobile|phone|apk"),
              ("music", "music|audio|sound|song|midi|spotify"), ("gamepad", "game|games|mod|mods|modding|controller|roblox|godot|unity|emulator"),
              ("globe", "web|website|browser|http|network|server|proxy"), ("terminal", "cli|terminal|shell|script|tool|tools|windows|linux|automation")]
ICON_FILE = ROOT / "tools" / "icons.json"
ICON_FOR = json.loads(ICON_FILE.read_text(encoding="utf-8")) if ICON_FILE.exists() else {}
for _n in ORDER:
    if _n not in ICON_FOR:
        about = " ".join([_n, REPOS[_n]["description"], *REPOS[_n]["topics"]]).lower()
        found = next((i for i, words in ICON_WORDS if i not in ICON_FOR.values() and re.search(rf"(?<![a-z])(?:{words})(?![a-z])", about)), None)
        if found:
            ICON_FOR[_n] = found
ICON_FILE.write_text(json.dumps(ICON_FOR, indent=1) + "\n", encoding="utf-8", newline="\n")


def pattern(name):
    """A mirrored pixel mark drawn from the repo's name, for repos without their own icon."""
    bits = int(hashlib.sha256(name.encode()).hexdigest(), 16)
    rows = []
    for r in range(11):
        half = "".join("#" if bits >> (r * 6 + c) & 1 else "." for c in range(6))
        rows.append(half + half[4::-1])
    return rows


def icon(name, x, y, cell, color):
    if name not in ICONS:
        return f'<g class="i">{pixels(pattern(name), x, y, cell, color, True)}</g>'
    rows = ICONS[name]
    if name in ("dance", "glyph"):
        frames = [rows, DANCE2, [r[::-1] for r in rows], DANCE2] if name == "dance" else [rows, BOLD_A, rows, THIN_A]
        return "".join(f'<g class="d{i+1}">{pixels(f, x, y, cell, color)}</g>' for i, f in enumerate(frames))
    out = f'<g class="i">{pixels(rows, x, y, cell, color, name == "fan")}</g>'
    for k in "123":
        layer = pixels(rows, x, y, cell, "inherit" if name == "screens" else color, mark=k)
        if layer:
            out += f'<g class="l{k}" style="--c:{cell}px">{layer}</g>'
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


def count(n, word):
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def facts(name):
    r = REPOS[name]
    out = [", ".join(x for x in (r["language"], "fork" if r["fork"] else "", r["status"]) if x)]
    if DATA["commits"][name]:
        out.append(count(DATA["commits"][name], "commit"))
    if DATA["downloads"][name]:
        out.append(count(DATA["downloads"][name], "download"))
    if DATA["releases"][name]:
        out.append(count(DATA["releases"][name], "release") + (f", latest {r['latest']}" if r["latest"] else ""))
    if r["stars"]:
        out.append(count(r["stars"], "star"))
    out.append(f"Updated {nice(datetime.date.fromisoformat(r['pushed']))}")
    return [x for x in out if x]


def card(name, kind):
    color = COLORS[name]
    w, h, size, body, lead, cell, pad, most, first = {
        "big": (1200, 320, 56, 26, 38, 16, 40, 3, 52),
        "mid": (590, 290, 36, 21, 28, 10, 30, 5, 40),
        "small": (590, 220, 30, 20, 26, 8, 28, 3, 36)}[kind]
    ic = ICON_FOR.get(name, name)
    n = len(ICONS.get(ic, pattern(name)))
    size = min(size, int(size * (w - 2 * pad - n * cell - 16) / (measure(name, size) * 1.06)))  # clear of the icon
    lines = fit(REPOS[name]["description"], body, w - 2 * pad - n * cell - 24, most)
    foot = facts(name)
    css = (font_css([("ExtraBold", 800), ("Medium", 500)], name + "".join(lines) + "".join(foot))
           + "text{font-family:Iso,system-ui,sans-serif}" + ICON_CSS.get(ic, ICON_CSS["fan"]))
    ty = pad + size * 0.86
    b = [f'<text x="{pad}" y="{ty:.0f}" fill="{INK}" font-size="{size}" font-weight="800">{escape(name)}</text>']
    for i, l in enumerate(lines):
        b.append(f'<text x="{pad}" y="{ty + first + i*lead:.0f}" fill="{MID}" font-size="{body}" font-weight="500">{escape(l)}</text>')
    turn = 3 * len(foot)
    if len(foot) > 1:
        share = 100 / len(foot)
        css += (f".r{{opacity:0;animation:r {turn}s infinite}}.r0{{opacity:1}}@keyframes r{{0%{{opacity:0;transform:translateY(10px)}}"
                f"3%,{share-3:.0f}%{{opacity:1;transform:none}}{share:.0f}%,100%{{opacity:0;transform:translateY(-10px)}}}}")
    for i, l in enumerate(foot):
        cls = f' class="r r{i}" style="animation-delay:{i*3}s"' if len(foot) > 1 else ""
        b.append(f'<text{cls} x="{pad}" y="{h-pad+4}" fill="{color}" font-size="{max(body-3, 19)}" font-weight="500">{escape(l)}</text>')
    css += STILL
    iy = (h - n * cell) / 2 if kind == "big" else pad
    b.append(icon(ic, w - pad - n * cell, iy, cell, color))
    b.append(f'<rect x="{pad}" y="0" width="{120 if kind == "big" else 70}" height="6" fill="{color}"/>')
    (OUT / f"repo-{name}.svg").write_text(svg(w, h, name, css, "".join(b)), encoding="utf-8")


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
    legend = [(n, c) for n, c in PROJECT.items()] + [("Other", MID)]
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
            b.append(f'<rect class="b" style="animation-delay:{0.2+i*2/len(days):.2f}s" x="{x:.1f}" y="{base-bh:.1f}" width="{max(step-1.4, 1.5):.1f}" height="{bh:.1f}" rx="1" fill="{PROJECT.get(p, MID)}"/>')
    if pk is not None:
        right = pk < slots * 0.75
        b.append(f'<text class="k" x="{pad+pk*step+(step+8 if right else -8):.1f}" y="{base-tall+18}" text-anchor="{"start" if right else "end"}" fill="{INK}" font-size="23">{label}</text>')
    for i, m in months:
        b.append(f'<text x="{pad+i*step:.1f}" y="{base+30}" fill="{MID}" font-size="20">{m}</text>')
    x = pad
    for n, c in legend:
        b.append(f'<rect x="{x}" y="{h-46}" width="16" height="16" rx="3" fill="{c}"/><text x="{x+24}" y="{h-31}" fill="{INK}" font-size="20">{escape(n)}</text>')
        x += 24 + measure(n, 20) + 32
    b.append(f'<rect class="w" x="{pad}" y="{base-tall}" width="2" height="{tall}" fill="{INK}" opacity="0"/>')
    (OUT / "activity.svg").write_text(svg(w, h, f"{big} {sub}", css, "".join(b)), encoding="utf-8")


def flexes():
    counts = [n for _, n, _ in DATA["days"]]
    week = max(sum(counts[i:i+7]) for i in range(len(counts) - 6))
    streak = run = 0
    for n in counts:
        run = run + 1 if n else 0
        streak = max(streak, run)
    tiles = [(sum(DATA["commits"].values()), f"commits in {sum(1 for v in DATA['commits'].values() if v)} public repos", RED),
             (sum(DATA["downloads"].values()), "release downloads", AMBER),
             (sum(DATA["releases"].values()), "releases shipped", GREEN),
             (week, "contributions in my best week", BLUE),
             (max(counts), "contributions in one day", VIOLET),
             (sum(n >= 100 for n in counts), "days with 100+ contributions", PINK),
             (streak, "days in my longest streak", GREEN),
             (sum(v >= 0.001 for _, v in DATA["languages"]), "languages used", PINK),
             (sum(r["stars"] for r in REPOS.values()), "stars earned", RED)]
    w, h, tw, th, gap = 1200, 640, 386, 200, 21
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


HISTORY = json.loads((ROOT / "tools" / "history.json").read_text(encoding="utf-8"))
THROUGH = day(HISTORY["through"]) if HISTORY["through"] else None  # newest day GitHub has clone counts for


def cloned(name, ago, end=None):
    """[clones, unique cloners] of a repo, so many days before the end, or before its own newest day.
    GitHub counts some repos later than others, and a day still missing must not look like a drop."""
    kept = HISTORY["clones"].get(name)
    if not kept:
        return [0, 0]
    return kept.get(((end or day(max(kept))) - datetime.timedelta(ago)).isoformat(), [0, 0])


def cloners(name, first, last):
    return sum(cloned(name, i)[1] for i in range(first, last))


def gains(kind):
    """New downloads or stars per day and repo: {day: {repo: count}}. Starts the day after the first snapshot."""
    snaps = sorted(HISTORY[kind].items())
    out = {}
    for (d0, a), (d1, b) in zip(snaps, snaps[1:]):
        out[d1] = {n: max(0, v - a.get(n, 0)) for n, v in b.items() if n in a or REPOS.get(n, {}).get("created", "") > d0}
    return out


GAINS, STARRED = gains("downloads"), gains("stars")
NOW = day(max(HISTORY["downloads"]))


def lately(new, name):
    return sum(g.get(name, 0) for d, g in new.items() if (NOW - day(d)).days < 7)


WEEK = {n: {"cloners": cloners(n, 0, 7), "before": cloners(n, 7, 14),
            "downloads": lately(GAINS, n), "stars": lately(STARRED, n)} for n in ORDER}


def age(name):
    return ((THROUGH or NOW) - day(REPOS[name]["created"])).days


def growth(name):
    return WEEK[name]["cloners"] / max(WEEK[name]["before"], 1)


def picks():
    """Breakout: at least two weeks old, 20 or more cloners this week, and the biggest growth of 1.5x or more.
    Up and coming: under two months old, with the most cloners, downloads and stars this week."""
    out = [n for n in ORDER if age(n) >= 14 and WEEK[n]["cloners"] >= 20 and growth(n) >= 1.5]
    hot = max(out, key=growth, default=None)
    busy = lambda n: WEEK[n]["cloners"] + WEEK[n]["downloads"] + WEEK[n]["stars"]
    new = max((n for n in ORDER if age(n) < 60 and n != hot and busy(n)), key=busy, default=None)
    return hot, new


BREAKOUT, UPCOMING = picks()
RISE = (".b{transform-origin:0 var(--y);animation:grow .7s cubic-bezier(.2,.8,.2,1) backwards}"
        "@keyframes grow{from{transform:scaleY(0)}}")


def widget(file, value, word, when, bars, ends, tip):
    """A headline with bars under it. bars: [{repo: count}], ends: the two axis labels, tip: text for the tallest bar."""
    w, h, pad, base, tall = 590, 400, 30, 296, 110
    span = w - 2 * pad
    totals = {n: sum(r.get(n, 0) for r in bars) for n in ORDER}
    # name the biggest projects while there is room and their colours differ; the rest share one grey
    named, room = {}, span - 26 - measure("Other", 19)
    for n in sorted((n for n in ORDER if totals[n]), key=lambda n: -totals[n]):
        need = 26 + measure(n, 19) + 18
        if COLORS[n] not in named.values() and need <= room:
            named[n] = COLORS[n]
            room -= need
    legend = [*named.items()] + ([("Other", MID)] if any(totals[n] for n in ORDER if n not in named) else [])
    css = fonts(value + word + when + tip + "".join(ends) + "".join(n for n, _ in legend)) + RISE + STILL
    b = [f'<text x="{pad}" y="82" fill="{INK}"><tspan class="x" font-size="64">{value}</tspan><tspan dx="12" font-size="28">{word}</tspan></text>',
         f'<text x="{pad}" y="116" fill="{MID}" font-size="20">{escape(when)}</text>',
         f'<path d="M{pad} {base+1}h{span}" stroke="{LINE}" stroke-width="2"/>']
    step = span / max(len(bars), 14)
    peak = max([sum(r.values()) for r in bars] + [1])
    for i, r in enumerate(bars):
        y = base
        for c, v in [(c, r.get(n, 0)) for n, c in named.items()] + [(MID, sum(v for n, v in r.items() if n not in named))]:
            if v:
                bh = max(v / peak * tall, 2)
                gap = 2 if y < base and bh > 4 else 0
                b.append(f'<rect class="b" style="--y:{base}px;animation-delay:{0.2+i*1.2/len(bars):.2f}s" x="{pad+i*step+1:.1f}" y="{y-bh:.1f}" '
                         f'width="{max(step-3, 2):.1f}" height="{bh-gap:.1f}" rx="2" fill="{c}"/>')
                y -= bh
    if tip and any(totals.values()):
        top = max(range(len(bars)), key=lambda i: sum(bars[i].values()))
        half = measure(tip, 19) / 2
        b.append(f'<text x="{min(max(pad+(top+.5)*step, pad+half), w-pad-half):.1f}" y="{base-tall-10}" text-anchor="middle" fill="{INK}" font-size="19">{escape(tip)}</text>')
    b.append(f'<text x="{pad}" y="{base+28}" fill="{MID}" font-size="19">{escape(ends[0])}</text>'
             f'<text x="{w-pad}" y="{base+28}" text-anchor="end" fill="{MID}" font-size="19">{escape(ends[1])}</text>')
    x = pad
    for n, c in legend:
        b.append(f'<rect x="{x:.1f}" y="{h-41}" width="15" height="15" rx="3" fill="{c}"/><text x="{x+22:.1f}" y="{h-27}" fill="{INK}" font-size="19">{escape(n)}</text>')
        x += 26 + measure(n, 19) + 18
    title = f"{value} {word} {when}"
    (OUT / f"{file}.svg").write_text(svg(w, h, title, css, "".join(b)), encoding="utf-8")
    return title


def clones():
    if not THROUGH:
        return widget("clones", "0", "clones", "not counted yet", [], ("", ""), "")
    first = day(min(d for r in HISTORY["clones"].values() for d in r))
    span = min(30, max(14, (THROUGH - first).days + 1))
    bars = [{n: cloned(n, i, THROUGH)[0] for n in ORDER} for i in range(span - 1, -1, -1)]
    days = [sum(r.values()) for r in bars]
    return widget("clones", f"{sum(days):,}", "clones", f"in {span} days, bots and automated builds included", bars,
                  (nice(THROUGH - datetime.timedelta(span - 1)), nice(THROUGH)), f"{max(days):,}")


def downloads():
    """All-time downloads, one bar per release. File ids only ever go up, so they give the order."""
    ledger = json.loads((ROOT / "tools" / "downloads.json").read_text(encoding="utf-8"))
    found = {}
    for n in ORDER:
        for i, (tag, c) in ledger.get(n, {}).items():
            old = found.get((n, tag), (int(i), 0))
            found[n, tag] = (min(old[0], int(i)), old[1] + c)
    order = sorted(found, key=lambda k: found[k][0])
    today = sum(GAINS.get(NOW.isoformat(), {}).values())
    when = f"from {count(len(order), 'release')}, {f'+{today:,}' if today else 'none yet'} on {nice(NOW)}"
    best = max(order, key=lambda k: found[k][1], default=None)
    return widget("downloads", f"{sum(DATA['downloads'].values()):,}", "downloads", when, [{n: found[n, t][1]} for n, t in order],
                  ("First release", "Latest"), f"{found[best][1]:,} for {short(best[1])}" if best else "")


def spotlight(file, label, name, empty):
    w, h, pad = 590, 340, 30
    if not name:
        lines = wrap(empty, 21, w - 2 * pad)
        b = [f'<text class="x" x="{pad}" y="62" fill="{INK}" font-size="30">{label}</text>']
        b += [f'<text x="{pad}" y="{110+i*28}" fill="{MID}" font-size="21">{escape(l)}</text>' for i, l in enumerate(lines)]
        (OUT / f"{file}.svg").write_text(svg(w, h, label, fonts(label + "".join(lines)), "".join(b)), encoding="utf-8")
        return f"{label}: {empty}"
    color, k = COLORS[name], WEEK[name]
    if file == "breakout":
        big, sub = f"{growth(name):.1f}x", "the cloners of the week before"
    else:
        big, sub = f"{k['cloners']:,}", "cloners in its latest week"
    also = [f"+{count(k[x], x[:-1])}" for x in ("downloads", "stars") if k[x]]
    foot = ", ".join(also) + " this week" if also else f"Started {nice(day(REPOS[name]['created']))}"
    ic = ICON_FOR.get(name, name)
    cells = len(ICONS.get(ic, pattern(name)))
    size = min(38, 38 * (w - 2 * pad - cells * 8 - 20) / measure(name, 40))
    css = fonts(label + name + big + sub + foot) + ICON_CSS.get(ic, ICON_CSS["fan"]) + RISE + STILL
    b = [f'<rect x="{pad}" y="0" width="70" height="6" fill="{color}"/>',
         f'<text x="{pad}" y="52" fill="{MID}" font-size="22">{label}</text>',
         f'<text class="x" x="{pad}" y="96" fill="{INK}" font-size="{size:.0f}">{escape(name)}</text>',
         f'<text class="x" x="{pad}" y="184" fill="{INK}" font-size="64">{big}</text>',
         f'<text x="{pad}" y="218" fill="{INK}" font-size="21">{sub}</text>',
         f'<text x="{pad}" y="{h-pad}" fill="{MID}" font-size="20">{escape(foot)}</text>',
         icon(ic, w - pad - cells * 8, pad, 8, color)]
    # cloners per day: last week dim, this week in colour
    bars = [cloned(name, i)[1] for i in range(13, -1, -1)]
    x0, base, tall, step = 380, h - pad, 130, 13
    b.append(f'<path d="M{x0} {base+1}H{w-pad}" stroke="{LINE}" stroke-width="2"/>')
    for i, v in enumerate(bars):
        if v:
            bh = max(3, v / max(bars) * tall)
            b.append(f'<rect class="b" style="--y:{base}px;animation-delay:{0.3+i*.06:.2f}s" x="{x0+i*step}" y="{base-bh:.1f}" width="10" height="{bh:.1f}" rx="2" fill="{color if i > 6 else DIM}"/>')
    (OUT / f"{file}.svg").write_text(svg(w, h, f"{label}: {name}", css, "".join(b)), encoding="utf-8")
    return f"{label}: {name}. {big} {sub}. {foot}."


def board():
    rows = sorted(ORDER, key=lambda n: (-HISTORY["fortnight"].get(n, [0])[0], -DATA["downloads"][n], ORDER.index(n)))
    w, pad, top, lead = 1200, 40, 176, 50
    h = top + lead * len(rows) + 16
    head = "Every project"
    note = f"Updated {nice(NOW)}. GitHub has counted clones up to {nice(THROUGH)}. Trend compares cloners week on week." if THROUGH else "Clones are not counted yet."
    cols = [(640, "Clones"), (770, "Cloners"), (900, "Trend"), (1050, "Downloads"), (1160, "Stars")]
    css = fonts(head + note + "Clones per day" + "".join(c for _, c in cols) + "".join(rows) + "0123456789,+-%new") + RISE + STILL
    b = [f'<text class="x" x="{pad}" y="66" fill="{INK}" font-size="36">{head}</text>',
         f'<text x="{pad}" y="98" fill="{MID}" font-size="20">{note}</text>',
         f'<text x="340" y="{top-26}" fill="{MID}" font-size="20">Clones per day</text>']
    b += [f'<text x="{x}" y="{top-26}" text-anchor="end" fill="{MID}" font-size="20">{c}</text>' for x, c in cols]
    for i, n in enumerate(rows):
        y = top + i * lead
        mid = y + 32
        b.append(f'<path d="M{pad} {y-8}H{w-pad}" stroke="{LINE}" stroke-width="1"/>'
                 f'<rect x="{pad}" y="{mid-15}" width="16" height="16" rx="3" fill="{COLORS[n]}"/>'
                 f'<text x="{pad+28}" y="{mid}" fill="{INK}" font-size="22">{escape(short(n, 24))}</text>')
        bars = [cloned(n, j)[0] for j in range(13, -1, -1)]
        for j, v in enumerate(bars):
            if v:
                bh = max(2, v / max(bars) * 32)
                b.append(f'<rect class="b" style="--y:{mid+2}px;animation-delay:{0.2+i*.06+j*.03:.2f}s" x="{340+j*14}" y="{mid+2-bh:.1f}" width="11" height="{bh:.1f}" rx="1.5" fill="{COLORS[n]}"/>')
        c, u = HISTORY["fortnight"].get(n, [None, None])
        k, tint, arrow = WEEK[n], MID, ""
        if age(n) < 14:
            move, tint = "new", INK
        elif k["before"] < 5:
            move = "-"
        else:
            pct = round((growth(n) - 1) * 100)
            move, tint = f"{pct:+d}%", INK if pct > 0 else MID
            if pct:
                ax, up = 900 - measure(move, 22) - 20, pct > 0
                arrow = f'<path d="M{ax:.1f} {mid-2 if up else mid-13}h12l-6 {-11 if up else 11}z" fill="{GREEN if up else DIM}"/>'
        cells = [f"{c:,}" if c is not None else "-", f"{u:,}" if u is not None else "-", move, f"{DATA['downloads'][n]:,}", f"{REPOS[n]['stars']:,}"]
        for (x, _), v in zip(cols, cells):
            b.append(f'<text x="{x}" y="{mid}" text-anchor="end" fill="{tint if x == 900 else INK}" font-size="22">{v}</text>')
        b.append(arrow)
    (OUT / "board.svg").write_text(svg(w, h, head, css, "".join(b)), encoding="utf-8")
    return "Clones, cloners, trend, downloads and stars for every project. " + "; ".join(
        f"{n}: {count((HISTORY['fortnight'].get(n) or [0])[0], 'clone')}, {count(DATA['downloads'][n], 'download')}" for n in rows)


LOGOS = {"C++": "cplusplus", "C#": "dotnet", "ffmpeg": "ffmpeg", "vulkan": "vulkan", "nodejs": "nodedotjs",
         "dotnet": "dotnet", "obs": "obsstudio", "godot": "godotengine"}
TOPICS = {"ffmpeg": "FFmpeg", "vulkan": "Vulkan", "nodejs": "Node.js", "dotnet": ".NET", "obs": "OBS", "react": "React",
          "docker": "Docker", "opengl": "OpenGL", "unity": "Unity", "godot": "Godot", "electron": "Electron", "tauri": "Tauri",
          "linux": "Linux", "android": "Android"}
KOFI = "https://ko-fi.com/officialk8"


def shield(label, logo, back, fore):
    text = quote(label.replace("-", "--").replace("_", "__"), safe="")
    return (f'<img src="https://img.shields.io/badge/{text}-{back.strip("#")}?style=for-the-badge&logo={quote(logo)}'
            f'&logoColor={fore.strip("#")}" alt="{html.escape(label)}">')


def readme():
    def full(name, alt):
        return f'<p align="center"><img src="assets/{name}.svg" width="100%" alt="{html.escape(alt)}"></p>'

    def link(name, width):
        alt = html.escape(f"{name}: {REPOS[name]['description'].removeprefix(name + ': ')}".rstrip(": "))
        src = REPOS[name].get("banner") or f"assets/repo-{quote(name)}.svg"
        return f'<a href="https://github.com/{USER}/{quote(name)}"><img src="{src}" width="{width}" alt="{alt}"></a>'

    def pair(*files):
        out = []
        for file, name in files:
            img = f'<img src="assets/{file}.svg" width="49%" alt="{html.escape(ALT[file])}">'
            out.append(f'<a href="https://github.com/{USER}/{quote(name)}">{img}</a>' if name else img)
        return '<p align="center">\n' + "\n".join(out) + "\n</p>"

    parts = ["<!-- Written by tools/build.py every hour. Edits made here are overwritten. -->",
             full("banner", f"A hex dump whose patched bytes spell K8. Decoded, it reads: {HANDLE}, {', '.join(ROLES)}."),
             "## Stats",
             full("flexes", "Live totals: commits, downloads, releases, best days and stars"),
             pair(("clones", None), ("downloads", None)),
             pair(("breakout", BREAKOUT), ("upcoming", UPCOMING)),
             full("board", ALT["board"]),
             full("activity", "Public GitHub contributions per day since July, coloured by project")]
    if ORDER:
        parts.append("## Projects")
        parts.append(f'<p align="center">\n{link(ORDER[0], "100%")}\n</p>')
    wide = [n for n in ORDER[1:] if REPOS[n].get("banner")]
    rest = [n for n in ORDER[1:] if n not in wide]
    parts += [f'<p align="center">\n{link(n, "100%")}\n</p>' for n in wide]
    for i in range(0, len(rest), 2):
        parts.append('<p align="center">\n' + "\n".join(link(n, "49%") for n in rest[i:i+2]) + "\n</p>")
    parts.append("## Languages and tools")
    parts.append(full("languages", "Languages used across my public projects"))
    tools = [(n, LOGOS.get(n, n.lower())) for n, _ in DATA["languages"][:6]]
    tagged = {x for r in REPOS.values() for x in r["topics"]}
    tools += [(TOPICS[x], LOGOS.get(x, x)) for x in TOPICS if x in tagged]
    parts.append('<p align="center">\n' + "\n".join(shield(n, l, BG, CYCLE[i % 6]) for i, (n, l) in enumerate(tools)) + "\n</p>")
    buttons = []
    for i, (provider, url) in enumerate(DATA["socials"]):
        if not url.startswith("https://"):
            continue
        label = url.rstrip("/").split("/")[-1]
        logo = "youtubemusic" if provider == "youtube" and "music" in label.lower() else provider
        buttons.append(f'<a href="{html.escape(url)}">{shield(label, logo, [RED, VIOLET, BLUE, GREEN, PINK][i % 5], BG)}</a>')
    buttons.append(f'<a href="{KOFI}">{shield("Support on Ko-fi", "kofi", AMBER, BG)}</a>')
    parts.append('<p align="center">\n' + "\n".join(buttons) + "\n</p>")
    (ROOT / "README.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8", newline="\n")


for old in OUT.glob("*.svg"):
    old.unlink()
banner()
flexes()
activity()
languages()
ALT = {"clones": clones(), "downloads": downloads(), "board": board(),
       "breakout": spotlight("breakout", "Breakout", BREAKOUT, "Nothing has broken out this week. A project lands here when its cloners grow by half or more in a week."),
       "upcoming": spotlight("upcoming", "Up and coming", UPCOMING, "No new projects right now.")}
small = [n for n in ORDER if not REPOS[n].get("banner")]          # those with a banner of their own need no card
for i, name in enumerate(small):
    card(name, "big" if name == ORDER[0] else "mid" if i < 5 else "small")
readme()
print(len(ORDER), "repos:", ", ".join(ORDER))
