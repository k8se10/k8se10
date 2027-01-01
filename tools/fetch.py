"""Collects public GitHub numbers into tools/data.json. Standard library only.

Everything here is what a logged-out visitor can see, except clone counts. Those need
TRAFFIC_TOKEN, a token that can read each repo's traffic. Without it the saved ones stay.
If any other request fails or looks wrong the script stops, so the last good charts stay up.
"""
import base64, collections, datetime, json, os, re, subprocess, urllib.error, urllib.parse, urllib.request
from pathlib import Path

USER = "k8se10"
OUT = Path(__file__).with_name("data.json")
# Last known download count of every release file ever seen: {repo: {asset id: [tag, count]}}.
# Archived releases are drafts, which only the owner can see, so their counts live on here.
LEDGER = Path(__file__).with_name("downloads.json")
# GitHub forgets clones after 14 days and gives no dates for downloads or stars, so all are kept here:
# {clones: {repo: {day: [clones, unique cloners]}}, downloads and stars: {day: {repo: total so far}}, ...}.
HISTORY = Path(__file__).with_name("history.json")


def get(url, token=os.environ.get("GITHUB_TOKEN")):
    head = {"User-Agent": "profile-charts"}
    if token and url.startswith("https://api.github.com/"):
        head["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=30) as r:
        return r.read().decode(), r.headers.get("Link") or ""


def pages(path):
    url, out = f"https://api.github.com/{path}", []
    while url:
        body, link = get(url)
        out += json.loads(body)
        nxt = re.search(r'<([^>]+)>; rel="next"', link)
        url = nxt and nxt[1]
    return out


def maybe(url, default):
    """For things a repo may simply not have, such as a README or any commits."""
    try:
        return json.loads(get(url)[0])
    except urllib.error.HTTPError as e:
        if e.code in (404, 409):
            return default
        raise


def banner(repo):
    """A repo can draw a banner of its own: banner.svg on its branch readme-live. It is then shown instead of a card."""
    url = f"https://raw.githubusercontent.com/{USER}/{repo}/readme-live/banner.svg"
    try:
        return url if get(url)[0].startswith("<svg") else ""
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return ""
        raise


html, _ = get(f"https://github.com/users/{USER}/contributions")
tips = {i: 0 if t.startswith("No ") else int(re.match(r"[\d,]+", t)[0].replace(",", ""))
        for i, t in re.findall(r'<tool-tip[^>]*\bfor="(contribution-day[^"]+)"[^>]*>\s*([^<]+)<', html)}
days = {}
for tag in re.findall(r"<td[^>]*data-date=[^>]*>", html):
    days[re.search(r'data-date="([^"]+)"', tag)[1]] = tips[re.search(r'\bid="([^"]+)"', tag)[1]]
if len(days) < 360 or not any(days.values()):
    raise SystemExit(f"contribution calendar looks wrong ({len(days)} days), keeping the old charts")

repos = [r for r in pages(f"users/{USER}/repos?per_page=100")
         if r["name"].lower() != USER and not r["private"]]
commits, per_day, langs = {}, collections.defaultdict(collections.Counter), collections.Counter()
downloads, releases, meta = {}, {}, {}
profile = json.loads(get(f"https://api.github.com/users/{USER}")[0])
socials = maybe(f"https://api.github.com/users/{USER}/social_accounts", [])
today = datetime.date.fromisoformat(max(days))
ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
for r in repos:
    n = r["name"]
    if r["size"]:
        dates = [c["commit"]["author"]["date"][:10] for c in pages(f"repos/{USER}/{n}/commits?author={USER}&per_page=100")]
    else:
        dates = []
    if r["fork"] and not dates:
        continue  # an untouched fork is someone else's work
    commits[n] = len(dates)
    for d in dates:
        per_day[d][n] += 1
    rel = [x for x in pages(f"repos/{USER}/{n}/releases?per_page=100") if not x["draft"]]
    seen = ledger.setdefault(n, {})
    for x in rel:
        for a in x["assets"]:
            seen[str(a["id"])] = [x["tag_name"], a["download_count"]]
    releases[n] = len({x["tag_name"] for x in rel} | {tag for tag, _ in seen.values()})
    downloads[n] = sum(count for _, count in seen.values())
    readme = base64.b64decode(maybe(f"https://api.github.com/repos/{USER}/{n}/readme", {}).get("content", "")).decode("utf-8", "replace")
    status = re.search(r"/badge/status-((?:[^-)\s?\"]|--)+)-", readme)
    live = [x for x in rel if not x["prerelease"]] or rel
    meta[n] = {
        "description": r["description"] or "", "language": r["language"], "topics": r["topics"],
        "stars": r["stargazers_count"], "fork": r["fork"], "pushed": r["pushed_at"][:10],
        "created": r["created_at"][:10], "banner": banner(n),
        "status": urllib.parse.unquote(status[1]).replace("--", "-").replace("_", " ") if status else "",
        "latest": max(live, key=lambda x: x["published_at"])["tag_name"] if live else "",
        # commits count for half as much every 90 days, so current work rises to the top
        "rank": round(sum(0.5 ** ((today - datetime.date.fromisoformat(d)).days / 90) for d in dates), 2),
    }
    size = json.loads(get(f"https://api.github.com/repos/{USER}/{n}/languages")[0])
    for k, v in size.items():
        langs[k] += v / sum(size.values())

if HISTORY.exists():
    history = json.loads(HISTORY.read_text(encoding="utf-8"))
else:  # start from the counts in earlier commits of data.json
    history = {"through": "", "fortnight": {}, "clones": {}, "downloads": {}, "stars": {}}
    git = lambda *a: subprocess.run(["git", *a], cwd=OUT.parent, capture_output=True, check=True).stdout.decode()
    for line in git("log", "--reverse", "--format=%H %ct", "--", OUT.name).splitlines():
        sha, when = line.split()
        when = datetime.datetime.fromtimestamp(int(when), datetime.timezone.utc).date().isoformat()
        old = json.loads(git("show", f"{sha}:./{OUT.name}"))
        history["downloads"][when] = old["downloads"]
        if "repos" in old:
            history["stars"][when] = {n: r["stars"] for n, r in old["repos"].items()}
now = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
history["downloads"][now] = downloads
history["stars"][now] = {n: r["stars"] for n, r in meta.items()}
through = []
for n in meta if os.environ.get("TRAFFIC_TOKEN") else ():
    try:
        got = json.loads(get(f"https://api.github.com/repos/{USER}/{n}/traffic/clones", os.environ["TRAFFIC_TOKEN"])[0])
    except urllib.error.HTTPError as e:
        print(f"::warning::no clone counts for {n} (HTTP {e.code}), check TRAFFIC_TOKEN")
        continue
    kept = history["clones"].setdefault(n, {})
    for c in got["clones"]:
        d = c["timestamp"][:10]
        kept[d] = [max(p) for p in zip(kept.get(d, [0, 0]), (c["count"], c["uniques"]))]
    history["fortnight"][n] = [got["count"], got["uniques"]]
    if got["clones"]:
        through.append(max(c["timestamp"][:10] for c in got["clones"]))
if through:
    history["through"] = max(through)  # the newest day GitHub has for any repo
HISTORY.write_text(re.sub(r"\n {3,}|\n +(?=[\]}])", " ", json.dumps(history, indent=1)) + "\n", encoding="utf-8", newline="\n")

LEDGER.write_text(json.dumps(ledger, indent=1) + "\n", encoding="utf-8", newline="\n")
total = sum(langs.values())
order = sorted(days)
OUT.write_text(json.dumps({
    "as_of": order[-1],
    "days": [[d, days[d], per_day[d].most_common(1)[0][0] if per_day.get(d) else None] for d in order],
    "name": profile["name"] or USER, "bio": profile["bio"] or "",
    "socials": [[s["provider"], s["url"]] for s in socials],
    "last_commit": max(per_day, default=""),
    "repos": meta,
    "commits": commits, "downloads": downloads, "releases": releases,
    "languages": [[k, round(v / total, 4)] for k, v in langs.most_common()],
}, indent=1) + "\n", encoding="utf-8", newline="\n")
print(order[-1], sum(days.values()), "contributions,", sum(commits.values()), "commits,", sum(downloads.values()), "downloads")
