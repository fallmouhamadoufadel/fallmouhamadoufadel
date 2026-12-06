"""Génère des cartes de statistiques SVG à partir de tous les dépôts (publics et privés)."""

import os
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

import requests

API_URL = "https://api.github.com"
TOKEN = os.environ["PROFILE_TOKEN"]
OUTPUT_DIR = Path("assets")
TOP_LANGUAGES = 6
BAR_MAX_WIDTH = 200

HEADERS = {
    "Accept": "application/vnd.github+json",
    "Authorization": f"Bearer {TOKEN}",
}

BACKGROUND = "#0d1117"
BORDER = "#30363d"
TEXT = "#c9d1d9"
TITLE = "#58a6ff"
FONT = "Segoe UI, Ubuntu, Helvetica, Arial, sans-serif"
COLORS = ["#58a6ff", "#3fb950", "#d29922", "#f85149", "#bc8cff", "#39c5cf"]

CONTRIBUTIONS_QUERY = """
query {
  viewer {
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
    }
  }
}
"""


def get_json(url: str, **params) -> list | dict:
    """Effectue une requête GET authentifiée et renvoie le JSON."""
    response = requests.get(url, headers=HEADERS, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def fetch_repos() -> list[dict]:
    """Récupère tous les dépôts dont tu es propriétaire, page par page."""
    repos: list[dict] = []
    page = 1
    while True:
        batch = get_json(
            f"{API_URL}/user/repos", per_page=100, page=page, affiliation="owner"
        )
        if not batch:
            return repos
        repos.extend(batch)
        page += 1


def fetch_language_bytes(repos: list[dict]) -> Counter:
    """Additionne le nombre d'octets de code par langage sur tous les dépôts."""
    totals: Counter = Counter()
    for repo in repos:
        totals.update(get_json(f"{API_URL}/repos/{repo['full_name']}/languages"))
    return totals


def fetch_contribution_count() -> int:
    """Compte les contributions des 12 derniers mois, y compris privées."""
    response = requests.post(
        f"{API_URL}/graphql",
        headers=HEADERS,
        json={"query": CONTRIBUTIONS_QUERY},
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()["data"]["viewer"]["contributionsCollection"]
    return data["totalCommitContributions"] + data["restrictedContributionsCount"]


def svg_card(width: int, height: int, title: str, body: str) -> str:
    """Enveloppe le contenu dans une carte SVG avec fond, bordure et titre."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="8" fill="{BACKGROUND}" stroke="{BORDER}"/>
  <text x="25" y="38" font-family="{FONT}" font-size="18" font-weight="600" fill="{TITLE}">{escape(title)}</text>
{body}
</svg>
"""


def render_stats_card(stats: dict[str, int]) -> str:
    """Dessine la carte des chiffres clés."""
    rows = [
        ("Dépôts (publics et privés)", stats["repos"]),
        ("Étoiles reçues", stats["stars"]),
        ("Contributions (12 mois)", stats["contributions"]),
        ("Langages utilisés", stats["languages"]),
    ]
    lines = []
    for index, (label, value) in enumerate(rows):
        y = 80 + index * 32
        lines.append(
            f'  <text x="25" y="{y}" font-family="{FONT}" font-size="14" fill="{TEXT}">{escape(label)}</text>\n'
            f'  <text x="395" y="{y}" font-family="{FONT}" font-size="14" font-weight="600" '
            f'text-anchor="end" fill="{TEXT}">{value}</text>'
        )
    return svg_card(420, 72 + 32 * len(rows), "Statistiques GitHub", "\n".join(lines))


def render_languages_card(language_bytes: Counter) -> str:
    """Dessine la carte de répartition des langages sous forme de barres."""
    total = sum(language_bytes.values()) or 1
    lines = []
    for index, (language, size) in enumerate(language_bytes.most_common(TOP_LANGUAGES)):
        y = 80 + index * 32
        share = size / total
        color = COLORS[index % len(COLORS)]
        lines.append(
            f'  <text x="25" y="{y}" font-family="{FONT}" font-size="14" fill="{TEXT}">{escape(language)}</text>\n'
            f'  <rect x="130" y="{y - 11}" width="{BAR_MAX_WIDTH * share:.1f}" height="12" rx="6" fill="{color}"/>\n'
            f'  <text x="395" y="{y}" font-family="{FONT}" font-size="13" '
            f'text-anchor="end" fill="{TEXT}">{share * 100:.1f} %</text>'
        )
    height = 72 + 32 * max(len(lines), 1)
    return svg_card(420, height, "Langages les plus utilisés", "\n".join(lines))


def main() -> None:
    repos = [repo for repo in fetch_repos() if not repo["fork"]]
    language_bytes = fetch_language_bytes(repos)

    stats = {
        "repos": len(repos),
        "stars": sum(repo["stargazers_count"] for repo in repos),
        "contributions": fetch_contribution_count(),
        "languages": len(language_bytes),
    }

    OUTPUT_DIR.mkdir(exist_ok=True)
    (OUTPUT_DIR / "stats.svg").write_text(render_stats_card(stats), encoding="utf-8")
    (OUTPUT_DIR / "languages.svg").write_text(
        render_languages_card(language_bytes), encoding="utf-8"
    )


if __name__ == "__main__":
    main()