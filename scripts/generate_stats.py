#!/usr/bin/env python3
"""Genera 3 SVG para el README del perfil de GitHub:
  assets/languages-radar.svg  -> radar de lenguajes (escala raíz cuadrada)
  assets/languages-top.svg    -> principales lenguajes (barras)
  assets/stats.svg            -> repositorios, commits, PRs, estrellas
Solo usa la librería estándar de Python (sin pip install).
"""
import json
import math
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape

USER = os.environ.get("GH_USER", "Yessibeth")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.environ.get("OUT_DIR", "assets")

BG = "#0d1117"
BORDER = "#ff8a2b"
TITLE = "#ff8a2b"
TEXT = "#e6edf3"
MUTED = "#8b949e"
GRID = "#30363d"
ACCENT = "#38bdf8"
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"

LANG_COLORS = {
    "HTML": "#e34c26", "CSS": "#a855f7", "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6", "Python": "#3572a5", "Java": "#b07219",
    "PHP": "#4f5d95", "C": "#8b949e", "C++": "#f34b7d", "C#": "#178600",
    "SQL": "#e38c00", "Shell": "#89e051", "PLpgSQL": "#336790",
    "Dockerfile": "#384d54", "Jupyter Notebook": "#da5b0b",
}
FALLBACK = ["#38bdf8", "#ff8a2b", "#a855f7", "#22c55e", "#ec4899", "#eab308"]


def api(path):
    url = path if path.startswith("http") else "https://api.github.com" + path
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-stats-generator",
    }
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def safe_total(path):
    try:
        return api(path).get("total_count", 0)
    except Exception as e:  # la búsqueda puede fallar por límite de uso
        print("Aviso:", path, e)
        return 0


def collect():
    repos, page = [], 1
    while True:
        batch = api(f"/users/{USER}/repos?per_page=100&type=owner&page={page}")
        repos += batch
        if len(batch) < 100:
            break
        page += 1

    own = [r for r in repos if not r["fork"]]
    langs = {}
    for r in own:
        try:
            for name, size in api(r["languages_url"]).items():
                langs[name] = langs.get(name, 0) + size
        except Exception as e:
            print("Aviso:", r["name"], e)

    stars = sum(r["stargazers_count"] for r in own)
    since = (datetime.now(timezone.utc) - timedelta(days=365)).strftime("%Y-%m-%d")
    commits = safe_total(f"/search/commits?q=author:{USER}+author-date:>={since}&per_page=1")
    prs = safe_total(f"/search/issues?q=author:{USER}+type:pr&per_page=1")

    total = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: kv[1], reverse=True)[:5]
    top = [(n, s * 100 / total) for n, s in top]
    return {"repos": len(own), "commits": commits, "prs": prs, "stars": stars, "top": top}


def color_for(name, i):
    return LANG_COLORS.get(name, FALLBACK[i % len(FALLBACK)])


def card(w, h, body, extra_defs=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" font-family="{FONT}">'
        f'<defs>{extra_defs}</defs>'
        f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="14" fill="{BG}" stroke="{BORDER}" stroke-width="1.5"/>'
        f'{body}</svg>'
    )


def radar_svg(top, today):
    w, h = 460, 360
    cx, cy, R = 230, 188, 100
    items = list(top)
    while len(items) < 3:
        items.append(("", 0.0))
    n = len(items)
    mx = max((p for _, p in items), default=1) or 1

    def pt(i, frac):
        a = -math.pi / 2 + i * 2 * math.pi / n
        return cx + R * frac * math.cos(a), cy + R * frac * math.sin(a)

    parts = [f'<text x="24" y="38" fill="{TITLE}" font-size="15" font-weight="700">Radar de lenguajes</text>']
    for k in (0.25, 0.5, 0.75, 1.0):
        pts = " ".join("%.1f,%.1f" % pt(i, k) for i in range(n))
        parts.append(f'<polygon points="{pts}" fill="none" stroke="{GRID}" stroke-width="1"/>')
    for i in range(n):
        x, y = pt(i, 1.0)
        parts.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')

    data = [pt(i, math.sqrt(p / mx)) for i, (_, p) in enumerate(items)]
    poly = " ".join("%.1f,%.1f" % d for d in data)
    parts.append(f'<polygon points="{poly}" fill="{ACCENT}" fill-opacity="0.25" stroke="{ACCENT}" stroke-width="2"/>')
    for (x, y), (name, _) in zip(data, items):
        if name:
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{ACCENT}"/>')

    for i, (name, _) in enumerate(items):
        if not name:
            continue
        a = -math.pi / 2 + i * 2 * math.pi / n
        lx = cx + (R + 22) * math.cos(a)
        ly = cy + (R + 22) * math.sin(a) + 4
        anchor = "middle" if abs(math.cos(a)) < 0.3 else ("start" if math.cos(a) > 0 else "end")
        parts.append(f'<text x="{lx:.1f}" y="{ly:.1f}" fill="{TEXT}" font-size="12" text-anchor="{anchor}">{escape(name)}</text>')

    parts.append(f'<text x="24" y="{h-18}" fill="{MUTED}" font-size="11">Proporción de código por lenguaje, escala raíz cuadrada</text>')
    return card(w, h, "".join(parts))


