#!/usr/bin/env python3
"""Generate theme-matched animated GitHub stats SVGs from live GitHub GraphQL API."""

from __future__ import annotations

import datetime as dt
import html
import json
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
    repositories(first: 100, privacy: PUBLIC, isFork: false) {
      totalCount
      nodes {
        name
        stargazerCount
        forkCount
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

LANG_COLOR_OVERRIDE = {
    "Python": "#00E5FF",
    "TypeScript": "#3B82F6",
    "C++": "#8B5CF6",
    "C": "#6366F1",
    "Cython": "#22D3EE",
    "JavaScript": "#38BDF8",
    "HTML": "#A78BFA",
    "CSS": "#60A5FA",
    "Kotlin": "#C084FC",
    "Swift": "#818CF8",
    "Shell": "#14B8A6",
    "Jupyter Notebook": "#2DD4BF",
    "Makefile": "#64748B",
}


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


def compute_streaks(days: list[dict]) -> tuple[int, int]:
    """Return (current_streak, longest_streak)."""
    longest = 0
    running = 0
    for d in days:
        if d["contributionCount"] > 0:
            running += 1
            longest = max(longest, running)
        else:
            running = 0

    current = 0
    for idx in range(len(days) - 1, -1, -1):
        cnt = days[idx]["contributionCount"]
        if cnt > 0:
            current += 1
        elif idx == len(days) - 1:
            # Allow today to be 0 if yesterday had contributions
            continue
        else:
            break
    return current, longest


def render_stats_card(data: dict) -> str:
    user = data["data"]["user"]
    repos = user["repositories"]["totalCount"]
    stars = sum(n["stargazerCount"] for n in user["repositories"]["nodes"])
    followers = user["followers"]["totalCount"]
    cc = user["contributionsCollection"]
    commits = cc["totalCommitContributions"]
    prs = cc["totalPullRequestContributions"]
    issues = cc["totalIssueContributions"]
    total_contribs = cc["contributionCalendar"]["totalContributions"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    active_days = sum(1 for d in days if d["contributionCount"] > 0)
    current_streak, longest_streak = compute_streaks(days)
    updated = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")

    items = [
        ("PUBLIC REPOS", str(repos), "#00E5FF"),
        ("CONTRIBUTIONS (1Y)", str(total_contribs), "#3B82F6"),
        ("COMMITS (1Y)", str(commits), "#8B5CF6"),
        ("PULL REQUESTS", str(prs), "#38BDF8"),
        ("ACTIVE DAYS (1Y)", str(active_days), "#22D3EE"),
        ("LONGEST STREAK", f"{longest_streak}d", "#A78BFA"),
        ("CURRENT STREAK", f"{current_streak}d", "#00E5FF"),
        ("STARS / FOLLOWERS", f"{stars} / {followers}", "#60A5FA"),
    ]

    tiles = []
    cols = 2
    tile_w = 216
    tile_h = 50
    gap_x = 12
    gap_y = 10
    start_x = 22
    start_y = 66

    for i, (label, val, accent) in enumerate(items):
        col = i % cols
        row = i // cols
        x = start_x + col * (tile_w + gap_x)
        y = start_y + row * (tile_h + gap_y)
        delay = f"{0.15 + i * 0.08:.2f}s"
        tiles.append(
            f"""
    <g transform="translate({x}, {y})">
      <rect width="{tile_w}" height="{tile_h}" rx="10" fill="#0D1220" fill-opacity="0.92" stroke="#1E293B" stroke-width="1"/>
      <rect x="0" y="10" width="3" height="30" rx="1.5" fill="{accent}">
        <animate attributeName="opacity" values="0.5;1;0.5" dur="3.4s" begin="{delay}" repeatCount="indefinite"/>
      </rect>
      <text x="14" y="21" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9" font-weight="600" letter-spacing="0.9" fill="#64748B">{html.escape(label)}</text>
      <text x="14" y="40" font-family="Inter, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif" font-size="17" font-weight="700" fill="#F1F5F9">{html.escape(val)}</text>
    </g>"""
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="490" height="320" viewBox="0 0 490 320" fill="none" role="img" aria-label="GitHub profile statistics for {USERNAME}">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#070A12"/>
      <stop offset="100%" stop-color="#0B1020"/>
    </linearGradient>
    <linearGradient id="borderGlow" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00E5FF" stop-opacity="0.45"/>
      <stop offset="50%" stop-color="#3B82F6" stop-opacity="0.65"/>
      <stop offset="100%" stop-color="#8B5CF6" stop-opacity="0.45"/>
    </linearGradient>
    <radialGradient id="aura" cx="85%" cy="10%" r="60%">
      <stop offset="0%" stop-color="#3B82F6" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#070A12" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <rect x="0.75" y="0.75" width="488.5" height="318.5" rx="16" fill="url(#bg)" stroke="#1E293B" stroke-width="1.2"/>
  <rect x="0.75" y="0.75" width="488.5" height="318.5" rx="16" fill="url(#aura)"/>
  <line x1="22" y1="1.2" x2="220" y2="1.2" stroke="url(#borderGlow)" stroke-width="2" stroke-linecap="round">
    <animate attributeName="x1" values="22;248;22" dur="7s" repeatCount="indefinite"/>
    <animate attributeName="x2" values="220;468;220" dur="7s" repeatCount="indefinite"/>
  </line>

  <!-- Header -->
  <circle cx="30" cy="31" r="4" fill="#00E5FF">
    <animate attributeName="opacity" values="0.35;1;0.35" dur="2.2s" repeatCount="indefinite"/>
  </circle>
  <text x="42" y="35" font-family="Inter, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif" font-size="14" font-weight="700" letter-spacing="0.3" fill="#F8FAFC">GitHub Telemetry</text>
  <text x="468" y="35" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9.5" fill="#64748B">LIVE · {updated}</text>
  <line x1="22" y1="49" x2="468" y2="49" stroke="#1E293B" stroke-width="1"/>

  {''.join(tiles)}

  <text x="22" y="305" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9" fill="#475569">SOURCE: GITHUB GRAPHQL API · {issues} ISSUE(S) · NON-FORK PUBLIC REPOS</text>
</svg>
"""


def render_languages_card(data: dict) -> str:
    nodes = data["data"]["user"]["repositories"]["nodes"]
    totals: dict[str, int] = {}
    raw_colors: dict[str, str] = {}
    for repo in nodes:
        if repo["name"].lower() == USERNAME.lower():
            continue
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            totals[name] = totals.get(name, 0) + edge["size"]
            if edge["node"].get("color"):
                raw_colors[name] = edge["node"]["color"]

    total_bytes = sum(totals.values()) or 1
    top = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:8]

    # Stacked bar
    bar_x = 22
    bar_y = 68
    bar_w = 446
    bar_h = 12
    segments = []
    cx = bar_x
    for idx, (name, size) in enumerate(top):
        pct = size / total_bytes
        seg_w = max(4.0, pct * bar_w)
        if idx == len(top) - 1:
            seg_w = max(0.0, (bar_x + bar_w) - cx)
        color = LANG_COLOR_OVERRIDE.get(name, raw_colors.get(name, "#38BDF8"))
        segments.append(
            f'<rect x="{cx:.2f}" y="{bar_y}" width="{seg_w:.2f}" height="{bar_h}" fill="{color}">'
            f'<animate attributeName="opacity" values="0.78;1;0.78" dur="{3.2 + idx * 0.3:.1f}s" repeatCount="indefinite"/>'
            f"</rect>"
        )
        cx += seg_w

    # Detailed rows (2 columns x 4 rows)
    rows = []
    col_w = 216
    start_y = 104
    row_h = 46
    for i, (name, size) in enumerate(top):
        pct = (size / total_bytes) * 100
        color = LANG_COLOR_OVERRIDE.get(name, raw_colors.get(name, "#38BDF8"))
        col = i % 2
        row = i // 2
        x = 22 + col * (col_w + 14)
        y = start_y + row * row_h
        fill_w = max(6.0, (pct / 100.0) * (col_w - 4))
        rows.append(
            f"""
    <g transform="translate({x}, {y})">
      <circle cx="5" cy="8" r="4" fill="{color}"/>
      <text x="15" y="12" font-family="Inter, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif" font-size="12" font-weight="600" fill="#E2E8F0">{html.escape(name)}</text>
      <text x="{col_w}" y="12" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11" fill="#94A3B8">{pct:.1f}%</text>
      <rect x="0" y="21" width="{col_w}" height="5" rx="2.5" fill="#131B2E"/>
      <rect x="0" y="21" width="{fill_w:.2f}" height="5" rx="2.5" fill="{color}">
        <animate attributeName="width" from="0" to="{fill_w:.2f}" dur="1.1s" begin="{0.1 * i:.2f}s" fill="freeze"/>
      </rect>
    </g>"""
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="490" height="320" viewBox="0 0 490 320" fill="none" role="img" aria-label="Most used languages for {USERNAME}">
  <defs>
    <linearGradient id="bgL" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#070A12"/>
      <stop offset="100%" stop-color="#0B1020"/>
    </linearGradient>
    <radialGradient id="auraL" cx="15%" cy="85%" r="55%">
      <stop offset="0%" stop-color="#8B5CF6" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#070A12" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="barClip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6"/>
    </clipPath>
    <linearGradient id="lineGlow" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#8B5CF6" stop-opacity="0.5"/>
      <stop offset="50%" stop-color="#00E5FF" stop-opacity="0.7"/>
      <stop offset="100%" stop-color="#3B82F6" stop-opacity="0.5"/>
    </linearGradient>
  </defs>

  <rect x="0.75" y="0.75" width="488.5" height="318.5" rx="16" fill="url(#bgL)" stroke="#1E293B" stroke-width="1.2"/>
  <rect x="0.75" y="0.75" width="488.5" height="318.5" rx="16" fill="url(#auraL)"/>
  <line x1="250" y1="1.2" x2="468" y2="1.2" stroke="url(#lineGlow)" stroke-width="2" stroke-linecap="round">
    <animate attributeName="x1" values="250;22;250" dur="7s" repeatCount="indefinite"/>
    <animate attributeName="x2" values="468;240;468" dur="7s" repeatCount="indefinite"/>
  </line>

  <circle cx="30" cy="31" r="4" fill="#8B5CF6">
    <animate attributeName="opacity" values="0.35;1;0.35" dur="2.5s" repeatCount="indefinite"/>
  </circle>
  <text x="42" y="35" font-family="Inter, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif" font-size="14" font-weight="700" letter-spacing="0.3" fill="#F8FAFC">Language Distribution</text>
  <text x="468" y="35" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9.5" fill="#64748B">BYTE SHARE · TOP 8</text>
  <line x1="22" y1="49" x2="468" y2="49" stroke="#1E293B" stroke-width="1"/>

  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6" fill="#131B2E"/>
  <g clip-path="url(#barClip)">
    {''.join(segments)}
  </g>

  {''.join(rows)}

  <text x="22" y="305" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9" fill="#475569">PUBLIC NON-FORK REPOSITORIES · AUTO-UPDATED BY GITHUB ACTIONS</text>
</svg>
"""


def render_activity_graph(data: dict) -> str:
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    all_days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    # Show last 35 days for crisp readable peaks
    recent = all_days[-35:]
    max_c = max((d["contributionCount"] for d in recent), default=1)
    max_c = max(max_c, 1)

    w, h = 1000, 230
    pad_l, pad_r, pad_t, pad_b = 58, 34, 62, 42
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    pts = []
    for i, d in enumerate(recent):
        x = pad_l + (i / max(1, len(recent) - 1)) * plot_w
        y = pad_t + plot_h - (d["contributionCount"] / max_c) * (plot_h - 6)
        pts.append((x, y, d))

    line_d = " ".join(f"{'M' if i == 0 else 'L'} {x:.1f} {y:.1f}" for i, (x, y, _) in enumerate(pts))
    area_d = (
        f"M {pts[0][0]:.1f} {pad_t + plot_h:.1f} "
        + " ".join(f"L {x:.1f} {y:.1f}" for x, y, _ in pts)
        + f" L {pts[-1][0]:.1f} {pad_t + plot_h:.1f} Z"
    )

    grid_lines = []
    for frac in (0.0, 0.5, 1.0):
        gy = pad_t + plot_h - frac * (plot_h - 6)
        val = int(round(max_c * frac))
        grid_lines.append(
            f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{w - pad_r}" y2="{gy:.1f}" stroke="#1E293B" stroke-width="1" stroke-dasharray="3 5"/>'
            f'<text x="{pad_l - 10}" y="{gy + 3.5:.1f}" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9.5" fill="#475569">{val}</text>'
        )

    dots = []
    for i, (x, y, d) in enumerate(pts):
        if d["contributionCount"] > 0:
            dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="#0B1020" stroke="#00E5FF" stroke-width="1.6"/>')

    lx, ly, _ = pts[-1]
    labels_x = []
    for idx in (0, 8, 17, 26, len(recent) - 1):
        px, _, d = pts[idx]
        lbl = d["date"][5:]
        anchor = "start" if idx == 0 else ("end" if idx == len(recent) - 1 else "middle")
        labels_x.append(
            f'<text x="{px:.1f}" y="{h - 16}" text-anchor="{anchor}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="9.5" fill="#64748B">{lbl}</text>'
        )

    recent_sum = sum(d["contributionCount"] for d in recent)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" role="img" aria-label="Contribution activity graph for {USERNAME}">
  <defs>
    <linearGradient id="agBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#070A12"/>
      <stop offset="100%" stop-color="#0A1020"/>
    </linearGradient>
    <linearGradient id="agLine" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#8B5CF6"/>
      <stop offset="50%" stop-color="#3B82F6"/>
      <stop offset="100%" stop-color="#00E5FF"/>
    </linearGradient>
    <linearGradient id="agArea" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#00E5FF" stop-opacity="0.28"/>
      <stop offset="65%" stop-color="#3B82F6" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#070A12" stop-opacity="0"/>
    </linearGradient>
    <filter id="glowLine" x="-10%" y="-30%" width="120%" height="160%">
      <feGaussianBlur stdDeviation="3" result="b"/>
      <feMerge>
        <feMergeNode in="b"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>

  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16" fill="url(#agBg)" stroke="#1E293B" stroke-width="1.2"/>

  <circle cx="30" cy="29" r="4" fill="#3B82F6">
    <animate attributeName="opacity" values="0.35;1;0.35" dur="2.4s" repeatCount="indefinite"/>
  </circle>
  <text x="42" y="33" font-family="Inter, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif" font-size="14" font-weight="700" fill="#F8FAFC">Contribution Activity</text>
  <text x="{w - 24}" y="33" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10" fill="#94A3B8">LAST 35 DAYS · {recent_sum} CONTRIBUTIONS</text>

  {''.join(grid_lines)}

  <path d="{area_d}" fill="url(#agArea)"/>
  <path d="{line_d}" stroke="url(#agLine)" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round" filter="url(#glowLine)" stroke-dasharray="1800" stroke-dashoffset="1800">
    <animate attributeName="stroke-dashoffset" from="1800" to="0" dur="2s" fill="freeze"/>
  </path>

  {''.join(dots)}

  <!-- Pulsing latest marker -->
  <circle cx="{lx:.1f}" cy="{ly:.1f}" r="4.5" fill="#00E5FF">
    <animate attributeName="r" values="4;5.5;4" dur="2s" repeatCount="indefinite"/>
  </circle>
  <circle cx="{lx:.1f}" cy="{ly:.1f}" r="8" fill="none" stroke="#00E5FF" stroke-opacity="0.5" stroke-width="1.4">
    <animate attributeName="r" values="5;14;5" dur="2s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0.8;0;0.8" dur="2s" repeatCount="indefinite"/>
  </circle>

  {''.join(labels_x)}
</svg>
"""


def main() -> int:
    data = fetch_data()
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / "stats-card.svg").write_text(render_stats_card(data), encoding="utf-8")
    (ASSETS_DIR / "languages-card.svg").write_text(render_languages_card(data), encoding="utf-8")
    (ASSETS_DIR / "activity-graph.svg").write_text(render_activity_graph(data), encoding="utf-8")
    print("Generated stats-card.svg, languages-card.svg, and activity-graph.svg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
