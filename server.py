#!/usr/bin/env python3
"""
Daily Watchout v0.8.9
Dependency-free local backend + static web server.

Run:
  python3 server.py

Open:
  http://localhost:3000
"""

from __future__ import annotations

import json
import hashlib
import mimetypes
import os
import sqlite3
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from email.utils import parsedate_to_datetime
from html import unescape

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
PORT = int(os.environ.get("DAILY_WATCHOUT_PORT", "3000"))
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")
AI_CACHE_DIR = ROOT / ".cache"
AI_CACHE_DIR.mkdir(exist_ok=True)

FLIGHTY_DB = Path(os.environ.get(
    "FLIGHTY_DB",
    str(Path.home() / "Library/Containers/com.flightyapp.flighty/Data/Documents/MainFlightyDatabase.db")
))

LAT = 37.4852
LON = -122.2364
TIMEZONE = "America/Los_Angeles"


def read_json(name: str) -> dict:
    with open(DATA / name, "r", encoding="utf-8") as f:
        return json.load(f)


def fetch_json(url: str, timeout: float = 8.0) -> dict:
    req = Request(url, headers={"User-Agent": "DailyWatchout/0.8.9"})
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fahrenheit(celsius: float) -> int:
    return round((celsius * 9 / 5) + 32)


def weather_icon(code: int) -> str:
    hour = datetime.now().hour
    is_night = hour < 6 or hour >= 19
    if code == 0:
        return "🌙" if is_night else "☀️"
    if code in (1, 2):
        return "🌙" if is_night else "🌤️"
    if code == 3:
        return "☁️"
    if code in (45, 48):
        return "🌫️"
    if code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82):
        return "🌧️"
    if code in (71, 73, 75, 77, 85, 86):
        return "🌨️"
    if code in (95, 96, 99):
        return "⛈️"
    return "☁️"


def weather_note(temp_f: int, rain_max: int) -> str:
    rain = "Rain is possible." if rain_max >= 40 else "Small rain chance." if rain_max >= 20 else "No meaningful rain expected."
    clothes = "Shorts are fine." if temp_f >= 70 else "Light layer early, comfortable later." if temp_f >= 62 else "Bring a layer."
    return f"{rain} {clothes}"


def api_weather() -> dict:
    try:
        url = (
            "https://api.open-meteo.com/v1/forecast"
            f"?latitude={LAT}&longitude={LON}"
            "&current=temperature_2m,weather_code"
            "&hourly=temperature_2m,weather_code"
            "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max"
            "&forecast_days=1"
            f"&timezone={TIMEZONE}"
        )
        data = fetch_json(url)
        now = datetime.now()
        temp_f = fahrenheit(data["current"]["temperature_2m"])
        high_f = fahrenheit(data["daily"]["temperature_2m_max"][0])
        low_f = fahrenheit(data["daily"]["temperature_2m_min"][0])
        rain_max = int(data["daily"].get("precipitation_probability_max", [0])[0] or 0)

        hourly_times = data.get("hourly", {}).get("time", [])
        hourly_temps = data.get("hourly", {}).get("temperature_2m", [])
        timeline = []
        wanted_hours = []
        for h in [now.hour, 10, 13, 16, 20]:
            if h not in wanted_hours:
                wanted_hours.append(h)
        for h in wanted_hours[:5]:
            label_dt = now.replace(hour=h, minute=0, second=0, microsecond=0)
            if label_dt < now.replace(minute=0, second=0, microsecond=0):
                continue
            iso_hour = label_dt.strftime("%Y-%m-%dT%H:00")
            if iso_hour in hourly_times:
                idx = hourly_times.index(iso_hour)
                timeline.append({
                    "time": label_dt.strftime("%-I %p").replace("AM", "a").replace("PM", "p"),
                    "temp": f"{fahrenheit(hourly_temps[idx])}°",
                    "icon": weather_icon(int(data.get("hourly", {}).get("weather_code", [data["current"]["weather_code"]])[idx])),
                })
        if len(timeline) < 3:
            for i, t in enumerate(hourly_times[:5]):
                dt = datetime.fromisoformat(t)
                timeline.append({"time": dt.strftime("%-I %p").replace("AM","a").replace("PM","p"), "temp": f"{fahrenheit(hourly_temps[i])}°", "icon": weather_icon(int(data.get("hourly", {}).get("weather_code", [data["current"]["weather_code"]])[i]))})

        return {
            "freshness": {"state": "fresh", "label": "Live"},
            "location": "Redwood City",
            "temperature": f"{temp_f}°",
            "icon": weather_icon(int(data["current"]["weather_code"])),
            "note": weather_note(temp_f, rain_max),
            "detail": f"High {high_f}° / low {low_f}. Warmest part of the day is likely mid-to-late afternoon.",
            "timeline": timeline[:5],
        }
    except Exception as exc:
        fallback = read_json("weather.json")
        fallback["freshness"] = {"state": "stale", "label": "Stale"}
        fallback["detail"] = f"Weather using saved data. {type(exc).__name__}"
        fallback["timeline"] = []
        return fallback


