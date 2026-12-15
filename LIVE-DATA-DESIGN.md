# Project Basketball — Live Data Update Architecture

Goal: replace the ~1-week-old `BASKETBALL STATS/archive` snapshot as the *only* data source
with an automated pipeline that keeps the app's rankings, scores and meta fresh — while
preserving the archive untouched as the historical base of record.

---

## 1. Data sources (primary → fallback)

| # | Source | Auth | Gives us | Rate limits | Role |
|---|--------|------|----------|-------------|------|
| 1 | **NBA CDN liveData** — `cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json`, `.../liveData/boxscore/{gameId}_00.json` | none (browser-like UA required) | live + final scores, full boxscores (all stat fields) | soft; ~1 req/s safe; blocks datacenter IPs (works from home networks) | **Primary**: live scores during games + finished-game boxscores |
| 2 | **balldontlie.io NBA API** — `/v1/games`, `/v1/season_stats`, `/v1/players` | free API key (`Authorization` header) | schedules, final scores, per-player season stats, rosters | 5 req/min free tier (higher paid) | **Fallback** + nightly season-stats reconciliation |
| 3 | **stats.nba.com JSON endpoints** — `playergamelogs`, `scoreboardv2`, `commonallplayers` | none (heavy browser headers required) | game logs (most complete) | aggressive; blocks quickly | **Backfill** source (small bursts, 3–5 s spacing) |
| 4 | **ESPN hidden API** — `site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard` | none | scores, statuses, start times | lenient | Cross-check / tiebreaker for status conflicts |

Selection strategy: probe in order at startup; mark unhealthy sources and fail over.
Every adapter returns the same normalized **Game / PlayerLine schema** (below).

## 2. Required fields (normalized schema)

```jsonc
Game {
  game_id: "0022500042",        // stable NBA game id — the dedupe key
  status: "scheduled|live|final|postponed|canceled",
  home_team, away_team,         // abbreviations (ATL, MIN, …)
  started_at: ISO8601,
  final: { home_pts, away_pts } // only when status=final
}
PlayerLine {
  game_id, player_nba_id, name, team,
  gp: 1,
  minutes, pts, reb, ast, stl, blk, tov, tpm,
  fga, fgm, fta, ftm           // fg/ft % computed downstream
}
```

Mapping notes: NBA CDN uses `pts, totReb, assists, steals, blocks, turnovers, tpm, fga, ftm, fta`;
balldontlie uses `pts, reb, ast, stl, blk, turn, fg3m…`. Adapters normalize to the schema above
so scoring never depends on the source.

## 3. Update frequency & scheduling

- **In-game window** (12:00–05:00 ET on game days): scoreboard poll every **60 s** (`--live` mode).
  Only statuses change; boxscores are pulled per live game every **2 min**.
- **Nightly full refresh** at **04:30 ET** (`--update` mode): pull all finished games since the
  last processed date, apply to rankings, regenerate `data.json` + `js/data.js`.
- **Weekly deep reconciliation** (Sunday 06:00): compare computed season totals against
  balldontlie/official season stats; emit a diff report.
- **INSTALLED (Dec 14, 2026) — macOS launchd on this machine:**
  - `~/Library/LaunchAgents/com.projectbasketball.updater.plist` → `--update` every 6 h (RunAtLoad)
  - `~/Library/LaunchAgents/com.projectbasketball.live.plist` → `--live` every 10 min
  - logs: `app/data/live/launchd.log` · reload: `launchctl load -w <plist>`
- legacy alternative — cron (`crontab -e`):

```
# nightly refresh
30 4 * * *  /usr/bin/python3 "/Users/chaselo/Preface/PROJECT BASKETBALL/scripts/update_live.py" --update >> .../logs/cron.log 2>&1
# in-game light polling (script self-exits on non-game days)
* 12-23,0-4 * * * /usr/bin/python3 ".../update_live.py" --live >> .../logs/cron.log 2>&1
# weekly reconciliation
0 6 * * 0   /usr/bin/python3 ".../update_live.py" --reconcile >> .../logs/cron.log 2>&1
```

## 4. Scoring & ranking logic (unchanged math, fresh inputs)

1. Start from the **archive base** (2027 season per-game rows = ground truth to date).
2. Maintain season **totals** per player: `archiveTotals = perGame × gamesPlayed` from the
   archive, then add every newly processed game line.
3. New per-game stats = `totals ÷ games` (players appearing only in new games are added fresh).
4. Recompute the **9-cat z-scores** exactly as today (mean/σ over qualified pool; TOV inverted;
   FG%/FT% volume-weighted, capped 2×) → **PB Score** = Σz → overall `rank` and `posr`.
