# Tipsport Extraliga & KHL scrapers

Small Python command-line scrapers for recent public Tipsport Extraliga and KHL schedules and match data.

## Tipsport Extraliga

Selects only league `101` from the hokej.cz/eSports scoreboard, so matches from other Czech competitions are excluded.

For each selected game, it saves the scoreboard record and available play-by-play, mobile commentary, shot coordinates, and event progression data. The output also includes a flattened `schedule.csv` and raw daily scoreboards in `scoreboards.json`.

The scoreboard is a rolling archive, so older dates can return no data even when a game was played. This scraper targets recent games; the public match archive does not provide a complete historical Extraliga ID list.

## KHL

Uses the public KHL Webcaster mobile API at `khl.api.webcaster.pro`. Direct requests to the khl.ru REST API may return HTTP 403, but the Webcaster API provides the KHL schedule and rich per-game team/player stats, goals, penalties, lineups, venue, and officials. Shot-by-shot play-by-play from khl.ru is not included in this alternate feed.

## Install

Requires Python 3.10 or later.

```bash
python -m pip install .
```

## Run

Fetch recent Tipsport Extraliga games (last 14 days):

```bash
tipsport-extraliga-scraper
```

Fetch a particular Extraliga day:

```bash
tipsport-extraliga-scraper --start-date 2026-11-29 --end-date 2026-11-29 --out data/extraliga/2026-11-29
```

Fetch KHL games for the 2026/27 regular season:

```bash
khl-scraper --season 2027 --stage regular --out data/khl/2026-27
```

Fetch only completed KHL games or limit a run while trying it out:

```bash
khl-scraper --season 2027 --played-only --limit 5 --out data/khl/sample
```

The season is its end year (`2027` means 2026/27). Playoffs are a separate stage. For KHL, each match is saved under `games/<khl-game-id>.json`; `schedule.csv` gives a flattened schedule and `schedule_raw.json` preserves the API response. Match detail JSON retains nested team and player data.

## Data sources

- [Tipsport Extraliga on hokej.cz](https://www.hokej.cz/tipsport-extraliga/)
- [Daily hokej.cz scoreboard JSON](https://json.esports.cz/hokejcz/scoreboard/2026-11-29.json), where `101` identifies Tipsport Extraliga.
- [hokej.cz archive endpoint reference](https://py.sportsdataverse.org/docs/elh/reference/elh) for Extraliga play-by-play, shots, and event data.
- [KHL Webcaster API reference](https://py.sportsdataverse.org/docs/khl/reference/khl_webcaster) for the public KHL schedule and match endpoints.

Use the source websites' terms and applicable data rights. This repository contains the scrapers, not a redistributed copy of the source datasets.