FLAGS = {
    "Netherlands": "🇳🇱", "Sweden": "🇸🇪", "Germany": "🇩🇪", "Ivory Coast": "🇨🇮",
    "Côte d’Ivoire": "🇨🇮", "Ecuador": "🇪🇨", "Curacao": "🇨🇼", "Curaçao": "🇨🇼",
    "Tunisia": "🇹🇳", "Japan": "🇯🇵", "Spain": "🇪🇸", "Saudi Arabia": "🇸🇦",
    "Belgium": "🇧🇪", "Iran": "🇮🇷", "Uruguay": "🇺🇾", "Cape Verde": "🇨🇻",
    "New Zealand": "🇳🇿", "Egypt": "🇪🇬", "USA": "🇺🇸", "United States": "🇺🇸",
    "Mexico": "🇲🇽", "Canada": "🇨🇦", "Brazil": "🇧🇷", "Argentina": "🇦🇷",
    "France": "🇫🇷", "England": "🏴", "Portugal": "🇵🇹", "Colombia": "🇨🇴",
    "Switzerland": "🇨🇭", "Scotland": "🏴", "Morocco": "🇲🇦",
}


def espn_dates_for_pacific_today() -> list[str]:
    # ESPN's soccer feed groups some late Pacific games under the next Eastern/UTC date.
    # Fetch today + tomorrow, then filter by America/Los_Angeles local calendar date.
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    return [
        today.strftime("%Y%m%d"),
        (today + timedelta(days=1)).strftime("%Y%m%d"),
    ]


def event_status(comp: dict) -> str:
    state = (((comp.get("status") or {}).get("type") or {}).get("state"))
    if state == "in":
        return "live"
    if state == "post":
        return "final"
    return "scheduled"


def event_dt_pacific(date_str: str):
    try:
        return datetime.fromisoformat(date_str.replace("Z", "+00:00")).astimezone(ZoneInfo("America/Los_Angeles"))
    except Exception:
        return None


def kickoff_time(date_str: str) -> str:
    dt = event_dt_pacific(date_str)
    if not dt:
        return ""
    return dt.strftime("%-I:%M%p").lower().replace("m", "")


def api_worldcup() -> dict:
    if datetime.now(ZoneInfo("America/Los_Angeles")).date() > datetime(2026, 7, 26).date():
        return {
            "freshness": {"state": "stale", "label": "Done"},
            "matches": [],
            "hidden": True,
            "note": "World Cup finished more than a week ago.",
        }
    try:
        pacific_today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
        raw_events = []

        for date_key in espn_dates_for_pacific_today():
            url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/scoreboard?dates={date_key}"
            data = fetch_json(url)
            raw_events.extend(data.get("events", []))

        seen_ids = set()
        matches = []
        for event in raw_events:
            event_id = event.get("id")
            if event_id in seen_ids:
                continue
            seen_ids.add(event_id)

            event_dt = event_dt_pacific(event.get("date", ""))
            if not event_dt or event_dt.date() != pacific_today:
                continue

            comp = (event.get("competitions") or [{}])[0]
            competitors = comp.get("competitors") or []
            if len(competitors) < 2:
                continue

            home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
            away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])
            home_name = (home.get("team") or {}).get("shortDisplayName") or (home.get("team") or {}).get("displayName") or "Home"
            away_name = (away.get("team") or {}).get("shortDisplayName") or (away.get("team") or {}).get("displayName") or "Away"
            status = event_status(comp)
            score = "" if status == "scheduled" else f"{home.get('score', '')}–{away.get('score', '')}"

            matches.append({
                "home": home_name,
                "homeFlag": FLAGS.get(home_name, ""),
                "away": away_name,
                "awayFlag": FLAGS.get(away_name, ""),
                "status": status,
                "score": score,
                "time": kickoff_time(event.get("date", "")),
                "clock": ((comp.get("status") or {}).get("displayClock") or ((comp.get("status") or {}).get("type") or {}).get("shortDetail") or ""),
                "sortTime": event_dt.isoformat(),
            })

        matches.sort(key=lambda m: m.get("sortTime", ""))

        for m in matches:
            m.pop("sortTime", None)

        return {
            "freshness": {"state": "fresh", "label": "Live"},
            "matches": matches[:8],
            "note": "Pacific-day World Cup slate from ESPN; fetches today + tomorrow to catch late matches.",
        }
    except Exception as exc:
        fallback = read_json("worldcup.json")
        fallback["freshness"] = {"state": "stale", "label": "Stale"}
        fallback["note"] = f"World Cup schedule is temporarily using saved data. {type(exc).__name__}"
        return fallback


def time_to_minutes(t: str) -> int:
    hh, mm = [int(x) for x in t.split(":")]
    return hh * 60 + mm


def api_caltrain() -> dict:
    data = read_json("caltrain.json")
    now = datetime.now()
    day_type = "weekend" if now.weekday() >= 5 else "weekday"
    now_minutes = now.hour * 60 + now.minute
    schedules = data.get("schedules", {}).get(day_type, {})

    def time_to_minutes(t: str) -> int:
        hh, mm = [int(x) for x in t.split(":")]
        return hh * 60 + mm

    def fmt_train_time(t: str, tomorrow: bool = False) -> str:
        hh, mm = [int(x) for x in t.split(":")]
        suffix = "AM" if hh < 12 else "PM"
        hour = hh % 12 or 12
        label = f"{hour}:{mm:02d} {suffix}"
        return f"{label} tomorrow" if tomorrow else label

    def next_departures(schedule: list[str]) -> list[str]:
        today = [(t, False) for t in schedule if time_to_minutes(t) >= now_minutes - 2]
        tomorrow = [(t, True) for t in schedule]
        return [fmt_train_time(t, is_tomorrow) for t, is_tomorrow in (today + tomorrow)[:4]]

    return {
        "freshness": data.get("freshness", {"state": "local", "label": "Schedule"}),
        "route": data.get("route", "Redwood City"),
        "northbound": next_departures(schedules.get("northbound", [])),
        "southbound": next_departures(schedules.get("southbound", [])),
        "detail": f"{day_type.title()} published schedule. Not live-tracking minor delays.",
        "alert": data.get("specialEventNote", ""),
    }


