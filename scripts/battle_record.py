"""Generate assets/battle-record.svg with all-time GitHub contribution totals.

Runs in GitHub Actions (see .github/workflows/battle-record.yml).
Needs GH_TOKEN and GH_USER environment variables.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

API = "https://api.github.com/graphql"
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "battle-record.svg")

FIELDS = """
  totalCommitContributions
  totalPullRequestContributions
  totalIssueContributions
  totalPullRequestReviewContributions
  restrictedContributionsCount
  contributionCalendar { totalContributions }
"""


def query(token, q, variables):
    body = json.dumps({"query": q, "variables": variables}).encode()
    req = urllib.request.Request(API, body, {"Authorization": f"bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as resp:
        data = json.load(resp)
    if "errors" in data:
        sys.exit(f"GraphQL error: {data['errors']}")
    return data["data"]


def collect(token, user):
    info = query(token, "query($u:String!){user(login:$u){createdAt repositories(ownerAffiliations:OWNER){totalCount}}}", {"u": user})["user"]
    created = datetime.fromisoformat(info["createdAt"].replace("Z", "+00:00"))
    now = datetime.now(timezone.utc)
    totals = {"total": 0, "commits": 0, "prs": 0, "issues": 0, "reviews": 0}
    # contributionsCollection covers at most one year per call, so sum year by year.
    for year in range(created.year, now.year + 1):
        start = max(created, datetime(year, 1, 1, tzinfo=timezone.utc))
        end = min(now, datetime(year, 12, 31, 23, 59, 59, tzinfo=timezone.utc))
        c = query(token, f"query($u:String!,$f:DateTime!,$t:DateTime!){{user(login:$u){{contributionsCollection(from:$f,to:$t){{{FIELDS}}}}}}}",
                  {"u": user, "f": start.isoformat(), "t": end.isoformat()})["user"]["contributionsCollection"]
        totals["total"] += c["contributionCalendar"]["totalContributions"]
        totals["commits"] += c["totalCommitContributions"] + c["restrictedContributionsCount"]
        totals["prs"] += c["totalPullRequestContributions"]
        totals["issues"] += c["totalIssueContributions"]
        totals["reviews"] += c["totalPullRequestReviewContributions"]
    totals["repos"] = info["repositories"]["totalCount"]
    totals["since"] = created.strftime("%b %Y").upper()
    return totals


def fmt(n):
    return "-" if n is None else f"{n:,}"


def render(t):
    font = "font-family=\"Verdana, 'DejaVu Sans', sans-serif\""
    rows = [("COMMITS", t.get("commits")), ("PULL REQUESTS", t.get("prs")), ("ISSUES", t.get("issues")),
            ("REVIEWS", t.get("reviews")), ("REPOSITORIES", t.get("repos"))]
    row_svg = ""
    for i, (label, val) in enumerate(rows):
        y = 104 + i * 34
        row_svg += (f'<text x="560" y="{y}" class="l">{label}</text>'
                    f'<text x="950" y="{y}" class="v" text-anchor="end">{fmt(val)}</text>'
                    f'<line x1="560" y1="{y + 11}" x2="950" y2="{y + 11}" stroke="#8fa6ee" stroke-opacity=".25"/>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="290" viewBox="0 0 1000 290" {font}>
<defs><linearGradient id="win" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3256c9"/><stop offset="1" stop-color="#0a1766"/></linearGradient>
<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff6cf"/><stop offset=".55" stop-color="#ffd76a"/><stop offset="1" stop-color="#c08a12"/></linearGradient></defs>
<style>.l{{fill:#9fc0ff;font-size:14px;letter-spacing:2px}}.v{{fill:#fff;font-size:17px}}
.n{{animation:in 1.6s ease-out both}}@keyframes in{{from{{opacity:0;transform:translateY(10px)}}}}
.cur{{animation:bl 1s steps(2) infinite}}@keyframes bl{{50%{{opacity:0}}}}</style>
<rect x="10" y="50" width="980" height="230" rx="10" fill="url(#win)" stroke="#fff" stroke-width="4"/>
<rect x="16" y="56" width="968" height="218" rx="6" fill="none" stroke="#8fa6ee" stroke-opacity=".6"/>
<rect x="10" y="6" width="250" height="40" rx="10" fill="url(#win)" stroke="#fff" stroke-width="4"/>
<text x="135" y="32" text-anchor="middle" font-size="16" font-weight="bold" fill="#ffd76a" letter-spacing="3">BATTLE RECORD</text>
<text x="50" y="104" class="l">TOTAL CONTRIBUTIONS</text>
<text x="50" y="190" class="n" font-family="Georgia, serif" font-size="78" font-weight="bold" fill="url(#gold)" stroke="#3a2600">{fmt(t.get("total"))}</text>
<text x="50" y="232" class="l">SINCE {t.get("since", "-")}</text>
<line x1="510" y1="84" x2="510" y2="250" stroke="#8fa6ee" stroke-opacity=".4"/>
{row_svg}
</svg>'''


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--sample":
        data = json.loads(sys.argv[2])
    else:
        data = collect(os.environ["GH_TOKEN"], os.environ["GH_USER"])
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(render(data))
    print(f"wrote {OUT}: {data}")
