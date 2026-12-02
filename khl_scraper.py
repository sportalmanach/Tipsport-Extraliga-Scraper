#!/usr/bin/env python3
"""Collect KHL schedules and match statistics from the public Webcaster API."""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

API = "https://khl.api.webcaster.pro/api/khl_mobile"
USER_AGENT = "khl-webcaster-scraper/1.0 (personal research)"
OMIT_KEYS = {"bets", "transactions", "m3u8_url", "feed_url", "iframe_url", "iframe_code"}


def clean_payload(value: Any) -> Any:
    """Keep game data while omitting odds, playback URLs, and embedded players."""
    if isinstance(value, dict):
        return {
            key: clean_payload(item)
            for key, item in value.items()
            if key.lower() not in OMIT_KEYS and key.lower() not in {"ip", "caller_ip"}
        }
    if isinstance(value, list):
        return [clean_payload(item) for item in value]
    return value


def get_json(session: requests.Session, path: str, params: dict[str, Any]) -> Any:
    response = session.get(f"{API}/{path}", params=params, timeout=30)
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
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def event_of(row: dict[str, Any]) -> dict[str, Any]:
    event = row.get("event", row)
    return event if isinstance(event, dict) else {}


def iso_from_epoch(value: Any, divisor: int = 1) -> str | None:
    try:
        return datetime.fromtimestamp(float(value) / divisor, tz=timezone.utc).isoformat()
    except (TypeError, ValueError, OSError, OverflowError):
        return None


def flatten_event(event: dict[str, Any], season: int, stage: str) -> dict[str, Any]:
    home = event.get("team_a") or {}
    away = event.get("team_b") or {}
    return {
        "webcaster_event_id": event.get("id"),
        "khl_game_id": event.get("khl_id") or event.get("match_id"),
        "season_end_year": season,
        "stage": stage,
        "start_at_utc": iso_from_epoch(event.get("start_at"), 1000),
        "puck_drop_utc": iso_from_epoch(event.get("event_start_at"), 1000),
        "game_state": event.get("game_state_key"),
        "home_team": home.get("name"),
        "home_team_id": home.get("khl_id"),
        "away_team": away.get("name"),
        "away_team_id": away.get("khl_id"),
        "score": event.get("score") or event.get("sscore"),
        "period_1": event.get("scores_first_period"),
        "period_2": event.get("scores_second_period"),
        "period_3": event.get("scores_third_period"),
        "overtime": event.get("scores_overtime"),
        "shootout": event.get("scores_bullitt"),
        "game_url": event.get("outer_url"),
    }


def collect(args: argparse.Namespace) -> int:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
    output: Path = args.out
    schedule_rows: list[dict[str, Any]] = []
    seen: set[int] = set()
    page = 1

    while True:
        payload = clean_payload(get_json(session, "events_v2.json", {
            "season": args.season,
            "stage": args.stage,
            "page": page,
            "locale": args.locale,
        }))
        if not isinstance(payload, list) or not payload:
            break
        found_new = False
        for row in payload:
            event = event_of(row)
            event_id = event.get("id")
            if event_id is None or event_id in seen:
                continue
            seen.add(event_id)
            found_new = True
            if args.played_only and event.get("game_state_key") != "finished":
                continue
            schedule_rows.append(event)
            if args.limit and len(schedule_rows) >= args.limit:
                break
        if args.limit and len(schedule_rows) >= args.limit:
            break
        if not found_new:
            raise RuntimeError(f"Die KHL-API lieferte auf Seite {page} keine neuen Spiele.")
        page += 1
        if args.delay:
            time.sleep(args.delay)

    saveable = [flatten_event(event, args.season, args.stage) for event in schedule_rows]
    write_csv(output / "schedule.csv", saveable)
    write_json(output / "schedule_raw.json", schedule_rows)

    for index, event in enumerate(schedule_rows, start=1):
        event_id = event["id"]
        game_id = event.get("khl_id") or event.get("match_id") or event_id
        try:
            detail = clean_payload(get_json(session, "event_v2.json", {"id": event_id, "locale": args.locale}))
        except (requests.RequestException, ValueError) as error:
            detail = {"fetch_error": str(error)}
        write_json(output / "games" / f"{game_id}.json", {
            "schedule_event": event,
            "match_detail": detail,
        })
        print(f"{index}/{len(schedule_rows)} — {game_id} — {event.get('name', '')}")
        if args.delay:
            time.sleep(args.delay)

    print(f"Fertig: {len(schedule_rows)} KHL-Spiele ({args.season}, {args.stage}) in {output}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="KHL-Spielpläne und Matchstats aus der öffentlichen Webcaster-API laden")
    parser.add_argument("--season", type=int, default=2027, help="Saison-Endjahr, z.B. 2027 für 2026/27")
    parser.add_argument("--stage", choices=["regular", "playoff"], default="regular")
    parser.add_argument("--locale", choices=["en", "ru"], default="en")
    parser.add_argument("--out", type=Path, default=Path("data/khl"), help="Ausgabeordner")
    parser.add_argument("--limit", type=int, help="Höchstens so viele Spiele laden")
    parser.add_argument("--played-only", action="store_true", help="Nur beendete Spiele speichern")
    parser.add_argument("--delay", type=float, default=1.0, help="Pause zwischen Abrufen in Sekunden")
    args = parser.parse_args()
    if args.season < 2000:
        parser.error("--season muss ein Saison-Endjahr sein, z.B. 2027.")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit muss mindestens 1 sein.")
    if args.delay < 0:
        parser.error("--delay darf nicht negativ sein.")
    try:
        return collect(args)
    except (requests.RequestException, RuntimeError, ValueError) as error:
        print(f"Fehler beim Abruf: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