def api_market() -> dict:
    today = datetime.now().date()
    open_markets = []
    for m in PENINSULA_MARKETS:
        if today.weekday() in m.get("days", []):
            open_markets.append({
                "name": m["name"],
                "city": m["city"],
                "hours": m["hours"],
                "status": "open",
            })
    return {
        "freshness": {"state": "ops", "label": "Local"},
        "hidden": len(open_markets) == 0,
        "markets": open_markets,
        "items": open_markets,
        "detail": "" if open_markets else "No regular Peninsula markets tracked for today.",
    }


def decorate_golfer(name: str) -> tuple[str, bool, bool]:
    clean = (name or "").strip()
    highlight = any(pin.lower() in clean.lower() for pin in PINNED_GOLFERS)
    dislike = "dechambeau" in clean.lower() or "bryson" in clean.lower()
    display = f"**{clean}**" if "tiger woods" in clean.lower() else clean
    return display, highlight, dislike



def format_to_par(value) -> str:
    if value is None or value == "":
        return ""
    s = str(value).strip()
    if s.upper() in ("E", "EVEN"):
        return "E"
    try:
        n = int(float(s))
        if n == 0:
            return "E"
        return f"+{n}" if n > 0 else str(n)
    except Exception:
        return s

def infer_to_par_from_total(total, tournament: str, stats: dict) -> str:
    try:
        total_int = int(float(str(total).strip()))
    except Exception:
        return str(total or "")
    if total_int < 50:
        return format_to_par(total_int)

    # Prefer explicit completed round stats if present.
    completed_rounds = 0
    for key in ("R1", "R2", "R3", "R4", "1", "2", "3", "4"):
        val = stats.get(key)
        if val not in (None, "", "-"):
            try:
                int(float(str(val).replace("+","")))
                completed_rounds += 1
            except Exception:
                pass

    if completed_rounds == 0:
        # Heuristic: totals around 200 are through three rounds; around 270 through four.
        completed_rounds = 3 if total_int < 245 else 4

    name = (tournament or "").lower()
    if "u.s. open" in name or "us open" in name:
        course_par = 70
    elif "masters" in name:
        course_par = 72
    else:
        course_par = 72

    return format_to_par(total_int - (course_par * completed_rounds))

def fmt_pt_time(iso_str: str | None) -> str:
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00")).astimezone(ZoneInfo("America/Los_Angeles"))
        return dt.strftime("%-I:%M %p")
    except Exception:
        return ""

def stat_value(stats: list[dict], name: str = None, abbreviation: str = None) -> str:
    for s in stats or []:
        if name and s.get("name") == name:
            return s.get("displayValue") or str(s.get("value", ""))
        if abbreviation and s.get("abbreviation") == abbreviation:
            return s.get("displayValue") or str(s.get("value", ""))
    return ""

def api_golf() -> dict:
    try:
        header = fetch_json("https://site.web.api.espn.com/apis/v2/scoreboard/header?sport=golf&league=pga&region=us&lang=en&contentorigin=espn")
        event = (((header.get("sports") or [{}])[0].get("leagues") or [{}])[0].get("events") or [{}])[0]
        event_id = event.get("id")
        tournament = event.get("name") or event.get("shortName") or "Golf"
        if not event_id:
            raise LookupError("No ESPN golf event")

        is_major = any(w in tournament.lower() for w in ["masters", "u.s. open", "us open", "pga championship", "open championship", "the open"])
        location = event.get("location") or ""
        summary = event.get("summary") or ""
        broadcast = event.get("broadcast") or ""

        leaders = []
        for c in (event.get("competitors") or []):
            name = c.get("displayName") or c.get("name") or ""
            if not name:
                continue
            display, highlight, dislike = decorate_golfer(name)
            status = c.get("status") or {}
            score = c.get("score") or ""
            today = status.get("todayDetail") or status.get("detail") or ""
            status_detail = today or status.get("displayValue") or ""
            if not status_detail and status.get("teeTime"):
                status_detail = fmt_pt_time(status.get("teeTime"))
            leaders.append({
                "position": str(c.get("place") or c.get("order") or ""),
                "name": name,
                "displayName": display,
                "score": score,
                "statusDetail": status_detail,
                "highlight": highlight,
                "dislike": dislike,
                "teeTime": fmt_pt_time(status.get("teeTime")),
            })

        # fallback to leaderboard endpoint if competitors are empty
        if not leaders:
            raw = fetch_json(f"https://site.web.api.espn.com/apis/site/v2/sports/golf/pga/leaderboard/players?region=us&lang=en&event={event_id}").get("leaderboard", [])
            for row in raw:
                name = row.get("displayName") or row.get("name") or (row.get("athlete") or {}).get("displayName") or ""
                if not name:
                    continue
                display, highlight, dislike = decorate_golfer(name)
                stats = row.get("stats") or []
                score = stat_value(stats, name="scoreToPar") or stat_value(stats, abbreviation="TO PAR") or ""
                leaders.append({
                    "position": str(row.get("rank") or ""),
                    "name": name,
                    "displayName": display,
                    "score": score,
                    "statusDetail": "",
                    "highlight": highlight,
                    "dislike": dislike,
                })

        shown = leaders[:5]
        for p in [x for x in leaders if x.get("highlight") or x.get("dislike")]:
            if len(shown) >= 8:
                break
            if all(e["name"] != p["name"] for e in shown):
                shown.append(p)

        note = "Live ESPN leaderboard."
        if shown:
            lead = shown[0]
            chasers = shown[1:4]
            if chasers:
                note = f"{lead['name']} leads at {lead['score']}. Closest chase group: " + ", ".join([f"{p['name']} {p['score']}" for p in chasers]) + "."
            else:
                note = f"{lead['name']} leads at {lead['score']}."

        try:
            ai = openai_json(
                "Write a short golf tournament blurb in a Defector-ish voice: smart, funny, conversational, not corporate. Use only supplied leaderboard facts. 1-3 sentences.",
                {"tournament": tournament, "is_major": is_major, "leaders": shown, "location": location, "summary": summary},
                {"note": "string"},
                900,
            )
            if ai and ai.get("note"):
                note = ai["note"]
        except Exception:
            pass

        return {
            "freshness": {"state": "fresh", "label": "Live"},
            "tournament": tournament,
            "badge": "Major" if is_major else "PGA",
            "isMajor": is_major,
            "subhead": f"{summary} · {location}" if location else summary or "Leaderboard",
            "broadcast": broadcast,
            "leaders": shown,
            "note": note,
        }
    except Exception as exc:
        fallback = read_json("golf.json")
        fallback["freshness"] = {"state": "stale", "label": "Stale"}
        fallback["note"] = f"Golf using saved data. {type(exc).__name__}"
        return fallback



