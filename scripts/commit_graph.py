"""Render a monthly commit chart for all public repositories of the organization.

Data source: GET /repos/{org}/{repo}/stats/commit_activity (daily counts for the
last 52 weeks, default branch). Output: profile/assets/commit-activity.svg.
"""

import datetime as dt
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

ORG = os.environ.get("ORG", "Manacost-Labs")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN", "")
OUT = Path(__file__).resolve().parent.parent / "profile" / "assets" / "commit-activity.svg"
SKIP = {".github"}

MONTHS = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]


def api(path):
    req = urllib.request.Request(f"https://api.github.com{path}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "commit-graph")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = resp.read()
        return resp.status, (json.loads(body) if body else None)


def public_repos():
    repos, page = [], 1
    while True:
        _, data = api(f"/orgs/{ORG}/repos?type=public&per_page=100&page={page}")
        if not data:
            return repos
        repos += [r["name"] for r in data if not r["archived"] and not r["fork"] and r["name"] not in SKIP]
        page += 1


def commit_activity(repo):
    for _ in range(8):
        status, data = api(f"/repos/{ORG}/{repo}/stats/commit_activity")
        if status == 200 and isinstance(data, list):
            return data
        if status == 204:
            return []
        time.sleep(3)  # 202: GitHub is computing the statistics
    print(f"warning: no stats for {repo}", file=sys.stderr)
    return []


def collect():
    daily, per_repo = {}, {}
    for repo in public_repos():
        total = 0
        for week in commit_activity(repo):
            start = dt.datetime.fromtimestamp(week["week"], dt.timezone.utc).date()
            for i, n in enumerate(week["days"]):
                if n:
                    day = start + dt.timedelta(days=i)
                    daily[day] = daily.get(day, 0) + n
                    total += n
        if total:
            per_repo[repo] = total
    return daily, per_repo


def plural(n, one, few, many):
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def render(daily, per_repo, today):
    # Twelve calendar months ending with the current (partial) one.
    end = today.year * 12 + today.month - 1
    months = [divmod(i, 12) for i in range(end - 11, end + 1)]
    first = dt.date(months[0][0], months[0][1] + 1, 1)
    days = [first + dt.timedelta(days=i) for i in range((today - first).days + 1)]
    counts = [daily.get(d, 0) for d in days]
    values = [sum(c for d, c in zip(days, counts) if (d.year, d.month - 1) == m) for m in months]

    total = sum(counts)
    active = sum(1 for c in counts if c)
    streak = best = 0
    for c in counts:
        streak = streak + 1 if c else 0
        best = max(best, streak)

    stats = [
        (f"{total:,}".replace(",", " "), plural(total, "коммит", "коммита", "коммитов")),
        (str(active), plural(active, "активный день", "активных дня", "активных дней")),
        (str(best), plural(best, "день подряд", "дня подряд", "дней подряд")),
    ]
    stat_svg = "".join(
        f'<text x="{64 + i * 400}" y="196" font-size="72" font-weight="600" fill="#ffffff">{v}</text>'
        f'<text x="{68 + i * 400}" y="238" font-size="28" fill="#a1a1a1">{label}</text>'
        for i, (v, label) in enumerate(stats)
    )

    base, top, step, width = 520, 300, 96, 68
    peak = max(values) or 1
    bars = []
    for i, ((year, month), n) in enumerate(zip(months, values)):
        x = 64 + i * step
        h = round((base - top) * n / peak)
        fill = "url(#barNow)" if i == 11 else "url(#bar)"
        tip = f"{MONTHS[month]} {year}: {n}"
        if n:
            bars.append(f'<rect x="{x}" y="{base - h}" width="{width}" height="{h}" rx="4" fill="{fill}"{' stroke="#8f8f8f" stroke-width="2" stroke-dasharray="6 5"' if i == 11 else ''}><title>{tip}</title></rect>')
            bars.append(f'<text x="{x + width / 2}" y="{base - h - 14}" text-anchor="middle" font-size="26" font-weight="700" fill="#ffffff">{n}</text>')
        else:
            bars.append(f'<rect x="{x}" y="{base - 4}" width="{width}" height="4" rx="2" fill="#1f1f1f"><title>{tip}</title></rect>')
        bars.append(f'<text x="{x + width / 2}" y="{base + 42}" text-anchor="middle" font-size="26" fill="#a1a1a1">{MONTHS[month]}</text>')

    period = f"{MONTHS[months[0][1]]} {months[0][0]} — {MONTHS[months[-1][1]]} {months[-1][0]}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1292" height="652" viewBox="-6 -6 1292 652" role="img" aria-labelledby="t d">
<title id="t">Активность Manacost Labs</title>
<desc id="d">Коммиты во всех открытых репозиториях по месяцам, {period}: всего {total}, активных дней {active}.</desc>
<defs>
<linearGradient id="bar" x2="0" y2="1"><stop stop-color="#ededed"/><stop offset="1" stop-color="#8f8f8f"/></linearGradient>
<linearGradient id="barNow" x2="0" y2="1"><stop stop-color="#ededed" stop-opacity=".3"/><stop offset="1" stop-color="#8f8f8f" stop-opacity=".2"/></linearGradient>
</defs>
<rect x="1" y="1" width="1278" height="638" rx="16" fill="#000000" stroke="#2e2e2e" stroke-width="2"/>
<g font-family="'Segoe UI', Inter, 'Helvetica Neue', Arial, sans-serif">
<text x="64" y="84" font-size="40" font-weight="600" fill="#ffffff">Коммиты за год</text>
<text x="1216" y="82" text-anchor="end" font-size="26" fill="#8f8f8f">{period}</text>
{stat_svg}
<line x1="64" y1="{base}" x2="1216" y2="{base}" stroke="#2e2e2e" stroke-width="2"/>
{''.join(bars)}
<text x="64" y="614" font-size="22" fill="#666666">Открытые репозитории · обновлено {today.strftime('%d.%m.%Y')}</text>
</g>
</svg>
"""


LANG_OUT = OUT.parent / "languages.svg"
LANG_COLORS = {
    "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "Python": "#3572a5", "C#": "#178600",
    "PHP": "#4f5d95", "CSS": "#663399", "HTML": "#e34c26", "Go": "#00add8", "Rust": "#dea584",
}
TOP_LANGUAGES = 7


def collect_languages():
    totals = {}
    for repo in public_repos():
        _, data = api(f"/repos/{ORG}/{repo}/languages")
        for name, size in (data or {}).items():
            totals[name] = totals.get(name, 0) + size
    return totals


def render_languages(totals):
    ranked = sorted(totals.items(), key=lambda kv: -kv[1])
    rows = ranked[:TOP_LANGUAGES]
    rest = sum(size for _, size in ranked[TOP_LANGUAGES:])
    if rest:
        rows.append(("Другие", rest))
    total = sum(size for _, size in rows) or 1

    x, segments, legend = 64.0, [], []
    for i, (name, size) in enumerate(rows):
        color = LANG_COLORS.get(name, "#6e6e6e")
        width = 1152 * size / total
        share = f"{100 * size / total:.1f}".replace(".", ",")
        segments.append(f'<rect x="{x:.2f}" y="124" width="{width:.2f}" height="20" fill="{color}"><title>{name}: {share}%</title></rect>')
        x += width
        lx, ly = 64 + (i % 4) * 296, 206 + (i // 4) * 52
        legend.append(
            f'<circle cx="{lx + 8}" cy="{ly - 8}" r="8" fill="{color}"/>'
            f'<text x="{lx + 28}" y="{ly}" font-size="26" fill="#ededed">{name} '
            f'<tspan fill="#8f8f8f">{share}%</tspan></text>'
        )

    summary = ", ".join(name for name, _ in rows)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1292" height="316" viewBox="-6 -6 1292 316" role="img" aria-labelledby="t d">
<title id="t">Языки Manacost Labs</title>
<desc id="d">Доли языков в открытых репозиториях: {summary}.</desc>
<defs><clipPath id="bar"><rect x="64" y="124" width="1152" height="20" rx="10"/></clipPath></defs>
<rect x="1" y="1" width="1278" height="302" rx="16" fill="#000000" stroke="#2e2e2e" stroke-width="2"/>
<g font-family="'Segoe UI', Inter, 'Helvetica Neue', Arial, sans-serif">
<text x="64" y="80" font-size="40" font-weight="600" fill="#ffffff">Языки</text>
<text x="1216" y="78" text-anchor="end" font-size="26" fill="#8f8f8f">по объёму кода</text>
<g clip-path="url(#bar)">{''.join(segments)}</g>
{''.join(legend)}
</g>
</svg>
"""


def main():
    daily, per_repo = collect()
    today = dt.datetime.now(dt.timezone.utc).date()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(daily, per_repo, today), encoding="utf-8", newline="\n")
    LANG_OUT.write_text(render_languages(collect_languages()), encoding="utf-8", newline="\n")
    print(f"{OUT}: {sum(daily.values())} commits, {len(per_repo)} repos")


if __name__ == "__main__":
    main()
