# Copyright (c) 2026 Fran Rudes (@Erothan-11)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Profile cards (stats.svg, langs.svg) from the GitHub API, stdlib only.

Run by .github/workflows/stats.yml once a day; needs GITHUB_TOKEN.
"""
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

USER = os.environ.get("STATS_USER", "Erothan-11")
TOKEN = os.environ["GITHUB_TOKEN"]
OUT = sys.argv[1] if len(sys.argv) > 1 else "assets"

BG, TITLE, TEXT, MUTED = "#0D1117", "#00FF41", "#C9D1D9", "#8B949E"
FONT = "font-family='Segoe UI,Ubuntu,Helvetica,Arial,sans-serif'"
COLORS = {"Python": "#3572A5", "HTML": "#E34F26", "Shell": "#89E051", "JavaScript": "#F1E05A",
          "TypeScript": "#3178C6", "PowerShell": "#012456", "CSS": "#663399", "PHP": "#4F5D95",
          "Go": "#00ADD8", "C": "#555555", "Dockerfile": "#384D54", "Jupyter Notebook": "#DA5B0B"}


def api(path, data=None):
    url = path if path.startswith("http") else "https://api.github.com" + path
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None,
                                 headers={"Authorization": "Bearer " + TOKEN,
                                          "Accept": "application/vnd.github+json",
                                          "User-Agent": "profile-stats"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def repos():
    out, page = [], 1
    while True:
        batch = api("/users/%s/repos?per_page=100&type=owner&page=%d" % (USER, page))
        out += batch
        if len(batch) < 100:
            return out
        page += 1


def contributions():
    q = """query($login:String!){user(login:$login){contributionsCollection{
      totalCommitContributions totalPullRequestContributions totalIssueContributions
      contributionCalendar{totalContributions}}}}"""
    c = api("/graphql", {"query": q, "variables": {"login": USER}})["data"]["user"]["contributionsCollection"]
    return c["contributionCalendar"]["totalContributions"], c["totalCommitContributions"], \
        c["totalPullRequestContributions"]


def card(w, h, title, body):
    return ("<svg xmlns='http://www.w3.org/2000/svg' width='%d' height='%d' viewBox='0 0 %d %d'>"
            "<rect width='100%%' height='100%%' rx='6' fill='%s'/>"
            "<text x='25' y='35' %s font-size='18' font-weight='600' fill='%s'>%s</text>%s</svg>\n"
            % (w, h, w, h, BG, FONT, TITLE, escape(title), body))


def stats_svg(own, total, commits, prs):
    rows = [("Repositorios públicos", len(own)), ("Estrellas", sum(r["stargazers_count"] for r in own)),
            ("Contribuciones (último año)", total), ("Commits (último año)", commits)]
    body = ""
    for i, (k, v) in enumerate(rows):
        y = 70 + i * 26
        body += ("<text x='25' y='%d' %s font-size='14' fill='%s'>%s</text>"
                 "<text x='330' y='%d' %s font-size='14' font-weight='700' fill='%s' text-anchor='end'>%s</text>"
                 % (y, FONT, TEXT, escape(k), y, FONT, TITLE, v))
    return card(360, 175, "Estadísticas de %s" % USER, body)


def langs_svg(own):
    total = {}
    for r in own:
        if r["name"] == USER:   # this repo: only the card script
            continue
        for lang, n in api(r["languages_url"]).items():
            total[lang] = total.get(lang, 0) + n
    top = sorted(total.items(), key=lambda kv: -kv[1])[:6]
    s = float(sum(n for _, n in top)) or 1.0
    top = [(lang, n) for lang, n in top if n / s >= 0.001]   # no 0.0% entries
    bar, x = "", 25.0
    for lang, n in top:
        w = 250 * n / s
        bar += "<rect x='%.1f' y='55' width='%.1f' height='8' fill='%s'/>" % (x, w, COLORS.get(lang, MUTED))
        x += w
    body = "<clipPath id='c'><rect x='25' y='55' width='250' height='8' rx='4'/></clipPath><g clip-path='url(#c)'>%s</g>" % bar
    for i, (lang, n) in enumerate(top):
        cx, cy = 25 + (i % 2) * 130, 90 + (i // 2) * 26
        body += ("<circle cx='%d' cy='%d' r='5' fill='%s'/><text x='%d' y='%d' %s font-size='13' fill='%s'>%s %.1f%%</text>"
                 % (cx + 5, cy - 4, COLORS.get(lang, MUTED), cx + 16, cy, FONT, TEXT, escape(lang), 100 * n / s))
    return card(300, 175, "Lenguajes más usados", body)


def main():
    own = [r for r in repos() if not r["fork"] and not r["archived"] and not r["private"]]
    total, commits, prs = contributions()
    os.makedirs(OUT, exist_ok=True)
    for name, svg in (("stats.svg", stats_svg(own, total, commits, prs)), ("langs.svg", langs_svg(own))):
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(svg)


if __name__ == "__main__":
    main()
