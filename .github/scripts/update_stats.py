#!/usr/bin/env python3
"""Generate crimson obsidian animated GitHub profile SVGs from live GraphQL API."""

from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import sys
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USER", "muhammadtihame")
REPO_ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = REPO_ROOT / "assets"

QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    repositories(first: 100, privacy: PUBLIC, isFork: false, orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        description
        stargazerCount
        forkCount
        pushedAt
        primaryLanguage { name }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
    followers { totalCount }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""

LANG_COLORS = ["#DC3A2D", "#F4ECEB", "#E87A70", "#7D1E18", "#FF9F95", "#B52B22"]


def fetch_data() -> dict:
    cache_path = os.environ.get("STATS_JSON_PATH")
    if cache_path and Path(cache_path).is_file():
        return json.loads(Path(cache_path).read_text(encoding="utf-8"))

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("Missing GITHUB_TOKEN or GH_TOKEN environment variable.")

    payload = json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{USERNAME}-profile-stats",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def compute_streaks(days: list[dict]) -> tuple[int, str, int, str]:
    longest = 0
    longest_range = ""
    run = 0
    run_start = ""
    for d in days:
        if d["contributionCount"] > 0:
            if run == 0:
                run_start = d["date"]
            run += 1
            if run >= longest:
                longest = run
                longest_range = f"{fmt_short(run_start)} - {fmt_short(d['date'])}"
        else:
            run = 0

    current = 0
    curr_end = ""
    curr_start = ""
    for idx in range(len(days) - 1, -1, -1):
        d = days[idx]
        if d["contributionCount"] > 0:
            if current == 0:
                curr_end = d["date"]
            curr_start = d["date"]
            current += 1
        elif idx == len(days) - 1:
            continue
        else:
            break
    curr_range = f"{fmt_short(curr_start)} - {fmt_short(curr_end)}" if current > 0 else "No active streak"
    return current, curr_range, longest, longest_range


def fmt_short(iso_date: str) -> str:
    if not iso_date:
        return ""
    d = dt.date.fromisoformat(iso_date)
    return d.strftime("%b %d")


def relative_label(iso_ts: str) -> str:
    if not iso_ts:
        return ""
    now = dt.datetime.now(dt.timezone.utc)
    t = dt.datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
    days = (now - t).days
    if days <= 0:
        return "today"
    if days == 1:
        return "yesterday"
    if days < 8:
        return "this week"
    return t.strftime("%b %Y")


def render_about_gitlog(data: dict) -> str:
    user = data["data"]["user"]
    repos = [r for r in user["repositories"]["nodes"] if r["name"].lower() != USERNAME.lower()]
    cc = user["contributionsCollection"]
    total_contribs = cc["contributionCalendar"]["totalContributions"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    curr_s, _, long_s, _ = compute_streaks(days)
    since_year = user.get("createdAt", "2023")[:4]

    top3 = repos[:3]
    rows = []
    hashes = ["10ec287", "c7829f8", "37a77f2", "f50118b", "06e7715", "3675f55"]
    for i, r in enumerate(top3):
        prefix = "(HEAD -> main)  working on " if i == 0 else "worked on "
        rows.append((hashes[i], prefix, r["name"], relative_label(r.get("pushedAt", "")), i == 0))
    rows.append((hashes[3], "", f"made {total_contribs} contributions in the last year", str(dt.date.today().year), False))
    rows.append((hashes[4], "", f"kept a {max(curr_s, long_s)} day streak going", str(dt.date.today().year), False))
    rows.append((hashes[5], "init: ", "AI Developer · ML · DL · NLP · LLMs · Agentic · Data", f"since {since_year}", False))

    els = []
    y0 = 76
    step = 38
    for i, (h, pre, msg, when, is_head) in enumerate(rows):
        y = y0 + i * step
        delay = f"{i * 0.14:.2f}s"
        if is_head:
            node = (
                f'<rect x="27" y="{y - 10}" width="12" height="12" rx="3.2" fill="#0B0404" stroke="#FF5A4E" stroke-width="2">'
                f'<animate attributeName="stroke-opacity" values="0.5;1;0.5" dur="2s" repeatCount="indefinite"/>'
                f"</rect>"
            )
            txt = (
                f'<text x="58" y="{y}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13" fill="#B59898">{h}</text>'
                f'<text x="128" y="{y}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13" font-weight="600" fill="#FF6958">(HEAD -&gt; main)</text>'
                f'<text x="252" y="{y}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13" font-weight="600" fill="#F8ECEC">working on {html.escape(msg)}</text>'
            )
        else:
            node = f'<rect x="28" y="{y - 9}" width="10" height="10" rx="2.5" fill="#FF4B3E" opacity="0.92"/>'
            txt = (
                f'<text x="58" y="{y}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13" fill="#8E7272">{h}</text>'
                f'<text x="128" y="{y}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13" font-weight="600" fill="#F0E2E2">{html.escape(pre + msg)}</text>'
            )
        els.append(
            f"""
    <g>
      {node}
      {txt}
      <text x="970" y="{y}" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12" fill="#7E6161">{html.escape(when)}</text>
      <animate attributeName="opacity" from="0.3" to="1" dur="0.7s" begin="{delay}" fill="freeze"/>
    </g>"""
        )

    line_end = y0 + (len(rows) - 1) * step
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="296" viewBox="0 0 1000 296" fill="none" role="img" aria-label="About git log graph">
  <rect x="0.75" y="0.75" width="998.5" height="294.5" rx="14" fill="#0B0404" stroke="#2D1313" stroke-width="1.2"/>
  <rect x="28" y="20" width="11" height="11" rx="3" fill="#FF4B3E">
    <animate attributeName="opacity" values="0.45;1;0.45" dur="2.2s" repeatCount="indefinite"/>
  </rect>
  <text x="48" y="30" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="14" font-weight="700" fill="#F8ECEC">about</text>
  <text x="108" y="30" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12.5" fill="#7D5E5E">git log --graph</text>

  <!-- Vertical graph trunk -->
  <line x1="33" y1="74" x2="33" y2="{line_end}" stroke="#7A221D" stroke-width="2"/>
  <!-- Animated traveling commit pulse -->
  <circle cx="33" cy="74" r="3" fill="#FF8C80">
    <animate attributeName="cy" values="74;{line_end};74" dur="5.8s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0.2;1;0.2" dur="5.8s" repeatCount="indefinite"/>
  </circle>

  {''.join(els)}
</svg>
"""


def render_stats_langs(data: dict) -> str:
    user = data["data"]["user"]
    nodes = [r for r in user["repositories"]["nodes"] if r["name"].lower() != USERNAME.lower()]
    repos = len(nodes)
    stars = sum(n["stargazerCount"] for n in nodes)
    cc = user["contributionsCollection"]
    commits = cc["totalCommitContributions"]
    prs = cc["totalPullRequestContributions"]
    issues = cc["totalIssueContributions"]

    # Log-scale segmented red vertical bars (matches Screenshot 2!)
    metrics = [
        ("commits", commits),
        ("PRs", prs),
        ("issues", issues),
        ("stars", stars),
        ("repos", repos),
    ]
    max_log = max(math.log1p(v) for _, v in metrics) or 1.0
    max_segs = 11
    seg_w = 56
    seg_h = 8.5
    seg_gap = 2.6
    bar_gap = 36
    base_y = 226
    x_start = 28

    bars = []
    for mi, (label, val) in enumerate(metrics):
        segs = max(1 if val > 0 else 0, int(round((math.log1p(val) / max_log) * max_segs)))
        bx = x_start + mi * (seg_w + bar_gap)
        top_y = base_y - segs * (seg_h + seg_gap) - 10
        delay = f"{mi * 0.14:.2f}s"
        bars.append(
            f'<text x="{bx + seg_w / 2:.1f}" y="{top_y:.1f}" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="14" font-weight="700" fill="#F8ECEC">{val}</text>'
        )
        for si in range(segs):
            sy = base_y - (si + 1) * (seg_h + seg_gap)
            is_cap = si == segs - 1
            col = "#FF6E61" if is_cap else ("#D9382B" if si > segs // 2 else "#A6251D")
            sd = f"{mi * 0.12 + si * 0.04:.2f}s"
            bars.append(
                f'<rect x="{bx}" y="{sy:.1f}" width="{seg_w}" height="{seg_h}" rx="2.2" fill="{col}">'
                f'<animate attributeName="opacity" values="0;1" dur="0.25s" begin="{sd}" fill="freeze"/>'
                + (
                    f'<animate attributeName="fill" values="#FF6E61;#FFA299;#FF6E61" dur="2.8s" begin="{delay}" repeatCount="indefinite"/>'
                    if is_cap
                    else ""
                )
                + "</rect>"
            )
        bars.append(
            f'<text x="{bx + seg_w / 2:.1f}" y="{base_y + 22}" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11.5" fill="#A68A8A">{label}</text>'
        )

    # 10x10 Language Waffle Matrix (real byte share across public non-fork repos)
    totals: dict[str, int] = {}
    for repo in nodes:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            totals[name] = totals.get(name, 0) + edge["size"]
    total_b = sum(totals.values()) or 1
    top = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:4]
    pcts = []
    allocated = 0
    for i, (name, sz) in enumerate(top):
        p = int(round((sz / total_b) * 100))
        if i == len(top) - 1:
            p = max(1, 100 - allocated)
        p = max(1, min(p, 100 - allocated)) if i < len(top) - 1 else p
        allocated += p
        pcts.append((name, p, LANG_COLORS[i % len(LANG_COLORS)]))

    # Fill 100 cells row-major from top-left
    cells = []
    gx0, gy0 = 568, 70
    cell_sz = 14.5
    c_gap = 2.6
    color_seq = []
    for _, p, col in pcts:
        color_seq.extend([col] * p)
    while len(color_seq) < 100:
        color_seq.append("#210E0E")
    color_seq = color_seq[:100]

    for idx, col in enumerate(color_seq):
        r = idx // 10
        c = idx % 10
        cx = gx0 + c * (cell_sz + c_gap)
        cy = gy0 + r * (cell_sz + c_gap)
        cells.append(
            f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell_sz}" height="{cell_sz}" rx="3" fill="{col}">'
            f'<animate attributeName="opacity" values="0.72;1;0.72" dur="{3.2 + (idx % 7) * 0.25:.2f}s" repeatCount="indefinite"/>'
            f"</rect>"
        )

    legend = []
    for i, (name, p, col) in enumerate(pcts):
        ly = 82 + i * 28
        legend.append(
            f'<rect x="766" y="{ly - 10}" width="11" height="11" rx="2.5" fill="{col}"/>'
            f'<text x="786" y="{ly}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12.5" fill="#F0E2E2">{html.escape(name)}</text>'
            f'<text x="970" y="{ly}" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12.5" fill="#9E8282">{p}%</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="278" viewBox="0 0 1000 278" fill="none" role="img" aria-label="GitHub stats log scale and language distribution">
  <rect x="0.75" y="0.75" width="998.5" height="276.5" rx="14" fill="#0B0404" stroke="#2D1313" stroke-width="1.2"/>

  <!-- Left: stats log scale -->
  <rect x="28" y="22" width="11" height="11" rx="3" fill="#FF4B3E">
    <animate attributeName="opacity" values="0.45;1;0.45" dur="2.1s" repeatCount="indefinite"/>
  </rect>
  <text x="48" y="32" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="14" font-weight="700" fill="#F8ECEC">stats</text>
  <text x="104" y="32" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12" fill="#7D5E5E">log scale</text>

  {''.join(bars)}

  <!-- Subtle vertical divider -->
  <line x1="528" y1="22" x2="528" y2="254" stroke="#240F0F" stroke-width="1"/>

  <!-- Right: languages waffle matrix -->
  <rect x="568" y="22" width="11" height="11" rx="3" fill="#FF4B3E">
    <animate attributeName="opacity" values="0.45;1;0.45" dur="2.5s" repeatCount="indefinite"/>
  </rect>
  <text x="588" y="32" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="14" font-weight="700" fill="#F8ECEC">languages</text>

  {''.join(cells)}
  {''.join(legend)}
</svg>
"""


def render_streak_heatmap(data: dict) -> str:
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    total = cal["totalContributions"]
    curr_s, curr_range, long_s, long_range = compute_streaks(days)

    cell = 11.4
    gap = 2.6
    gx0, gy0 = 66, 76

    heat_colors = ["#180909", "#4B1310", "#8F221C", "#D6372C", "#FF6B5E"]
    squares = []
    month_labels = []
    seen_months = set()

    for wi, week in enumerate(weeks):
        wx = gx0 + wi * (cell + gap)
        for di, d in enumerate(week["contributionDays"]):
            cnt = d["contributionCount"]
            wy = gy0 + di * (cell + gap)
            lvl = 0 if cnt == 0 else (1 if cnt <= 1 else (2 if cnt <= 3 else (3 if cnt <= 6 else 4)))
            col = heat_colors[lvl]
            anim = (
                f'<animate attributeName="opacity" values="0.65;1;0.65" dur="2.8s" begin="{(wi % 5) * 0.2:.2f}s" repeatCount="indefinite"/>'
                if lvl >= 3
                else ""
            )
            squares.append(f'<rect x="{wx:.1f}" y="{wy:.1f}" width="{cell}" height="{cell}" rx="2.5" fill="{col}">{anim}</rect>')
            m = d["date"][:7]
            if di == 0 and m not in seen_months:
                seen_months.add(m)
                lbl = dt.date.fromisoformat(d["date"]).strftime("%b")
                month_labels.append(
                    f'<text x="{wx:.1f}" y="62" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10.5" fill="#8C6B6B">{lbl}</text>'
                )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="224" viewBox="0 0 1000 224" fill="none" role="img" aria-label="Yearly contribution streak heatmap">
  <rect x="0.75" y="0.75" width="998.5" height="222.5" rx="14" fill="#0B0404" stroke="#2D1313" stroke-width="1.2"/>
  <rect x="28" y="20" width="11" height="11" rx="3" fill="#FF4B3E">
    <animate attributeName="opacity" values="0.45;1;0.45" dur="2.2s" repeatCount="indefinite"/>
  </rect>
  <text x="48" y="30" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="14" font-weight="700" fill="#F8ECEC">streak</text>

  {''.join(month_labels)}

  <text x="54" y="{gy0 + 1 * (cell + gap) + 9:.1f}" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10" fill="#8C6B6B">Mon</text>
  <text x="54" y="{gy0 + 3 * (cell + gap) + 9:.1f}" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10" fill="#8C6B6B">Wed</text>
  <text x="54" y="{gy0 + 5 * (cell + gap) + 9:.1f}" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10" fill="#8C6B6B">Fri</text>

  {''.join(squares)}

  <!-- Right stats column -->
  <g transform="translate(838, 60)">
    <text x="0" y="0" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="22" font-weight="800" fill="#FF5A4E">{total}</text>
    <text x="0" y="16" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10.5" fill="#8C6B6B">in the last year</text>

    <text x="0" y="56" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="18" font-weight="700" fill="#F8ECEC">{curr_s} days</text>
    <text x="0" y="72" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10.5" fill="#8C6B6B">current streak</text>
    <text x="0" y="86" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9.5" fill="#6E5252">{html.escape(curr_range)}</text>

    <text x="0" y="122" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="18" font-weight="700" fill="#F8ECEC">{long_s} days</text>
    <text x="0" y="138" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10.5" fill="#8C6B6B">longest streak</text>
    <text x="0" y="152" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9.5" fill="#6E5252">{html.escape(long_range)}</text>
  </g>
</svg>
"""


def main() -> int:
    data = fetch_data()
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / "about-gitlog.svg").write_text(render_about_gitlog(data), encoding="utf-8")
    (ASSETS_DIR / "stats-langs.svg").write_text(render_stats_langs(data), encoding="utf-8")
    (ASSETS_DIR / "streak-heatmap.svg").write_text(render_streak_heatmap(data), encoding="utf-8")
    print("Generated about-gitlog.svg, stats-langs.svg, and streak-heatmap.svg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