def api_debug_golf() -> dict:
    try:
        header = fetch_json("https://site.web.api.espn.com/apis/v2/scoreboard/header?sport=golf&league=pga&region=us&lang=en&contentorigin=espn")
        event = (((header.get("sports") or [{}])[0].get("leagues") or [{}])[0].get("events") or [{}])[0]
        event_id = event.get("id")
        data = fetch_json(f"https://site.web.api.espn.com/apis/site/v2/sports/golf/pga/leaderboard/players?region=us&lang=en&event={event_id}")
        rows = data.get("leaderboard", [])[:3]
        simplified = []
        for row in rows:
            simplified.append({
                "name": row.get("displayName") or row.get("name"),
                "rank": row.get("rank"),
                "score": row.get("score"),
                "stats": row.get("stats"),
                "keys": list(row.keys()),
            })
        return {"event": event, "rows": simplified}
    except Exception as exc:
        return {"error": type(exc).__name__, "message": str(exc)}


ON_THIS_DAY = {
    "06-21": [{"title": "1964 — Jim Bunning throws a perfect game", "detail": "A Father’s Day perfect game for the Phillies against the Mets. Not Bay Area, but too good for Father’s Day baseball."}],
    "06-22": [{"title": "1941 — Operation Barbarossa begins", "detail": "Germany invaded the Soviet Union, opening the largest land invasion in history."}],
    "06-23": [{"title": "1972 — Title IX is signed into law", "detail": "A landmark U.S. civil-rights law reshaped education and sports access."}],
}

def api_history() -> dict:
    now = datetime.now()
    key = now.strftime("%m-%d")
    item = (ON_THIS_DAY.get(key) or [{"title": "On this day", "detail": "History card is ready; add more curated Bay Area, sports, science, and culture entries over time."}])[0]
    try:
        ai = openai_json(
            "Create one concise 'On This Day' item for a morning dashboard. Prefer history, science, culture, or Bay Area sports. Avoid Seahawks, Cowboys, and Knights filler. Use supplied date and fallback if needed.",
            {"date": now.strftime("%B %-d"), "fallback": item},
            {"title": "string", "detail": "string"},
            86400,
        )
        if ai and ai.get("title"):
            item = ai
            return {"freshness": {"state": "fresh", "label": "AI"}, **item}
    except Exception:
        pass
    return {"freshness": {"state": "ops", "label": "Daily"}, **item}

def api_static(name: str) -> dict:
    return read_json(f"{name}.json")




def api_flights() -> dict:
    try:
        if "FLIGHTY_DB" in globals() and FLIGHTY_DB.exists():
            import sqlite3
            conn = sqlite3.connect(str(FLIGHTY_DB))
            conn.row_factory = sqlite3.Row
            now_ts = int(datetime.now().timestamp())
            row = conn.execute("""
                SELECT
                  al.iata AS airlineCode,
                  al.name AS airlineName,
                  f.number AS flightNumber,
                  dep.iata AS departureCode,
                  arr.iata AS arrivalCode,
                  f.arrivalGate,
                  f.arrivalScheduleGateEstimated AS arrEstimated,
                  f.arrivalScheduleGateOriginal AS arrScheduled,
                  f.equipmentModelName,
                  f.isCancelled
                FROM Flight f
                JOIN UserFlight uf ON uf.flightId = f.id
                LEFT JOIN Airline al ON al.id = f.airlineId
                LEFT JOIN Airport dep ON dep.id = f.departureAirportId
                LEFT JOIN Airport arr ON arr.id = f.actualArrivalAirportId
                WHERE uf.deleted IS NULL
                  AND f.deleted IS NULL
                  AND COALESCE(f.arrivalScheduleGateEstimated, f.arrivalScheduleGateOriginal, f.lastKnownArrivalDate) > ?
                ORDER BY COALESCE(f.arrivalScheduleGateEstimated, f.arrivalScheduleGateOriginal, f.lastKnownArrivalDate) ASC
                LIMIT 1;
            """, (now_ts - 7200,)).fetchone()
            conn.close()
            if row:
                def fmt(ts):
                    try:
                        return datetime.fromtimestamp(int(ts)).strftime("%-I:%M %p")
                    except Exception:
                        return ""
                flight_no = f"{row['airlineCode'] or ''}{row['flightNumber'] or ''}".strip()
                route = f"{row['departureCode']} → {row['arrivalCode']}"
                arr = fmt(row["arrEstimated"] or row["arrScheduled"])
                gate = f" · Gate {row['arrivalGate']}" if row["arrivalGate"] else ""
                return {
                    "freshness": {"state": "fresh", "label": "Flight"},
                    "flight": flight_no,
                    "route": route,
                    "times": f"Arrives {arr}{gate}" if arr else "",
                    "detail": "cancelled" if row["isCancelled"] else "tracking normally",
                    "equipmentModelName": row["equipmentModelName"],
                }
    except Exception:
        pass

    return {
        "freshness": {"state": "ops", "label": "Clear"},
        "flight": "",
        "hidden": False,
        "empty": True,
        "title": "No upcoming flights",
        "detail": "Let’s fly somewhere.",
    }