def top_svg(top, today):
    w, h = 460, 360
    x0, bw = 24, 412
    parts = [f'<text x="24" y="38" fill="{TITLE}" font-size="15" font-weight="700">Principales lenguajes</text>']
    clip = f'<clipPath id="c"><rect x="{x0}" y="56" width="{bw}" height="10" rx="5"/></clipPath>'

    if not top:
        parts.append(f'<text x="24" y="100" fill="{MUTED}" font-size="13">Aún no hay lenguajes para mostrar.</text>')
    else:
        total = sum(p for _, p in top) or 1
        x = x0
        seg = []
        for i, (name, p) in enumerate(top):
            sw = bw * p / total
            seg.append(f'<rect x="{x:.1f}" y="56" width="{sw:.1f}" height="10" fill="{color_for(name, i)}"/>')
            x += sw
        parts.append(f'<g clip-path="url(#c)">{"".join(seg)}</g>')

        y = 100
        for i, (name, p) in enumerate(top):
            col = color_for(name, i)
            parts.append(f'<circle cx="{x0+5}" cy="{y-4}" r="5" fill="{col}"/>')
            parts.append(f'<text x="{x0+18}" y="{y}" fill="{TEXT}" font-size="13">{escape(name)}</text>')
            parts.append(f'<text x="{x0+bw}" y="{y}" fill="{col}" font-size="13" text-anchor="end">{p:.1f}%</text>')
            parts.append(f'<rect x="{x0}" y="{y+9}" width="{bw}" height="5" rx="2.5" fill="{GRID}"/>')
            parts.append(f'<rect x="{x0}" y="{y+9}" width="{max(bw*p/100, 4):.1f}" height="5" rx="2.5" fill="{col}"/>')
            y += 46

    parts.append(f'<text x="24" y="{h-18}" fill="{MUTED}" font-size="11">actualizado el {today}</text>')
    return card(w, h, "".join(parts), clip)


def stats_svg(s, today):
    w, h = 940, 120
    cells = [("Repositorios", s["repos"]), ("Commits en el último año", s["commits"]),
             ("Pull requests", s["prs"]), ("Estrellas recibidas", s["stars"])]
    colw = (w - 40) / 4
    parts = []
    for i, (label, val) in enumerate(cells):
        x = 20 + i * colw
        if i:
            parts.append(f'<line x1="{x:.1f}" y1="24" x2="{x:.1f}" y2="{h-24}" stroke="{GRID}"/>')
        parts.append(f'<text x="{x+22:.1f}" y="48" fill="{TEXT}" font-size="13">{escape(label)}</text>')
        parts.append(f'<text x="{x+22:.1f}" y="92" fill="{ACCENT}" font-size="34" font-weight="700">{val}</text>')
    return card(w, h, "".join(parts))


def main():
    os.makedirs(OUT, exist_ok=True)
    s = collect()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    files = {
        "languages-radar.svg": radar_svg(s["top"], today),
        "languages-top.svg": top_svg(s["top"], today),
        "stats.svg": stats_svg(s, today),
    }
    for name, svg in files.items():
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(svg)
        print("Generado", name)


if __name__ == "__main__":
    main()
