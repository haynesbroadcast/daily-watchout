# Daily Watchout v0.8.9

This is the first backend version.

## What changed

- Added `server.py`
- Frontend now calls `/api/...`
- Weather is fetched server-side from Open-Meteo
- World Cup is fetched server-side from ESPN scoreboard feed
- Caltrain is served through `/api/caltrain`
- Golf, markets, flights, local, and watchout are API endpoints backed by local JSON for now

## Run on macOS

```bash
cd ~/Downloads
unzip -o daily-watchout-v0.8.9.zip
cd daily-watchout-v0.8.9
python3 server.py
```

Open:

```text
http://localhost:3000
```

## Run on a different port

```bash
DAILY_WATCHOUT_PORT=3001 python3 server.py
```

Open:

```text
http://localhost:3001
```

## API endpoints

```text
/api/summary
/api/weather
/api/worldcup
/api/caltrain
/api/golf
/api/market
/api/flights
/api/local
/api/watchout
```

## Why this matters

This version gets us out of browser-only limitations.

Next steps:
1. Wire Caltrain to 511 GTFS / GTFS-Realtime
2. Wire markets to verified schedule sources
3. Wire flights
4. Wire golf to your current leaderboard source
5. Add Home Assistant/Rachio endpoint

## Flighty integration

`/api/flights` now attempts to read AS236 directly from the local Flighty SQLite database:

```text
~/Library/Containers/com.flightyapp.flighty/Data/Documents/MainFlightyDatabase.db
```

Override the path if needed:

```bash
FLIGHTY_DB="/path/to/MainFlightyDatabase.db" python3 server.py
```

The card currently displays:
- flight number
- airline code/name
- PDX → SFO
- estimated departure/arrival
- departure gate
- aircraft model

Intentionally hidden for now:
- arrival terminal
- arrival gate
- baggage belt
- tail number
- Flighty delay forecast metric

## v0.8.9 notes

- World Cup card polish:
  - match count
  - live match count
  - clearer KICK / LIVE / FT labels
  - stronger visual live state
- Rachio/Home Assistant moved lower in priority.
- Future ticketed event reminders are on the backlog.

## v0.8.9 notes

- Fixes World Cup date filtering.
- ESPN may group late Pacific games under the next date; backend now fetches today + tomorrow and filters by America/Los_Angeles local day.

## v0.8.9 notes

- Golf attempts live ESPN leaderboard data:
  - top 5
  - pinned highlights for Rory, Tiger, Scottie, Xander, Morikawa
  - thumbs-down marker for Bryson
  - major styling
- Markets are rule-based for Palo Alto, Redwood City, College of San Mateo, Mountain View, and Sunnyvale.
- Caltrain now shows next Redwood City northbound and southbound departures from local schedule data.

## v0.8.9 patch notes

- Restores Flighty-backed `/api/flights`.
- Caltrain rolls into tomorrow after the final listed departure.
- Removes the useless “Check TV window” golf placeholder.
- Golf score parsing now prioritizes relative-to-par fields.
- Weather uses a night icon after dark.
- World Cup card auto-hides after 2026-07-26.

## v0.8.9 notes

Dogfood build:
- Morning Read is now generated from the day instead of changelog text.
- House Watch appears only when relevant.
- Spanish phrase card rotates daily.
- World Brief pulls source-driven RSS headlines and hides if feeds fail.
- Countdown card only appears inside useful planning windows.

## v0.8.9 AI editorial layer

Optional OpenAI editorial layer:
- Morning Read is AI-written from fetched facts.
- World Brief is curated from preferred source headlines.
- Spanish card is AI-generated daily.
- Golf and World Cup notes get more personality.

Run without AI:
```bash
python3 server.py
```

Run with AI:
```bash
export OPENAI_API_KEY="your_key_here"
export OPENAI_MODEL="gpt-4.1-mini"
python3 server.py
```

Facts come from sources/APIs. AI is the editor, not the source of truth.

## v0.8.9 notes

Fixes new personal cards hanging on Loading.
- House Watch returns visible/fallback data or hides cleanly.
- Spanish renders deterministic fallback if AI is unavailable.
- World Brief renders source fallback/error instead of hanging.
- Countdowns hides cleanly when outside the planning window.
- Added `/api/debug/new-cards` for troubleshooting.

## v0.8.9 notes

Content correctness pass:
- Weather gets an hourly temperature timeline.
- Soccer live matches show elapsed clock when ESPN provides it.
- Local Picks no longer uses stub for the San Carlos Art & Wine Festival dogfood case.
- World Brief has clickable links and separates current events from a possible interesting read.
- Mainstream holidays can appear in the Morning Read.
- Golf now tries harder to normalize total strokes into relative-to-par, with `/api/debug/golf` for inspection if ESPN fields are weird.
- fx Substack / fx:macro feeds are attempted; if the feed fails, the card simply skips it.

## v0.8.9 notes

Stable rebuild from v0.7.0:
- Golf uses ESPN `event.competitors[].score`, which is relative-to-par.
- Golf rows show current round detail or tee-time-style status.
- Local Pick includes San Carlos Art & Wine hours.
- Weather timeline includes condition icons.
- Added On This Day card.

## v0.8.9 notes

- Fixes startup crash caused by missing `api_summary`.
- Removes accidental standalone `API_` token if present.

## v0.8.9 notes

- Restores missing `api_flights` so route registration can complete.
- If Flighty DB is present, attempts AS236 lookup.
- Otherwise falls back to `data/flights.json`.

## v0.8.9 notes

Stabilization build:
- Restores `api_local`.
- Adds fallback definitions for missing API route functions so the server can boot.
- Some cards may use fallback/static data until the module-specific logic is re-enabled.

## v0.8.9 notes

- Fixes Morning Read by making `/api/summary` self-contained and defensive.
- Summary no longer depends on `collect_fact_packet` or other helper chains that may be missing.
- This build is intended as a stability checkpoint before more feature work.

## v0.8.9 notes

- Re-enables `/api/brief`.
- Fetches real RSS/Atom feed items.
- Enforces source diversity.
- Prioritizes current events over feature/editorial headlines.
- Keeps links clickable.
- No generated news claims.

## v0.8.9 notes

Relevance pass:
- Outlook is time-aware: morning / afternoon / evening / tonight.
- Outlook bans software-plumbing words like fallback, loaded, unavailable, API, module, debug.
- Stale/unavailable flights are hidden from Outlook.
- Flight summary prioritizes arrival once available.
- Golf summary uses "won" language when the tournament/status is complete.
- World Brief filters generic "Headlines for..." and "Ask Derek Anything" style items.

## v0.8.9 notes

Usefulness pass:
- Outlook omits bad/stale data instead of saying placeholders like `--*`.
- Weather no longer surfaces stale/fallback language.
- Farmers markets use an expanded Peninsula list and hide when none are open today.
- Flights show a human empty state: “No upcoming flights. Let’s fly somewhere.”
- Flight summaries prioritize arrival when a flight exists.
- Spanish phrase rotates by day.
- World Cup fallback language is less developer-y.
- On This Day no longer says “Coffee Read.”