def daypart_label(now=None) -> str:
    now = now or datetime.now()
    h = now.hour
    if h < 5:
        return "Still up?"
    if h < 12:
        return "Good morning."
    if h < 17:
        return "Good afternoon."
    if h < 21:
        return "Good evening."
    return "Tonight."

def scrub_user_copy(text: str) -> str:
    if not text:
        return ""
    out = text
    replacements = {
        "Weather using saved data.": "",
        "Weather using saved data": "",
        "Flighty lookup unavailable": "",
        "flighty lookup unavailable": "",
        "fallback": "",
        "loaded": "",
        "unavailable": "",
    }
    for k, v in replacements.items():
        out = out.replace(k, v)
    out = " ".join(out.split())
    return out.strip(" .;") + ("." if out.strip(" .;") else "")

def useful_weather_sentence(weather: dict) -> str:
    if not isinstance(weather, dict):
        return ""
    temp = weather.get("temperature") or ""
    detail = weather.get("detail") or ""
    note = scrub_user_copy(weather.get("note") or "")
    # Never expose fallback/stale wording.
    if note and not any(w in note.lower() for w in BAD_OUTLOOK_WORDS):
        return note
    if temp:
        return f"Weather is around {temp}; check the temperature curve before heading out."
    if detail and not any(w in detail.lower() for w in BAD_OUTLOOK_WORDS):
        return scrub_user_copy(detail)
    return ""

def flight_is_stale(flight: dict) -> bool:
    if not isinstance(flight, dict):
        return True
    text = " ".join(str(flight.get(k, "")) for k in ["detail", "times", "status", "route"]).lower()
    if "landed" in text or "arrived" in text:
        return True
    # If this is yesterday's AS236 fallback/static copy, don't mention it.
    if "flighty lookup unavailable" in text or "unavailable" in text:
        return True
    return False

def useful_flight_sentence(flight: dict) -> str:
    if not isinstance(flight, dict) or not flight.get("flight") or flight_is_stale(flight):
        return ""
    flight_no = flight.get("flight")
    route = flight.get("route", "")
    times = flight.get("times", "")
    detail = flight.get("detail", "tracking normally")
    if "arrives" in times.lower():
        arrival_part = times
        # After departure, arrival matters more than departure; keep whole line only if concise.
        if " · " in arrival_part:
            chunks = [c for c in arrival_part.split(" · ") if "arriv" in c.lower() or "gate" in c.lower()]
            if chunks:
                arrival_part = " · ".join(chunks)
        return f"{flight_no} {route}: {detail}; {arrival_part.lower()}."
    return f"{flight_no} {route}: {detail}."

def useful_golf_sentence(golf: dict) -> str:
    if not isinstance(golf, dict):
        return ""
    tournament = golf.get("tournament") or "Golf"
    leaders = golf.get("leaders") or []
    subhead = (golf.get("subhead") or "").lower()
    freshness = (golf.get("freshness") or {}).get("label", "").lower()
    if not leaders:
        return ""
    top = leaders[0]
    name = top.get("name") or top.get("displayName") or "the winner"
    score = top.get("score") or ""
    status = " ".join([subhead, str(top.get("statusDetail","")).lower(), freshness])
    if "complete" in status or "final" in status or "winner" in status or "wrapped" in status:
        return f"{name} won the {tournament} at {score}." if score else f"{name} won the {tournament}."
    if "round" in status or "thru" in status or "in progress" in status or (golf.get("freshness") or {}).get("state") == "fresh":
        return f"{tournament}: {name} leads at {score}." if score else f"{tournament} is live."
    return f"{tournament}: {name} is on top at {score}." if score else ""



# --- v0.8.9 usefulness helpers ---
def safe_temp(value):
    if value in (None, "", "--", "--*", "None"):
        return ""
    s = str(value).replace("*", "°").strip()
    if s in ("--°", "--"):
        return ""
    return s

def human_opening(now=None, facts=None):
    now = now or datetime.now()
    facts = facts or {}
    weekday = now.strftime("%A")
    hour = now.hour
    if weekday == "Friday":
        base = "Happy Friday. We made it."
    elif weekday == "Tuesday":
        base = "Taco Tuesday."
    elif weekday == "Sunday":
        base = "Slow Sunday."
    elif hour < 5:
        base = "Still up?"
    elif hour < 12:
        base = "Good morning."
    elif hour < 17:
        base = "Good afternoon."
    elif hour < 21:
        base = "Good evening."
    else:
        base = "Tonight."
    try:
        if weekday == "Tuesday" and (facts.get("worldcup") or {}).get("matches"):
            base = "Taco Tuesday with World Cup on the menu."
    except Exception:
        pass
    return base

