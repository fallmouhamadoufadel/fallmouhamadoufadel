"""Met à jour la section « dépôts » du README de profil GitHub."""

import os
import re
from collections import Counter
from pathlib import Path

import requests

USERNAME = os.environ["GITHUB_USERNAME"]
TOKEN = os.environ.get("GITHUB_TOKEN")
README_PATH = Path("README.md")
START_MARKER = "<!-- REPOS:START -->"
END_MARKER = "<!-- REPOS:END -->"
MAX_REPOS = 6


def fetch_repos(username: str) -> list[dict]:
    """Récupère les dépôts publics de l'utilisateur, du plus récent au plus ancien."""
    headers = {"Accept": "application/vnd.github+json"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"

    response = requests.get(
        f"https://api.github.com/users/{username}/repos",
        headers=headers,
        params={"per_page": 100, "sort": "pushed", "type": "owner"},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def keep_relevant(repos: list[dict], username: str) -> list[dict]:
    """Exclut les forks et le dépôt de profil lui-même."""
    return [
        repo
        for repo in repos
        if not repo["fork"] and repo["name"].lower() != username.lower()
    ]


def build_summary(repos: list[dict]) -> str:
    """Construit la ligne de chiffres clés."""
    total_stars = sum(repo["stargazers_count"] for repo in repos)
    languages = {repo["language"] for repo in repos if repo["language"]}
    return (
        f"**{len(repos)}** dépôts publics · **{total_stars}** ⭐ · "
        f"**{len(languages)}** langages"
    )


def build_repos_table(repos: list[dict]) -> str:
    """Construit le tableau des dépôts les plus récemment modifiés."""
    lines = [
        "| Projet | Description | Langage | Dernière mise à jour |",
        "|--------|-------------|---------|----------------------|",
    ]
    for repo in repos[:MAX_REPOS]:
        description = repo["description"] or "—"
        language = repo["language"] or "—"
        updated = repo["pushed_at"][:10]
        lines.append(
            f"| [{repo['name']}]({repo['html_url']}) | {description} "
            f"| {language} | {updated} |"
        )
    return "\n".join(lines)


def build_languages_table(repos: list[dict]) -> str:
    """Construit le tableau de répartition des langages par nombre de dépôts."""
    counts = Counter(repo["language"] for repo in repos if repo["language"])
    total = sum(counts.values())

    lines = [
        "| Langage | Dépôts | Part |",
        "|---------|--------|------|",
    ]
    for language, count in counts.most_common():
        lines.append(f"| {language} | {count} | {count / total * 100:.0f} % |")
    return "\n".join(lines)


def replace_section(content: str, new_section: str) -> str:
    """Remplace le texte situé entre les deux marqueurs."""
    pattern = re.compile(
        rf"({re.escape(START_MARKER)}).*?({re.escape(END_MARKER)})",
        flags=re.DOTALL,
    )
    if not pattern.search(content):
        raise ValueError("Marqueurs introuvables dans le README.")
    return pattern.sub(lambda m: f"{m.group(1)}\n{new_section}\n{m.group(2)}", content)


def main() -> None:
    repos = keep_relevant(fetch_repos(USERNAME), USERNAME)

    section = "\n\n".join(
        [
            build_summary(repos),
            build_repos_table(repos),
            "**Répartition des langages**",
            build_languages_table(repos),
        ]
    )

    content = README_PATH.read_text(encoding="utf-8")
    README_PATH.write_text(replace_section(content, section), encoding="utf-8")


if __name__ == "__main__":
    main()