# Tipsport Extraliga scraper

A small Python command-line scraper for recent public Tipsport Extraliga schedules and match data. It filters the shared scoreboard feed to league `101`, so matches from other Czech competitions are not included.

## What it downloads

For each selected game, it saves the scoreboard record and available play-by-play, mobile commentary, shot coordinates, and event progression data. The output also includes a flattened `schedule.csv` and the raw daily scoreboards in `scoreboards.json`.

The scoreboard is a rolling archive, so older dates can return no data even when a game was played. This project targets recent games; the public match archive does not provide a complete historical Extraliga ID list.

## Install

Requires Python 3.10 or later.

```bash
python -m pip install .
```

## Run

Fetch the most recent 14 days:

```bash
tipsport-extraliga-scraper
```

Fetch a specific day:

```bash
tipsport-extraliga-scraper --start-date 2026-11-29 --end-date 2026-11-29 --out data/2026-11-29
```

Fetch up to five games from the last 30 days:

```bash
tipsport-extraliga-scraper --days 30 --limit 5 --out data/sample
```

Dates are inclusive and use `YYYY-MM-DD`. Each game is saved under `games/<game-id>.json`. Generated data is ignored by Git by default.

## Data sources

- [Tipsport Extraliga on hokej.cz](https://www.hokej.cz/tipsport-extraliga/)
- [Daily scoreboard JSON](https://json.esports.cz/hokejcz/scoreboard/2026-11-29.json), where `101` identifies Tipsport Extraliga.
- [hokej.cz archive endpoint reference](https://py.sportsdataverse.org/docs/elh/reference/elh) for play-by-play, shots, and event data.

Please follow the source websites' terms and applicable data rights. This repository contains the scraper, not a redistributed copy of the source dataset.