def clean_sentence(text):
    if not text:
        return ""
    s = str(text)
    banned = ["fallback", "loaded", "unavailable", "connected", "module", "api", "endpoint", "stub", "debug", "flighty lookup"]
    if any(b in s.lower() for b in banned):
        return ""
    s = " ".join(s.replace("--*", "").replace("--°", "").replace(": --", "").split()).strip(" .;")
    return s + "." if s else ""

def is_valid_weather(weather):
    if not isinstance(weather, dict):
        return False
    joined = " ".join(str(weather.get(k, "")) for k in ["temperature", "note", "detail"]).lower()
    if "--" in joined or "fallback" in joined or "stale" in joined:
        return False
    return bool(safe_temp(weather.get("temperature")) or weather.get("note") or weather.get("detail"))

PENINSULA_MARKETS = [
    {"name": "Palo Alto Farmers Market", "city": "Palo Alto", "days": [6], "hours": "8 AM–12 PM"},
    {"name": "California Avenue Farmers Market", "city": "Palo Alto", "days": [0], "hours": "9 AM–1 PM"},
    {"name": "Mountain View Farmers Market", "city": "Mountain View", "days": [6], "hours": "9 AM–1 PM"},
    {"name": "College of San Mateo Farmers Market", "city": "San Mateo", "days": [6], "hours": "9 AM–1 PM"},
    {"name": "Sunnyvale Farmers Market", "city": "Sunnyvale", "days": [5], "hours": "9 AM–1 PM"},
    {"name": "Redwood City Kiwanis Farmers Market", "city": "Redwood City", "days": [5], "hours": "8 AM–1 PM"},
    {"name": "Burlingame Fresh Market", "city": "Burlingame", "days": [6], "hours": "9 AM–1:30 PM"},
    {"name": "Menlo Park Farmers Market", "city": "Menlo Park", "days": [6], "hours": "9 AM–1 PM"},
    {"name": "San Carlos Farmers Market", "city": "San Carlos", "days": [6], "hours": "9 AM–1 PM"},
]

SPANISH_ROTATION = [
    {"phrase": "¿Qué onda? ¿Todo bien?", "meaning": "What’s up? Everything good?", "example": "¿Qué onda? ¿Todo bien con la mesa?", "note": "Casual, friendly opener."},
    {"phrase": "La neta, está bien chido.", "meaning": "Honestly, it’s really cool.", "example": "La neta, este lugar está bien chido.", "note": "La neta = honestly / for real."},
    {"phrase": "¿Me das otra chela?", "meaning": "Can I get another beer?", "example": "Cuando puedas, ¿me das otra chela?", "note": "Chela = beer, casual Mexican Spanish."},
    {"phrase": "No manches, qué rico.", "meaning": "Damn, that’s delicious.", "example": "No manches, qué rico está este taco.", "note": "Very casual; use in relaxed settings."},
    {"phrase": "Me late este lugar.", "meaning": "I’m into this place.", "example": "Me late este lugar para cenar.", "note": "Me late = I like it / it works for me."},
    {"phrase": "Ando bien cansado.", "meaning": "I’m really tired.", "example": "Ando bien cansado, pero sí me echo un trago.", "note": "Ando = I’m feeling / I’m going around as."},
    {"phrase": "¿Qué recomiendas?", "meaning": "What do you recommend?", "example": "Es mi primera vez aquí, ¿qué recomiendas?", "note": "Useful everywhere."},
]

def sports_line(golf):
    if not isinstance(golf, dict):
        return ""
    leaders = golf.get("leaders") or []
    if not leaders:
        return ""
    tournament = golf.get("tournament") or "Golf"
    top = leaders[0]
    name = top.get("name") or top.get("displayName") or "the leader"
    score = top.get("score") or ""
    status = " ".join(str(x).lower() for x in [golf.get("note",""), golf.get("subhead",""), top.get("statusDetail","")])
    if any(w in status for w in ["won", "complete", "final", "wrapped"]):
        return f"{name} won the {tournament} at {score}." if score else f"{name} won the {tournament}."
    return f"{tournament}: {name} leads at {score}." if score else f"{tournament} is live."
# --- end v0.8.9 helpers ---


def api_summary() -> dict:
    def call(name):
        try:
            fn = globals().get(name)
            return fn() if callable(fn) else None
        except Exception:
            return None

    facts = {
        "weather": call("api_weather"),
        "market": call("api_market"),
        "flights": call("api_flights"),
        "golf": call("api_golf"),
        "worldcup": call("api_worldcup"),
        "house": call("api_house"),
        "local": call("api_local"),
    }

    pieces = [human_opening(facts=facts)]
    tags = []

    weather = facts["weather"]
    if is_valid_weather(weather):
        sentence = clean_sentence(weather.get("note") or weather.get("detail") or "")
        temp = safe_temp(weather.get("temperature"))
        if sentence:
            pieces.append(sentence)
        elif temp:
            pieces.append(f"It’s around {temp}; check the temp curve before heading out.")
        tags.append("Weather")

    house = facts["house"]
    if isinstance(house, dict) and not house.get("hidden"):
        items = house.get("items") or []
        if items:
            line = clean_sentence(items[0].get("detail") or items[0].get("title") or "")
            if line:
                pieces.append(line)
                tags.append("House")

    flights = facts["flights"]
    if isinstance(flights, dict) and not flights.get("hidden") and flights.get("flight"):
        route = flights.get("route", "")
        detail = flights.get("detail", "tracking normally")
        times = flights.get("times", "")
        arrival = ""
        if "Arrives" in times:
            arrival = " · ".join([p for p in times.split(" · ") if "arriv" in p.lower()])
        line = clean_sentence(f"{flights.get('flight')} {route}: {detail}. {arrival}")
        if line:
            pieces.append(line)
            tags.append("Flights")

    gline = clean_sentence(sports_line(facts["golf"]))
    if gline:
        pieces.append(gline)
        tags.append("Golf")

    local = facts["local"]
    if isinstance(local, dict) and not local.get("hidden"):
        title = local.get("title") or ""
        detail = local.get("detail") or ""
        if title and title not in ("Local Picks", "Art, wine, festivals"):
            line = clean_sentence(f"{title}: {detail}")
            if line:
                pieces.append(line)
                tags.append("Local")

    clean = [p for p in pieces if p and not any(b in p.lower() for b in ["fallback", "unavailable", "loaded", "api", "module", "--"])]
    return {
        "freshness": {"state": "ops", "label": "Current"},
        "copy": " ".join(clean[:5]),
        "tags": (tags or ["Today"])[:4],
    }


