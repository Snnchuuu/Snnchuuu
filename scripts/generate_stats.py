#!/usr/bin/env python3
"""Generate Tokyo Night themed GitHub Stats and Top Languages SVGs directly from GitHub API."""

from __future__ import annotations

import json
import math
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "Snnchuuu")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
HIDDEN_LANGS = {"css", "html", "scss", "less"}

LANG_COLORS = {
    "Java": "#b07219",
    "Python": "#3572A5",
    "C#": "#7355dd",
    "MATLAB": "#e16737",
    "Assembly": "#c084fc",
    "C++": "#f34b7d",
    "C": "#555555",
    "Shell": "#89e051",
    "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6",
    "Jupyter Notebook": "#DA5B0B",
}


def api_request(url: str, payload: dict | None = None) -> dict | list:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Snnchuuu-Stats-Generator",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_graphql_stats() -> dict | None:
    if not TOKEN:
        return None
    query = """
    query($login: String!) {
      user(login: $login) {
        name
        repositories(ownerAffiliations: OWNER, isFork: false, first: 100) {
          totalCount
          nodes {
            name
            stargazerCount
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node {
                  name
                  color
                }
              }
            }
          }
        }
        contributionsCollection {
          totalCommitContributions
          restrictedContributionsCount
          totalPullRequestContributions
          totalIssueContributions
          totalRepositoryContributions
        }
      }
    }
    """
    try:
        res = api_request("https://api.github.com/graphql", {"query": query, "variables": {"login": USERNAME}})
        user = res.get("data", {}).get("user")
        if not user:
            return None
        repos = user["repositories"]["nodes"]
        stars = sum(r["stargazerCount"] for r in repos)
        cc = user["contributionsCollection"]
        commits = cc["totalCommitContributions"] + cc["restrictedContributionsCount"]
        lang_bytes: dict[str, int] = {}
        lang_colors: dict[str, str] = {}
        for r in repos:
            for edge in r["languages"]["edges"]:
                lname = edge["node"]["name"]
                if lname.lower() in HIDDEN_LANGS:
                    continue
                lang_bytes[lname] = lang_bytes.get(lname, 0) + edge["size"]
                if edge["node"].get("color"):
                    lang_colors[lname] = edge["node"]["color"]
        return {
            "name": user.get("name") or USERNAME,
            "stars": stars,
            "commits": commits,
            "prs": cc["totalPullRequestContributions"],
            "issues": cc["totalIssueContributions"],
            "repos": user["repositories"]["totalCount"],
            "lang_bytes": lang_bytes,
            "lang_colors": lang_colors,
        }
    except Exception as exc:
        print(f"GraphQL fallback triggered: {exc}")
        return None


