"""World Football Elo ratings (eloratings.net), national teams."""

import unicodedata

import httpx

# Polymarket / ESPN spelling -> eloratings spelling
ALIASES = {"turkiye": "turkey", "czech republic": "czechia", "korea republic": "south korea",
           "ir iran": "iran", "usa": "united states", "cote d'ivoire": "ivory coast",
           "dr congo": "dr congo", "congo dr": "dr congo", "republic of ireland": "ireland"}


def norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower().strip()
    return ALIASES.get(s, s)


def ratings(client: httpx.Client) -> dict[str, float]:
    """Normalised country name -> Elo rating."""
    names = {}
    for line in client.get("https://www.eloratings.net/en.teams.tsv").text.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            names.setdefault(parts[0], parts[1])
    elo = {}
    for line in client.get("https://www.eloratings.net/World.tsv").text.splitlines():
        parts = line.split("\t")
        if len(parts) > 3 and parts[2] in names:
            elo[norm(names[parts[2]])] = float(parts[3])
    return elo