def api_local() -> dict:
    now = datetime.now()
    items = []
    if now.date() == datetime(2026, 6, 21).date():
        items.append({
            "title": "San Carlos Art & Wine Festival",
            "detail": "Today · 10 AM–6 PM · Downtown San Carlos",
            "kind": "featured",
        })
    if items:
        return {
            "freshness": {"state": "local", "label": "Curated"},
            "title": items[0]["title"],
            "detail": items[0]["detail"],
            "items": items,
        }
    try:
        return api_static("local")
    except Exception:
        return {
            "freshness": {"state": "local", "label": "Clear"},
            "title": "Local Picks",
            "detail": "Nothing curated for today yet.",
            "items": [],
        }


def api_watchout() -> dict:
    try:
        return api_static("watchout")
    except Exception as exc:
        return {"freshness":{"state":"error","label":"Error"},"error":type(exc).__name__,"message":str(exc)}


def api_house() -> dict:
    try:
        return {"freshness":{"state":"ops","label":"Clear"},"hidden":True,"items":[],"detail":""}
    except Exception as exc:
        return {"freshness":{"state":"error","label":"Error"},"error":type(exc).__name__,"message":str(exc)}


def api_spanish() -> dict:
    today = datetime.now().date()
    phrase = SPANISH_ROTATION[today.toordinal() % len(SPANISH_ROTATION)]
    try:
        ai = openai_json(
            "Create one useful conversational Mexican Spanish phrase for a bar or restaurant context. Natural, a little raza, not textbook. Include phrase, meaning, example, and note. Do not repeat the supplied phrase exactly unless it is ideal.",
            {"date": today.isoformat(), "seed_phrase": phrase},
            {"phrase": "string", "meaning": "string", "example": "string", "note": "string"},
            86400,
        )
        if ai and ai.get("phrase"):
            return {"freshness": {"state": "fresh", "label": "AI"}, **ai}
    except Exception:
        pass
    return {"freshness": {"state": "ops", "label": "Daily"}, **phrase}


def fetch_feed_items(url: str, source: str, limit: int = 6) -> list[dict]:
    """Fetch RSS or Atom items. Never raises."""
    try:
        req = Request(url, headers={"User-Agent": "DailyWatchout/0.8.9"})
        with urlopen(req, timeout=8) as resp:
            raw = resp.read()
        root = ET.fromstring(raw)
        items = []

        # RSS
        for item in root.findall(".//item")[:limit]:
            title = unescape((item.findtext("title") or "").strip())
            link = (item.findtext("link") or "").strip()
            desc = unescape((item.findtext("description") or "").strip())
            pub = item.findtext("pubDate") or ""
            if title:
                items.append({
                    "title": title,
                    "source": source,
                    "url": link,
                    "description": desc,
                    "published": pub,
                })

        # Atom fallback
        if not items:
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for entry in root.findall(".//atom:entry", ns)[:limit]:
                title = unescape((entry.findtext("atom:title", default="", namespaces=ns) or "").strip())
                link_el = entry.find("atom:link", ns)
                link = link_el.get("href", "") if link_el is not None else ""
                desc = unescape((entry.findtext("atom:summary", default="", namespaces=ns) or "").strip())
                pub = entry.findtext("atom:updated", default="", namespaces=ns) or ""
                if title:
                    items.append({
                        "title": title,
                        "source": source,
                        "url": link,
                        "description": desc,
                        "published": pub,
                    })

        return items
    except Exception:
        return []


def brief_score(item: dict) -> int:
    text = f"{item.get('title','')} {item.get('description','')}".lower()
    current_terms = [
        "gaza", "palest", "israel", "lebanon", "iran", "ukraine", "russia",
        "strike", "war", "ceasefire", "bomb", "attack", "court", "climate",
        "labor", "union", "sanction", "refugee", "migrant", "election",
        "tariff", "economy", "inflation", "central bank", "nato", "un ",
        "china", "taiwan", "sudan", "haiti", "mexico", "california",
    ]
    editorial_terms = [
        "interview", "opinion", "essay", "review", "book", "song", "film",
        "podcast", "profile", "conversation", "explains", "q&a",
        "ask derek", "headlines for", "newsletter", "roundup"
    ]
    score = 0
    for term in current_terms:
        if term in text:
            score += 3
    for term in editorial_terms:
        if term in text:
            score -= 4
    source_bonus = {
        "Al Jazeera": 5,
        "Democracy Now": 5,
        "The Guardian": 3,
        "BBC World": 2,
        "Foreign Affairs": 1,
        "Current Affairs": 1,
    }.get(item.get("source"), 0)
    return score + source_bonus


