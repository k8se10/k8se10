"""Collects public GitHub numbers into tools/data.json. Standard library only.

Everything here is what a logged-out visitor can see. If any request fails or looks
wrong the script stops, so the last good charts stay up.
"""
import base64, collections, datetime, json, os, re, urllib.error, urllib.parse, urllib.request
from pathlib import Path

USER = "k8se10"
OUT = Path(__file__).with_name("data.json")
# Last known download count of every release file ever seen: {repo: {asset id: [tag, count]}}.
# Archived releases are drafts, which only the owner can see, so their counts live on here.
LEDGER = Path(__file__).with_name("downloads.json")


def get(url):
    head = {"User-Agent": "profile-charts"}
    token = os.environ.get("GITHUB_TOKEN")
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
        "status": urllib.parse.unquote(status[1]).replace("--", "-").replace("_", " ") if status else "",
        "latest": max(live, key=lambda x: x["published_at"])["tag_name"] if live else "",
        # commits count for half as much every 90 days, so current work rises to the top
        "rank": round(sum(0.5 ** ((today - datetime.date.fromisoformat(d)).days / 90) for d in dates), 2),
    }
    size = json.loads(get(f"https://api.github.com/repos/{USER}/{n}/languages")[0])
    for k, v in size.items():
        langs[k] += v / sum(size.values())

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
