#!/usr/bin/env python3
"""Collect recent Tipsport Extraliga games and public match data."""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import requests

SCOREBOARD_URL = "https://json.esports.cz/hokejcz/scoreboard/{date}.json"
S3_BASE = "https://s3-eu-west-1.amazonaws.com/hokej.cz"
LEAGUE_ID = "101"  # Tipsport extraliga
USER_AGENT = "tipsport-extraliga-scraper/1.0 (personal research)"


def get_json(session: requests.Session, url: str) -> Any | None:
    response = session.get(url, timeout=30)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.json()


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8-sig")
        return
    columns = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def flatten_match(match: dict[str, Any], game_date: str) -> dict[str, Any]:
    home = match.get("home") or {}
    away = match.get("visitor") or {}
    return {
        "game_id": match.get("hokejcz_id"),
        "onlajny_game_id": match.get("onlajny_id"),
        "date": game_date,
        "start_time": match.get("time"),
        "home_team": home.get("name"),
        "home_team_id": home.get("hokejcz_id"),
        "away_team": away.get("name"),
        "away_team_id": away.get("hokejcz_id"),
        "home_score": match.get("score_home"),
        "away_score": match.get("score_visitor"),
        "period_scores": ",".join(match.get("score_periods") or []),
        "status": match.get("match_status"),
        "status_name": match.get("match_actual_time_name"),
    }


def collect(args: argparse.Namespace) -> int:
    end = date.fromisoformat(args.end_date) if args.end_date else date.today()
    start = date.fromisoformat(args.start_date) if args.start_date else end - timedelta(days=args.days - 1)
    if start > end:
        raise ValueError("--start-date darf nicht nach --end-date liegen.")

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
    out: Path = args.out
    games_by_id: dict[str, tuple[str, dict[str, Any]]] = {}
    scoreboard_records: dict[str, Any] = {}

    current = start
    while current <= end:
        day = current.isoformat()
        payload = get_json(session, SCOREBOARD_URL.format(date=day))
        if payload is not None:
            scoreboard_records[day] = payload
            league = payload.get(LEAGUE_ID) or {}
            for match in league.get("matches", []):
                game_id = match.get("hokejcz_id")
                if game_id is not None:
                    games_by_id[str(game_id)] = (day, match)
        current += timedelta(days=1)
        if args.delay:
            time.sleep(args.delay)

    write_json(out / "scoreboards.json", scoreboard_records)
    matches = [(gid, *record) for gid, record in games_by_id.items()]
    matches.sort(key=lambda item: (item[1], item[0]))
    if args.limit:
        matches = matches[:args.limit]
    write_csv(out / "schedule.csv", [flatten_match(match, day) for _, day, match in matches])

    for index, (game_id, game_day, match) in enumerate(matches, start=1):
        # The archive uses the season start year; the Czech season turns over in summer.
        parsed_day = date.fromisoformat(game_day)
        season_start = parsed_day.year if parsed_day.month >= 7 else parsed_day.year - 1
        urls = {
            "play_by_play": f"{S3_BASE}/match/{season_start}/full/{game_id}.json",
            "mobile_commentary": f"{S3_BASE}/match/{season_start}/mobile/{game_id}.json",
            "shots": f"{S3_BASE}/visualization/shots/{game_id}.json",
            "events": f"{S3_BASE}/visualization/events/{game_id}.json",
        }
        details: dict[str, Any] = {"scoreboard": match, "data": {}}
        for name, url in urls.items():
            try:
                details["data"][name] = get_json(session, url)
            except (requests.RequestException, ValueError) as error:
                details["data"][name] = {"fetch_error": str(error)}
        write_json(out / "games" / f"{game_id}.json", details)
        print(f"{index}/{len(matches)} — {game_day} — {game_id}")
        if args.delay:
            time.sleep(args.delay)

    print(f"Fertig: {len(matches)} Extraliga-Spiele gespeichert ({start} bis {end}) in {out}")
    if not games_by_id:
        print("Für diesen Zeitraum lieferte das rollierende Scoreboard keine Extraliga-Spiele.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Öffentliche Spiel- und Matchdaten der Tipsport Extraliga abrufen")
    parser.add_argument("--days", type=int, default=14, help="Tage rückwärts ab heute (Standard: 14)")
    parser.add_argument("--start-date", help="Startdatum inkl. als YYYY-MM-DD")
    parser.add_argument("--end-date", help="Enddatum inkl.; Standard: heute")
    parser.add_argument("--out", type=Path, default=Path("data"), help="Ausgabeordner")
    parser.add_argument("--limit", type=int, help="Höchstens so viele Spiele laden")
    parser.add_argument("--delay", type=float, default=0.25, help="Pause zwischen Abrufen in Sekunden")
    args = parser.parse_args()
    if args.days < 1:
        parser.error("--days muss mindestens 1 sein.")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit muss mindestens 1 sein.")
    try:
        return collect(args)
    except (requests.RequestException, ValueError) as error:
        print(f"Fehler beim Abruf: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