def rewrite_brief_title(item: dict) -> str:
    # Deterministic, conservative: keep source wording but make vague feature headlines less dominant.
    title = item.get("title", "").strip()
    return title


def is_bad_brief_item(item: dict) -> bool:
    title = (item.get("title") or "").lower()
    bad = ["headlines for", "ask derek anything", "open thread", "podcast", "newsletter"]
    return any(b in title for b in bad)

def api_brief() -> dict:
    """
    Real World Brief endpoint:
    - fetches RSS/Atom feeds
    - enforces source diversity
    - prioritizes current events over essays/features
    - returns clickable URLs
    - never falls back to a fake/generated headline
    """
    feeds = [
        ("https://www.democracynow.org/democracynow.rss", "Democracy Now"),
        ("https://www.aljazeera.com/xml/rss/all.xml", "Al Jazeera"),
        ("https://feeds.bbci.co.uk/news/world/rss.xml", "BBC World"),
        ("https://www.theguardian.com/world/rss", "The Guardian"),
        ("https://www.foreignaffairs.com/rss.xml", "Foreign Affairs"),
        ("https://www.currentaffairs.org/feed", "Current Affairs"),
        ("https://fx.substack.com/feed", "fx Substack"),
    ]

    candidates = []
    seen_titles = set()
    feed_count = 0

    for url, source in feeds:
        items = fetch_feed_items(url, source, limit=8)
        if items:
            feed_count += 1
        for item in items:
            title_key = item.get("title", "").strip().lower()
            if not title_key or title_key in seen_titles:
                continue
            seen_titles.add(title_key)
            item["score"] = brief_score(item)
            candidates.append(item)

    if not candidates:
        return {
            "freshness": {"state": "stale", "label": "Feeds"},
            "hidden": False,
            "items": [{
                "title": "World Brief feeds unavailable right now.",
                "source": "Daily Watchout",
                "url": "",
                "kind": "current",
            }],
            "detail": "No generated news claims; try refresh later.",
        }

    # Current events: high-scoring, max one per source.
    ranked = sorted(candidates, key=lambda x: x.get("score", 0), reverse=True)
    selected = []
    used_sources = set()

    for item in ranked:
        if is_bad_brief_item(item):
            continue
        if item.get("score", 0) < 3:
            continue
        if item.get("source") in used_sources:
            continue
        selected.append({
            "title": rewrite_brief_title(item),
            "source": item.get("source", ""),
            "url": item.get("url", ""),
            "kind": "current",
        })
        used_sources.add(item.get("source"))
        if len(selected) >= 3:
            break

    # If we still have too few, fill with source-diverse top items.
    for item in ranked:
        if is_bad_brief_item(item):
            continue
        if len(selected) >= 3:
            break
        if item.get("source") in used_sources:
            continue
        selected.append({
            "title": rewrite_brief_title(item),
            "source": item.get("source", ""),
            "url": item.get("url", ""),
            "kind": "current",
        })
        used_sources.add(item.get("source"))

    # One "interesting read", but not from a source already used if possible.
    interesting = None
    for item in sorted([c for c in candidates if not is_bad_brief_item(c)], key=lambda x: x.get("score", 0)):
        if item.get("source") not in used_sources and item.get("url"):
            interesting = item
            break
    if interesting:
        selected.append({
            "title": interesting.get("title", ""),
            "source": interesting.get("source", ""),
            "url": interesting.get("url", ""),
            "kind": "featured",
        })

    return {
        "freshness": {"state": "fresh", "label": "Feeds"},
        "hidden": False,
        "items": selected[:4],
        "detail": f"Source-diverse world brief from {feed_count} active feeds.",
    }


def api_countdowns() -> dict:
    try:
        return {"freshness":{"state":"ops","label":"Clear"},"hidden":True,"items":[],"detail":""}
    except Exception as exc:
        return {"freshness":{"state":"error","label":"Error"},"error":type(exc).__name__,"message":str(exc)}

API_ROUTES = {
    "/api/summary": api_summary,
    "/api/weather": api_weather,
    "/api/worldcup": api_worldcup,
    "/api/caltrain": api_caltrain,
    "/api/golf": api_golf,
    "/api/market": api_market,
    "/api/flights": api_flights,
    "/api/local": api_local,
    "/api/watchout": lambda: api_static("watchout"),
    "/api/house": api_house,
    "/api/spanish": api_spanish,
    "/api/brief": api_brief,
    "/api/countdowns": api_countdowns,
    "/api/history": api_history,
    "/api/ai-status": lambda: {"enabled": bool(OPENAI_API_KEY), "model": OPENAI_MODEL},
    "/api/debug/golf": api_debug_golf,
    "/api/debug/new-cards": lambda: {
        "house": api_house(),
        "spanish": api_spanish(),
        "brief": api_brief(),
        "countdowns": api_countdowns(),
    },
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path in API_ROUTES:
            self.send_json(API_ROUTES[path]())
            return

        if path == "/":
            path = "/index.html"

        file_path = (ROOT / path.lstrip("/")).resolve()
        if not str(file_path).startswith(str(ROOT)) or not file_path.exists() or file_path.is_dir():
            self.send_error(404)
            return

        content_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(file_path.read_bytes())

    def send_json(self, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} - {fmt % args}")


def main():
    os.chdir(ROOT)
    print(f"Daily Watchout v0.8.9 serving http://localhost:{PORT}")
    print("Press Ctrl+C to stop.")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