5. Points/"High Score" values are computed client-side from raw stats, so they inherit updates free.
6. `published` / `generatedAt` fields in `data.json` carry the freshness stamp to the UI.

## 5. Postponed, canceled, missing, duplicate, conflicting data

| Case | Rule |
|------|------|
| `postponed` / `canceled` | Never counted; recorded in state with status so a later reschedule creates a *new* game under the same id |
| Missing player in a boxscore | Skipped silently if the game has >0 lines; if a *whole game* has 0 lines, retried ×3 then alerted |
| Duplicate `game_id` | Primary key in state; second sighting ignored |
| Same game, conflicting stats (score corrections) | Latest **final** revision wins; previous revision kept in the snapshot for audit; diff logged |
| OT/team-abbr edge cases | Normalized via the Team Abbrev table from the archive |
| Source disagreement (CDN vs balldontlie) | CDN (official) wins; disagreement logged with both values |

## 6. Retry, rate limits, logging, alerting

- **Retry:** 3 attempts per request, exponential backoff 2 s → 4 s → 8 s; honor `Retry-After` on 429.
- **Rate limiting:** token-bucket pacing inside each adapter (1 req/s CDN, ≥12 s spacing balldontlie).
- **Logging:** append-only `data/live/update_log.jsonl` — one record per run: source health,
  games processed, players changed, anomalies, duration.
- **Alerting:** optional `DISCORD_WEBHOOK_URL` env → push on: run failure, zero games on a known
  game day, >2 % player-count drop, z-score sanity failure.

## 7. Storage & versioning

```
BASKETBALL STATS/
  archive/                    ← untouched historical base
  scripts/update_live.py      ← the pipeline
  app/data/
    data.json                 ← generated for the app (regenerated every run)
    history/
      data-YYYYMMDD-HHMM.json ← snapshot per run (keep 30, prune older)
      diff-YYYYMMDD-HHMM.json ← changed players + anomaly report
    live/
      state.json              ← processed game ids, per-source health, last poll
      update_log.jsonl        ← append-only run log
      manifest.json           ← latest run summary (UI can display freshness)
```

Snapshots make every ranking reproducible ("why did his rank change?" → diff two snapshots).
`js/data.js` is regenerated alongside `data.json` so the static app needs no backend.

## 8. Monitoring & verification

Every run ends with a gate that must pass before `data.json` is published:

1. `playerCount ≥ prevCount × 0.98` and `≤ prevCount × 1.05`
2. z-score distribution sanity: `|mean| < 0.05`, `0.9 < σ < 1.1`
3. top-5 PB Score players unchanged unless real stats changed
4. all 30 teams present; every player has `rank` and `posr`
5. `gamesProcessedToday` matches the official scoreboard count (±0)

Failures block publication (the previous `data.json` stays live) and trigger the alert hook.

## 9. Backfill & reconciliation

- `--backfill 20261201:20261211` replays any games missing from state (network outage recovery).
- `--reconcile` compares computed totals vs source-of-truth season stats; differences > 1 in any
  category are written to `history/diff-*.json` and automatically corrected (source wins).
- Manual corrections: drop a corrected game list into `data/live/manual_overrides.json`
  (schema: same as PlayerLine) — highest precedence in the merge.

## 10. Security, reliability, scalability

- **Secrets:** API keys only via environment variables (`BALLDONTLIE_API_KEY`,
  `DISCORD_WEBHOOK_URL`); never committed. The archive/static app holds no secrets.
- **Reliability:** adapters fail over independently; state writes are atomic
  (tmp-file + rename); partial failures never corrupt rankings; snapshots allow instant rollback.
- **Scalability:** one process, ~50 requests/night (≤ 2 500/yr) — an order of magnitude under
  every provider's free tier. Multi-league scaling = extra state namespaces, not extra sources.
- **Legal/ToS:** respect provider rate limits and UA requirements; the CDN/ESPN endpoints are
  the same ones the league's own sites use; for a public deployment prefer balldontlie's paid
  tier (commercial-use friendly) instead of scraping the CDN.

---

## 10b. Approved data sources & credentials policy (live board)

**Approved source (in use):** ESPN's publicly accessible, unauthenticated JSON endpoints
(`site.api.espn.com/.../summary?event=` — live scores, play-by-play, injuries, series).
No login, scraping of protected pages, League Pass access, or private feeds — these are
prohibited by policy and by the product's terms.

**Credentials:** none required. The client must never hold, store, log, or transmit
credentials. If an authenticated provider (e.g., balldontlie paid tier) is adopted later,
its key must live **only** in a server-side environment variable or secret manager behind
a proxy the client calls anonymously — never in source code, client bundles, URLs, or logs.

