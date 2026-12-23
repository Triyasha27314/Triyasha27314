"""Build a profile card using only current public GitHub API data."""
import json
import os
from collections import Counter
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

COLORS = ["#D9C2F0", "#EAC8DB", "#A8D8C2", "#B1BFE7", "#EBC58D"]


def get_json(path, token):
    request = Request("https://api.github.com" + path, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "cozy-profile-stats",
    })
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def collect(username, token):
    user = quote(username, safe="")
    profile = get_json(f"/users/{user}", token)
    own_repos = []
    page = 1
    while True:
        repos = get_json(f"/users/{user}/repos?type=owner&per_page=100&page={page}", token)
        own_repos.extend(r for r in repos if not r["fork"] and not r["private"]
                         and r["name"].lower() != username.lower())
        if len(repos) < 100:
            break
        page += 1

    languages = Counter()
    for repo in own_repos:
        name = quote(repo["name"], safe="")
        languages.update(get_json(f"/repos/{user}/{name}/languages", token))
    return profile["public_repos"], profile["followers"], sum(
        r["stargazers_count"] for r in own_repos
    ), languages


def render_svg(repos, followers, stars, languages):
    total = sum(languages.values())
    top = [(name, count) for name, count in languages.most_common(5) if count > 0]
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 236" role="img" aria-labelledby="title desc">',
        '<title id="title">GitHub public activity and repository languages</title>',
        '<desc id="desc">Public repository count, followers, stars on original repositories, and top languages by code bytes.</desc>',
        '<rect x="1" y="1" width="758" height="234" rx="14" fill="#211A30" stroke="#69567E" stroke-width="2"/>',
        '<path d="M 366 24 V 212" stroke="#69567E" stroke-width="1"/>',
        '<g font-family="ui-monospace, SFMono-Regular, Consolas, monospace">',
        '<text x="26" y="40" fill="#E7D1F6" font-size="18" font-weight="bold">PUBLIC ACTIVITY</text>',
        '<text x="391" y="40" fill="#E7D1F6" font-size="18" font-weight="bold">TOP LANGUAGES</text>',
    ]
    for i, (label, value) in enumerate([
        ("Public repositories", repos), ("Followers", followers), ("Project stars", stars)
    ]):
        y = 83 + i * 51
        svg.extend([
            f'<rect x="27" y="{y-11}" width="7" height="7" rx="1" fill="{COLORS[i]}"/>',
            f'<text x="44" y="{y}" fill="#D9CFE5" font-size="15">{label}</text>',
            f'<text x="333" y="{y}" fill="#F4D9FC" font-size="22" font-weight="bold" text-anchor="end">{value:,}</text>',
        ])
    if total and top:
        for i, (name, count) in enumerate(top):
            y = 73 + i * 27
            percentage = 100 * count / total
            safe_name = escape(name if len(name) < 20 else name[:18] + "…")
            svg.extend([
                f'<rect x="392" y="{y-11}" width="8" height="8" rx="1" fill="{COLORS[i]}"/>',
                f'<text x="409" y="{y-3}" fill="#E6DEEE" font-size="13">{safe_name}</text>',
                f'<text x="733" y="{y-3}" fill="#F4D9FC" font-size="13" text-anchor="end">{percentage:.1f}%</text>',
                f'<rect x="391" y="{y+3}" width="342" height="4" rx="2" fill="#3B304D"/>',
                f'<rect x="391" y="{y+3}" width="{342 * percentage / 100:.2f}" height="4" rx="2" fill="{COLORS[i]}"/>',
            ])
        svg.append('<text x="391" y="220" fill="#B7A5C7" font-size="11">Share of code bytes · non-fork public projects</text>')
    else:
        svg.append('<text x="391" y="91" fill="#D9CFE5" font-size="15">No public project code yet.</text>')
    svg.append('</g></svg>')
    return "\n".join(svg)


if __name__ == "__main__":
    username = os.environ["PROFILE_USER"]
    token = os.environ["GITHUB_TOKEN"]
    out = Path("dist")
    out.mkdir(exist_ok=True)
    (out / "profile-stats.svg").write_text(render_svg(*collect(username, token)), encoding="utf-8")