def fetch_rest_stats() -> dict:
    user = api_request(f"https://api.github.com/users/{USERNAME}")
    repos = api_request(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner")
    non_fork = [r for r in repos if not r.get("fork")]
    stars = sum(r.get("stargazers_count", 0) for r in non_fork)

    lang_bytes: dict[str, int] = {}
    total_commits = 0
    for r in non_fork:
        # Languages
        try:
            langs = api_request(r["languages_url"])
            for lname, size in langs.items():
                if lname.lower() in HIDDEN_LANGS:
                    continue
                lang_bytes[lname] = lang_bytes.get(lname, 0) + int(size)
        except Exception:
            pass
        # Commits count by author (quick public REST estimate)
        try:
            commits_list = api_request(f"https://api.github.com/repos/{USERNAME}/{r['name']}/commits?author={USERNAME}&per_page=100")
            if isinstance(commits_list, list):
                total_commits += len(commits_list)
        except Exception:
            pass

    return {
        "name": user.get("name") or USERNAME,
        "stars": stars,
        "commits": total_commits,
        "prs": 0,
        "issues": 0,
        "repos": user.get("public_repos", len(non_fork)),
        "lang_bytes": lang_bytes,
        "lang_colors": {},
    }


def escape_xml(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def build_stats_svg(stats: dict) -> str:
    name = escape_xml(f"{stats['name']}'s GitHub Stats")
    rows = [
        ("Total Stars Earned:", str(stats["stars"]), "M8 .25a.75.75 0 01.673.418l1.882 3.815 4.21.612a.75.75 0 01.416 1.279l-3.046 2.97.719 4.192a.75.75 0 01-1.088.791L8 12.347l-3.766 1.98a.75.75 0 01-1.088-.79l.72-4.194L.818 6.374a.75.75 0 01.416-1.28l4.21-.611L7.327.668A.75.75 0 018 .25z"),
        ("Total Commits (1Y):", str(stats["commits"]), "M1.643 3.143L.427 1.927A.25.25 0 000 2.104V5.75c0 .138.112.25.25.25h3.646a.25.25 0 00.177-.427L2.715 4.215a6.5 6.5 0 11-1.18 4.458.75.75 0 10-1.493.154 8.001 8.001 0 101.6-5.684zM7.75 4a.75.75 0 01.75.75v2.992l2.028.812a.75.75 0 01-.557 1.392l-2.5-1A.75.75 0 017 8.25v-3.5A.75.75 0 017.75 4z"),
        ("Public Repositories:", str(stats["repos"]), "M2 2.5A2.5 2.5 0 014.5 0h8.75a.75.75 0 01.75.75v12.5a.75.75 0 01-.75.75h-2.5a.75.75 0 110-1.5h1.75v-2h-8a1 1 0 00-.714 1.7.75.75 0 01-1.072 1.05A2.495 2.495 0 012 11.5v-9zm10.5-1V9h-8c-.356 0-.694.074-1 .208V2.5a1 1 0 011-1h8z"),
        ("Total PRs:", str(stats["prs"]), "M7.177 3.073L9.573.677A.25.25 0 0110 .854v4.792a.25.25 0 01-.427.177L7.177 3.427a.25.25 0 010-.354zM3.75 2.5a.75.75 0 100 1.5.75.75 0 000-1.5zm-2.25.75a2.25 2.25 0 113 2.122v5.256a2.251 2.251 0 11-1.5 0V5.372A2.25 2.25 0 011.5 3.25z"),
        ("Total Issues:", str(stats["issues"]), "M8 1.5a6.5 6.5 0 100 13 6.5 6.5 0 000-13zM0 8a8 8 0 1116 0A8 8 0 010 8zm9 3a1 1 0 11-2 0 1 1 0 012 0zm-.25-6.25a.75.75 0 00-1.5 0v3.5a.75.75 0 001.5 0v-3.5z"),
    ]

    row_svgs = []
    for idx, (label, val, icon_path) in enumerate(rows):
        y = 58 + idx * 26
        row_svgs.append(
            f'  <g transform="translate(25, {y})">\n'
            f'    <svg width="16" height="16" viewBox="0 0 16 16" fill="#bf91f3"><path fill-rule="evenodd" d="{icon_path}"/></svg>\n'
            f'    <text x="26" y="12.5" class="label">{escape_xml(label)}</text>\n'
            f'    <text x="285" y="12.5" text-anchor="end" class="value">{escape_xml(val)}</text>\n'
            f'  </g>'
        )

    return f"""<svg width="350" height="195" viewBox="0 0 350 195" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{name}">
  <style>
    .title {{ font: 600 17px -apple-system, BlinkMacSystemFont, 'Segoe UI', Ubuntu, Helvetica, Arial, sans-serif; fill: #70a5fd; }}
    .label {{ font: 600 13.5px -apple-system, BlinkMacSystemFont, 'Segoe UI', Ubuntu, Helvetica, Arial, sans-serif; fill: #38bdae; }}
    .value {{ font: 700 14px -apple-system, BlinkMacSystemFont, 'Segoe UI', Ubuntu, Helvetica, Arial, sans-serif; fill: #c0caf5; }}
  </style>
  <rect x="0.5" y="0.5" width="349" height="194" rx="6" fill="#1a1b27"/>
  <text x="25" y="34" class="title">{name}</text>
{chr(10).join(row_svgs)}
</svg>
"""


def build_langs_svg(stats: dict) -> str:
    lang_bytes: dict[str, int] = stats["lang_bytes"]
    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:5]
    total = sum(v for _, v in sorted_langs) or 1

    # Left legend + Right SVG donut chart using exact circular arc paths (100% browser/renderer safe)
    cx, cy, radius = 262.0, 114.0, 52.0

    legend_items = []
    donut_arcs = []
    start_angle = -math.pi / 2.0  # 12 o'clock

    for idx, (lname, size) in enumerate(sorted_langs):
        frac = size / total
        pct = frac * 100.0
        color = LANG_COLORS.get(lname) or stats["lang_colors"].get(lname) or "#70a5fd"

        ly = 64 + idx * 25
        legend_items.append(
            f'  <g transform="translate(25, {ly})">\n'
            f'    <circle cx="5" cy="5" r="5" fill="{color}"/>\n'
            f'    <text x="16" y="9" class="lang">{escape_xml(lname)} {pct:.2f}%</text>\n'
            f'  </g>'
        )

        sweep = frac * 2.0 * math.pi
        if frac >= 0.9999:
            donut_arcs.append(
                f'  <circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="{color}" stroke-width="14"/>'
            )
        else:
            end_angle = start_angle + sweep
            x1 = cx + radius * math.cos(start_angle)
            y1 = cy + radius * math.sin(start_angle)
            x2 = cx + radius * math.cos(end_angle)
            y2 = cy + radius * math.sin(end_angle)
            large_arc = 1 if sweep > math.pi else 0
            donut_arcs.append(
                f'  <path d="M {x1:.2f} {y1:.2f} A {radius} {radius} 0 {large_arc} 1 {x2:.2f} {y2:.2f}" '
                f'fill="none" stroke="{color}" stroke-width="14"/>'
            )
            start_angle = end_angle

    return f"""<svg width="350" height="195" viewBox="0 0 350 195" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Most Used Languages">
  <style>
    .title {{ font: 600 17px -apple-system, BlinkMacSystemFont, 'Segoe UI', Ubuntu, Helvetica, Arial, sans-serif; fill: #70a5fd; }}
    .lang {{ font: 600 12px -apple-system, BlinkMacSystemFont, 'Segoe UI', Ubuntu, Helvetica, Arial, sans-serif; fill: #38bdae; }}
  </style>
  <rect x="0.5" y="0.5" width="349" height="194" rx="6" fill="#1a1b27"/>
  <text x="25" y="34" class="title">Most Used Languages</text>
{chr(10).join(legend_items)}
  <circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="#24283b" stroke-width="14"/>
{chr(10).join(donut_arcs)}
</svg>
"""


def main() -> None:
    stats = fetch_graphql_stats() or fetch_rest_stats()
    out_dir = Path(__file__).resolve().parent.parent / "assets"
    out_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "stats.svg").write_text(build_stats_svg(stats), encoding="utf-8")
    (out_dir / "langs.svg").write_text(build_langs_svg(stats), encoding="utf-8")
    print(f"Generated SVGs at {datetime.now(timezone.utc).isoformat()} -> stars={stats['stars']}, commits={stats['commits']}, repos={stats['repos']}")


if __name__ == "__main__":
    main()