**Rate limits & pacing:** public endpoints have informal limits; the board polls every
12s (live), 25s (pre), 60s (final), backs off exponentially on failures, honors 429 with
a 45s cooldown, and requests carry a browser-like UA. One viewer ≈ 300 requests/hour
during live games — well within fair use.

**Fallback behavior:** primary ESPN summary → backoff/retry ladder (6s→12s→18s… capped
30s; 45s for rate limits; 30s for schema changes) → stale-data display ("last update Xs
ago"). A second keyless source (NBA CDN liveData) is supported by design but often IP-
restricted; a server-proxied fallback is the documented path if needed.

**Redistribution restrictions:** play text/scores are displayed for personal,
non-commercial informational use with attribution ("ESPN public API"). No bulk storage,
re-publication, or redistribution of raw feeds; snapshots in `app/data/history/` are for
private reconciliation only.

## 11. Matchup schedule — timezone design

The Matchups view (public ESPN scoreboard endpoint, no auth) shows every upcoming
game with teams, date, tip-off time and PB's predicted winner.

**Scheduling logic**
1. Tip-offs arrive as **UTC ISO-8601 instants** (`2026-12-11T20:00:00Z`) — an absolute
   point in time, never a wall-clock string. Nothing is ever stored or cached in local time.
2. Every render formats instants with `Intl.DateTimeFormat(en-US, { timeZone })` —
   the browser's built-in CLDR engine, which carries each zone's full DST history.
3. The viewer picks a zone from a curated list (US×4, São Paulo, London, Paris,
   Berlin, Cairo, Dubai, Kolkata, Shanghai, Tokyo, Sydney, Auckland) or
   **"Your device (auto)"** — the default, which follows the OS zone dynamically.
   The choice persists in `localStorage` and re-renders instantly.
4. **Day chips group by the viewer's local day**, not the league's Eastern day: the
   fetch window runs one extra league day on each side (yesterday → +6) so a
   9:30 PM ET tip-off that falls on "tomorrow" for a Berlin viewer lands on their
   correct local day after conversion.

**UX**
- Each card shows the tip-off in the chosen zone (e.g. "Sat 8:00 PM") plus the
  arena's US-Eastern time as reference, and the day chip counts use the same local grouping.
- The timezone dropdown previews each zone's current clock time inline, so the
  choice is self-evident before switching.

**Edge cases handled**
- **DST transitions:** conversion is recomputed at render time from UTC — a game
  stored before a "spring forward" still renders at the correct new wall-clock.
  No stored data shifts.
- **Ambiguous / nonexistent local times** (1:00–3:00 AM on transition nights):
  `Intl` resolves them per ISO rules; a game displayed in such a window may show
  one wall-clock hour off — cosmetic only, ordering is unaffected because sorting
  happens on the UTC instant.
- **Travel / zone change on device:** "Your device (auto)" re-reads the OS zone on
  every render, so the view follows the user without any stored migration.
- **Unsupported zone strings:** `fmtIn` falls back to "—" rather than crashing.
- **Local-day boundary drift:** handled by the ±1 league-day fetch window (above).
- **Postponed / canceled games** keep their card with a PPD/CANC badge and a note;
  they are excluded from stats and reappear when rescheduled.

## 12. Implementation steps

1. `scripts/update_live.py` (shipped with this project) — adapters, merge, scoring, snapshots.
2. Add env vars: `export BALLDONTLIE_API_KEY=...` (optional fallback).
3. Test: `python3 scripts/update_live.py --update --dry-run`.
4. Schedule via cron/launchd (§3).
5. Watch `app/data/live/manifest.json` + update_log.jsonl (§8); wire the Discord hook (§6).

### Core pseudocode

```python
state = load_state()
for src in probe_sources():                    # CDN → balldontlie → stats.nba.com
    games = src.games_since(state.last_date)   # normalized Game[]
    for g in games:
        if g.status in ("postponed", "canceled"): state.note(g); continue
        if g.game_id in state.processed and not g.revised: continue   # dedupe
        lines = src.boxscore(g.game_id) or retry(src.boxscore, g.game_id)
        if not lines: alert_missing(g); continue
        totals.merge(lines)                    # totals += per-player line
        state.mark(g)
rankings = rescore(totals_per_game())          # 9-cat z-scores, PB Score, ranks
if verify(rankings, prev):                     # §8 gate
    snapshot(); publish("app/data/data.json"); publish("app/js/data.js")
else:
    alert("verification failed"); keep previous data.json
```
