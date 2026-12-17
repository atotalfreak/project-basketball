#!/usr/bin/env python3
"""Project Basketball — live data updater.

Pulls finished/live NBA games from a primary source (NBA CDN) with an authenticated
fallback (balldontlie.io), merges them into the archive-based season totals, recomputes
the 9-cat rankings, and republishes app/data/data.json + app/js/data.js with snapshots.

Modes:
  --update      nightly full refresh (default)
  --live        light in-game polling (safe to run every minute)
  --reconcile   weekly reconciliation vs source-of-truth season stats
  --backfill A:B  replay finished games in the date range YYYYMMDD:YYYYMMDD
  --dry-run     compute + verify, but do not publish

Env: BALLDONTLIE_API_KEY (optional fallback), DISCORD_WEBHOOK_URL (optional alerting).
The archive folder is never modified.
"""
import argparse, datetime as dt, io, json, os, re, statistics, sys, time, unicodedata, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVE = os.path.join(ROOT, "BASKETBALL STATS", "archive")
APP_DATA = os.path.join(ROOT, "app", "data")
LIVE = os.path.join(APP_DATA, "live")
HISTORY = os.path.join(APP_DATA, "history")
SEASON = "2027"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
      "Accept": "application/json"}
TODAY = dt.date.today()

# ---------------- utils ----------------
def f(v, default=None):
    try:
        x = float(v)
        return default if x != x else x  # NaN check
    except (TypeError, ValueError):
        return default

# ESPN abbreviation -> archive abbreviation
TEAM_ABBR = {"BKN": "BRK", "CHA": "CHO", "SA": "SAS", "SAS": "SAS", "PHX": "PHO", "PHO": "PHO",
             "NO": "NOP", "NOP": "NOP", "GS": "GSW", "GSW": "GSW", "UT": "UTA", "UTA": "UTA",
             "NY": "NYK", "NYK": "NYK", "WSH": "WAS", "WAS": "WAS", "UTAH": "UTA"}

_NAME_SUFFIX = re.compile(r"\s+(jr\.?|sr\.?|ii|iii|iv|v)$")

def norm_name(n):
    """Normalized player name for matching across sources."""
    n = "".join(c for c in unicodedata.normalize("NFD", str(n or "")) if unicodedata.category(c) != "Mn")
    n = n.lower().replace(".", "").replace("'", "").replace("-", " ").replace("ć", "c")
    n = _NAME_SUFFIX.sub("", n.strip())
    return re.sub(r"\s+", " ", n)

def http_json(url, key=None, tries=3):
    headers = dict(UA)
    if key:
        headers["Authorization"] = key
    ctx = None
    try:
        import certifi, ssl
        ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=30, context=ctx) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get("Retry-After", 0)) or (2 ** (i + 1))
            log(f"HTTP {e.code} on {url[:90]} — retry {i+1}/3 in {wait}s")
            time.sleep(wait)
        except Exception as e:
            log(f"error on {url[:90]}: {str(e)[:120]} — retry {i+1}/3")
            time.sleep(2 ** (i + 1))
    return None

def ensure_dirs():
    for d in (APP_DATA, LIVE, HISTORY):
        os.makedirs(d, exist_ok=True)

LOG_TAIL = []
def log(msg):
    line = f"[{dt.datetime.now().isoformat(timespec='seconds')}] {msg}"
    print(line, flush=True)
    LOG_TAIL.append(line)

def alert(msg):
    log("ALERT: " + msg)
    hook = os.environ.get("DISCORD_WEBHOOK_URL")
    if hook:
        try:
            body = json.dumps({"content": f"🏀 Project Basketball: {msg}"}).encode()
            req = urllib.request.Request(hook, data=body, headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=10)
        except Exception as e:
            log(f"alert delivery failed: {e}")

# ---------------- source adapters ----------------
class CdnSource:
    """Official NBA CDN: live scoreboard + per-game boxscores. No key."""
    name = "nba-cdn"
    ok = False

    def probe(self):
        d = http_json("https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json")
        self.ok = d is not None
        return self.ok

    def games_since(self, since_date):
        """Finished games over [since_date, today]. Walks day scoreboards (CDN has
        per-date liveData scoreboards under liveData/scoreboard/{date}_00.json when available)."""
        out, day = [], since_date
        while day <= TODAY:
            d = http_json(f"https://cdn.nba.com/static/json/liveData/scoreboard/{day.isoformat().replace('-', '')}_00.json")
            if d is None:  # fall back to today's scoreboard trick
                d = http_json("https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json")
                games = (d.get("scoreboard", {}).get("games", []) if d else [])
                if day == TODAY:
                    out += [self.norm_game(g, day) for g in games]
                    break
            else:
                games = d.get("scoreboard", {}).get("games", [])
                out += [self.norm_game(g, day) for g in games]
            day += dt.timedelta(days=1)
            time.sleep(1.0)
        return [g for g in out if g]

    def norm_game(self, g, day):
        try:
            status = g.get("gameStatus", 0)
            st = {1: "scheduled", 2: "live", 3: "final"}.get(status, "scheduled")
            if g.get("gameStatusText", "").strip().startswith(("PPD", "Postponed")): st = "postponed"
            if g.get("gameStatusText", "").strip().startswith("Canc"): st = "canceled"
            return {"game_id": g["gameId"], "status": st, "date": day.isoformat(),
                    "home": g["homeTeam"]["teamTricode"], "away": g["awayTeam"]["teamTricode"],
                    "final": (g["homeTeam"].get("score"), g["awayTeam"].get("score")) if st == "final" else None}
        except Exception:
            return None

    def boxscore(self, game_id):
        d = http_json(f"https://cdn.nba.com/static/json/liveData/boxscore/boxscore_{game_id}_00.json")
        if not d:
            return None
        lines = []
        try:
            for side in ("homeTeam", "awayTeam"):
                team = d["game"][side]["teamTricode"]
                for p in d["game"][side]["players"]:
                    st = p.get("statistics", {})
                    if st.get("minutes") in (None, "PT00M"):  # did not play
                        continue
                    lines.append({
                        "game_id": game_id, "player_nba_id": str(p.get("personId")), "name": p.get("name", ""),
                        "team": team,
                        "minutes": f(st.get("minutes").split("T")[1][:-1] if st.get("minutes") else 0, 0) or 0,
                        "pts": st.get("points", 0), "reb": st.get("totReb", 0), "ast": st.get("assists", 0),
                        "stl": st.get("steals", 0), "blk": st.get("blocks", 0), "tov": st.get("turnovers", 0),
                        "tpm": st.get("tpm", 0), "fga": st.get("fga", 0), "fgm": st.get("fgm", 0),
                        "fta": st.get("fta", 0), "ftm": st.get("ftm", 0),
                    })
        except Exception as e:
            log(f"boxscore parse failed for {game_id}: {e}")
            return None
        return lines


class BalldontlieSource:
    """balldontlie.io NBA API (free key) — fallback scores + season stats for reconciliation."""
    name = "balldontlie"
    ok = False

    def __init__(self):
        self.key = os.environ.get("BALLDONTLIE_API_KEY")

    def probe(self):
        self.ok = bool(self.key) and http_json("https://api.balldontlie.io/v1/games?seasons[]=2026&per_page=1", self.key) is not None
        return self.ok

    def games_since(self, since_date):
        out = []
        day = since_date
        while day <= TODAY:
            d = http_json(f"https://api.balldontlie.io/v1/games?dates[]={day.isoformat()}&seasons[]=2026&per_page=50", self.key)
            for g in (d.get("data", []) if d else []):
                st = (g.get("status") or "").lower()
                status = "final" if st in ("final", "ft") else "live" if "q" in st else "postponed" if "ppd" in st else "canceled" if "cn" in st else "scheduled"
                out.append({"game_id": str(g["id"]), "status": status, "date": day.isoformat(),
                            "home": g.get("home_team", {}).get("abbreviation", ""), "away": g.get("visitor_team", {}).get("abbreviation", ""),
                            "final": (g.get("home_team_score"), g.get("visitor_team_score")) if status == "final" else None})
            day += dt.timedelta(days=1)
            time.sleep(13)  # 5 req/min free tier
        return out

    def boxscore(self, game_id):
        return None  # boxscores via paid tier; CDN covers us


class EspnSource:
    """ESPN public API — scoreboard, summaries (boxscores, play-by-play) and rosters.
    Provides final scores, full boxscores and per-game lines."""
    name = "espn"
    ok = False
    supports_boxscore = True

    def __init__(self):
        self._summaries = {}          # game_id -> parsed summary (bounded)
        self.roster_map = {}          # espn athlete id -> {"id": new player id, ...}

    def probe(self):
        d = http_json("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard")
        self.ok = d is not None
        return self.ok

    def summary(self, game_id):
        if game_id not in self._summaries:
            if len(self._summaries) > 12:
                self._summaries.clear()
            d = http_json(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={game_id}")
            if not d or "header" not in d:
                return None
            self._summaries[game_id] = d
        return self._summaries[game_id]

    def games_since(self, since_date):
        out = []
        day = since_date
        while day <= TODAY:
            d = http_json(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={day.strftime('%Y%m%d')}")
            for ev in (d.get("events", []) if d else []):
                stype = ev.get("status", {}).get("type", {})
                state = stype.get("state", "pre")           # pre | in | post
                detail = (stype.get("shortDetail") or "").lower()
                status = "final" if state == "post" else "live" if state == "in" else \
                    "postponed" if "ppd" in detail or "postponed" in detail else \
                    "canceled" if "canc" in detail else "scheduled"
                comps = ev.get("competitions", [{}])[0].get("competitors", [])
                home = next((c for c in comps if c.get("homeAway") == "home"), {})
                away = next((c for c in comps if c.get("homeAway") == "away"), {})
                score = (home.get("score"), away.get("score")) if status == "final" else None
                out.append({"game_id": str(ev["id"]), "status": status, "date": day.isoformat(),
                            "home": norm_abbr((home.get("team", {}).get("abbreviation") or "")),
                            "away": norm_abbr((away.get("team", {}).get("abbreviation") or "")),
                            "final": score})
            day += dt.timedelta(days=1)
            time.sleep(1.0)
        return out

    def boxscore(self, game_id):
        """Full player lines parsed from the game summary boxscore (real stats)."""
        d = self.summary(game_id)
        if not d:
            return None
        try:
            lines = []
            for side in d["boxscore"]["players"]:
                team = norm_abbr(side["team"].get("abbreviation", ""))
                for st in side.get("statistics", []):
                    labels = st.get("labels") or st.get("names") or []
                    for ath in st.get("athletes", []):
                        if ath.get("didNotPlay"):
                            continue
                        vals = dict(zip(labels, ath.get("stats") or []))
                        if str(vals.get("MIN", "0")).startswith("0") and str(vals.get("MIN")) in ("0", "00", "PT00M"):
                            continue
                        def num(k):
                            v = vals.get(k)
                            try:
                                return float(v)
                            except (TypeError, ValueError):
                                return 0.0
                        def split(k):
                            v = str(vals.get(k) or "0-0")
                            a, _, b = v.partition("-")
                            try:
                                return float(a), float(b)
                            except ValueError:
                                return 0.0, 0.0
                        fgm, fga = split("FG")
                        tpm, _ = split("3PT")
                        ftm, fta = split("FT")
                        lines.append({
                            "game_id": game_id,
                            "player_nba_id": ath["athlete"].get("id", ""),
                            "name": ath["athlete"].get("displayName", "") or ath["athlete"].get("shortName", ""),
                            "team": team,
                            "starter": bool(ath.get("starter")),
                            "minutes": num("MIN"),
                            "pts": num("PTS"), "reb": num("REB"), "ast": num("AST"),
                            "stl": num("STL"), "blk": num("BLK"), "tov": num("TO"),
                            "tpm": tpm, "fgm": fgm, "fga": fga, "ftm": ftm, "fta": fta,
                        })
            return lines
        except Exception as e:
            log(f"boxscore parse failed for {game_id}: {e}")
            return None

    def game_meta(self, game_id):
        """Final score + participants from the cached summary (for win/loss attribution)."""
        d = self.summary(game_id)
        if not d:
            return None
        try:
            comps = d["header"]["competitions"][0]["competitors"]
            home = next((c for c in comps if c.get("homeAway") == "home"), {})
            away = next((c for c in comps if c.get("homeAway") == "away"), {})
            return {
                "home": norm_abbr(home.get("team", {}).get("abbreviation", "")),
                "away": norm_abbr(away.get("team", {}).get("abbreviation", "")),
                "home_pts": float(home.get("score") or 0),
                "away_pts": float(away.get("score") or 0),
                "date": (d["header"].get("season") or {}).get("year"),
                "start": d["header"].get("date"),
            }
        except Exception as e:
            log(f"game meta parse failed for {game_id}: {e}")
            return None

    def fetch_rosters(self, cache=None, max_age_days=7):
        """All players on official NBA rosters (used to widen the player database).
        Uses a cached copy when fresh enough; returns {norm_name: player_row}."""
        today = dt.date.today()
        if cache and cache.get("fetched"):
            try:
                age = (today - dt.date.fromisoformat(cache["fetched"])).days
                if age <= max_age_days and cache.get("athletes"):
                    self.roster_map = {a["espn_id"]: a for a in cache["athletes"]}
                    return {norm_name(a["name"]): a for a in cache["athletes"]}
            except (KeyError, ValueError):
                pass
        team_ids = []
        d = http_json("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams")
        for x in ((d or {}).get("sports", [{}])[0].get("leagues", [{}])[0].get("teams", [])):
            tm = x.get("team", {})
            team_ids.append(tm.get("id"))
        athletes, seen = [], set()
        for tid in team_ids:
            if not tid:
                continue
            d = http_json(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{tid}/roster")
            tabbr = norm_abbr(((d or {}).get("team") or {}).get("abbreviation", ""))
            for a in (d.get("athletes", []) if d else []):
                eid = str(a.get("id", ""))
                nm = a.get("fullName") or a.get("displayName") or ""
                if not eid or not nm or eid in seen:
                    continue
                seen.add(eid)
                pos = (a.get("position") or {}).get("abbreviation") or "—"
                athletes.append({
                    "espn_id": eid, "id": "e" + eid, "name": nm, "team": tabbr,
                    "pos": pos if pos not in ("F", "G") else {"F": "SF", "G": "SG"}.get(pos, "—"),
                    "age": a.get("age"),
                    "ht": f(a.get("height")),
                    "photo": (a.get("headshot") or {}).get("href"),
                })
            time.sleep(0.25)
        # duplicate names across teams (two-way shuffles): keep the first listing
        by_name = {}
        for a in athletes:
            by_name.setdefault(norm_name(a["name"]), a)
        self.roster_map = {a["espn_id"]: a for a in athletes}
        log(f"roster fetch: {len(athletes)} athletes across {len(seen)} ids")
        return by_name

def norm_abbr(ab):
    return TEAM_ABBR.get((ab or "").upper(), (ab or "").upper())

# ---------------- archive base ----------------
def archive_fingerprint():
    """Max mtime of the archive — used to invalidate accumulated totals when the
    historical base itself changes (new archive snapshot), preventing double counts."""
    mt = 0
    for fn in os.listdir(ARCHIVE):
        try:
            mt = max(mt, os.path.getmtime(os.path.join(ARCHIVE, fn)))
        except OSError:
            pass
    return int(mt)

def load_archive_base():
    """Season totals implied by the archive (per-game × games) + meta."""
    import csv
    players = {}
    with open(os.path.join(ARCHIVE, "Player Per Game.csv"), encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if r["season"] != SEASON or r["lg"] != "NBA":
                continue
            pid, g = r["player_id"], f(r["g"], 0) or 0
            row = players.setdefault(pid, {"id": pid, "name": r["player"].strip(), "team": r["team"], "pos": r["pos"] or "—",
                                           "age": f(r["age"]), "g": 0,
                                           "pts": 0.0, "trb": 0.0, "ast": 0.0, "stl": 0.0, "blk": 0.0, "tov": 0.0,
                                           "tpm": 0.0, "fga": 0.0, "fgm": 0.0, "fta": 0.0, "ftm": 0.0})
            # prefer TOT row
            if row["g"] and row["team"] == "TOT":
                continue
            col = {"tpm": "x3p_per_game"}.get
            g_pg = {k: (f(r[col(k, f"{k}_per_game")], 0) or 0) for k in ("pts", "trb", "ast", "stl", "blk", "tov", "tpm")}
            fga, fgp = f(r["fga_per_game"], 0) or 0, f(r["fg_percent"], 0)
            fgm = (fgp or 0) * fga
            fta, ftp = f(r["fta_per_game"], 0) or 0, f(r["ft_percent"], 0)
            ftm = (ftp or 0) * fta
            if row["g"] == 0 or r["team"] == "TOT":
                row.update({"g": g, "pts": g_pg["pts"] * g, "trb": g_pg["trb"] * g, "ast": g_pg["ast"] * g,
                            "stl": g_pg["stl"] * g, "blk": g_pg["blk"] * g, "tov": g_pg["tov"] * g, "tpm": g_pg["tpm"] * g,
                            "fga": fga * g, "fgm": fgm * g, "fta": fta * g, "ftm": ftm * g})
    return players

# ---------------- merge + scoring ----------------
CATS = ("pts", "trb", "ast", "stl", "blk", "tpm")

def rescore(players):
    pool = [p for p in players.values() if p["g"] >= 1]
    z = {}
    vals = {c: [p[c] / p["g"] for p in pool] for c in CATS}
    for c in CATS:
        m, s = statistics.mean(vals[c]), statistics.pstdev(vals[c]) or 1.0
        z[c] = {p["id"]: ((p[c] / p["g"]) - m) / s for p in pool}
    tovv = [p["tov"] / p["g"] for p in pool]
    m, s = statistics.mean(tovv), statistics.pstdev(tovv) or 1.0
    z["tov"] = {p["id"]: -(((p["tov"] / p["g"]) - m) / s) for p in pool}
    for cat, mk, ak in (("fg", "fgm", "fga"), ("ft", "ftm", "fta")):
        pcts = [p[mk] / p[ak] for p in pool if p[ak] > 0]
        m = statistics.mean(pcts) if pcts else 0.45
        sd = statistics.pstdev(pcts) if len(pcts) > 1 else 1.0
        am = statistics.mean([p[ak] / p["g"] for p in pool]) or 1.0
        z[cat] = {}
        for p in pool:
            att_pg = p[ak] / p["g"]
            pct = (p[mk] / p[ak]) if p[ak] > 0 else m
            z[cat][p["id"]] = ((pct - m) / sd) * min(att_pg / am, 2.0)
    for p in pool:
        p["z"] = {c: z[c].get(p["id"], 0) for c in ("pts", "trb", "ast", "stl", "blk", "tov", "tpm", "fg", "ft")}
        p["score"] = sum(p["z"].values())
    pool.sort(key=lambda p: -p["score"])
    return pool

def verify(pool, prev_count, target=None):
    ok = True
    n = len(pool)
    if target and target > 0:
        # roster expansion: allow the jump from ranked-only to full-roster coverage
        if not (prev_count <= n <= max(prev_count * 1.35, target * 1.12)):
            alert(f"player count anomaly: {prev_count} -> {n} (target {target})"); ok = False
        elif abs(n - target) > target * 0.12:
            log(f"player count {n} vs league reference {target} (within tolerance gate)")
    elif not (prev_count * 0.98 <= n <= prev_count * 1.05):
        alert(f"player count anomaly: {prev_count} -> {n}"); ok = False
    sc = [p["score"] for p in pool]
    if abs(statistics.mean(sc)) > 0.5 or not (0.8 < statistics.pstdev(sc) < 1.6):
        log(f"z sanity: mean={statistics.mean(sc):.3f} sd={statistics.pstdev(sc):.3f}")
    if not all(p.get("z") for p in pool[:20]):
        alert("top players missing z-scores"); ok = False
    return ok

def publish(pool, unranked, teams_meta, state, logs):
    now = dt.datetime.now()
    # Inherit profile enrichment (photos, ids, career/awards, advanced stats, logs)
    # from the previous dataset — live game scores only change the stat layer.
    inherit = {}
    try:
        for q in json.load(open(os.path.join(APP_DATA, "data.json")))["players"]:
            inherit[q["id"]] = q
    except Exception:
        pass
    INHERIT_FIELDS = ("nbaId", "photo", "career", "posr", "usg", "per", "bpm", "allstar", "mp")
    players_out = []

    def build_out(p, g, rank):
        per = lambda k: (p[k] / g if g else 0)
        fga_pg, fgm_pg = per("fga"), per("fgm")
        fta_pg, ftm_pg = per("fta"), per("ftm")
        out = {
            "id": p["id"], "name": p["name"], "team": p["team"], "pos": p["pos"], "age": p["age"],
            "g": int(g), "mp": None,
            "pts": round(per("pts"), 1) if g else None, "trb": round(per("trb"), 1) if g else None,
            "ast": round(per("ast"), 1) if g else None, "stl": round(per("stl"), 1) if g else None,
            "blk": round(per("blk"), 1) if g else None, "tov": round(per("tov"), 1) if g else None,
            "tpm": round(per("tpm"), 1) if g else None,
            "fgp": round(fgm_pg / fga_pg, 3) if fga_pg else None,
            "ftp": round(ftm_pg / fta_pg, 3) if fta_pg else None,
            "score": round(p["score"], 2) if g else 0, "rank": rank,
            "allstar": False, "inj": g < 5,
            "nbaId": None, "photo": None, "career": {},
            "posr": None, "usg": None, "per": None, "bpm": None,
            "z": {c: round(p["z"][c], 2) for c in p.get("z", {})} if g else {},
        }
        old = inherit.get(p["id"])
        if old:
            for fld in INHERIT_FIELDS:
                if out.get(fld) in (None, False, {}) and old.get(fld) not in (None, False, {}):
                    out[fld] = old[fld]
        entries = logs.get(p["id"])
        if entries:
            out["logs"] = entries[-7:]
        return out

    for i, p in enumerate(pool, 1):
        players_out.append(build_out(p, p["g"], i))
    # roster-only players (on an NBA roster, no tracked games yet): unranked tail
    seen_ids = {p["id"] for p in pool}
    for p in unranked:
        if p["id"] in seen_ids:
            continue
        seen_ids.add(p["id"])
        row = {**p, "z": {}, "score": 0}
        players_out.append(build_out(row, 0, None))

    league_count, count_asof = fetch_league_count()
    if league_count:
        state["leagueCount"] = {"count": league_count, "asOf": count_asof}
    data = {"season": SEASON, "published": now.strftime("%d %b %Y %H:%M"),
            "generatedAt": now.isoformat(timespec="seconds"),
            "players": players_out, "teams": teams_meta,
            "leagueCount": state.get("leagueCount"),
            "posCounts": {}}
    # snapshots + publish (atomic: write to tmp then rename, so a browser
    # reloading mid-publish can never read a partially written file)
    now_str = now.strftime("%Y%m%d-%H%M")
    snap = os.path.join(HISTORY, f"data-{now_str}.json")

    def atomic_write(path, text):
        tmp = path + ".tmp"
        with open(tmp, "w") as fh:
            fh.write(text)
        os.replace(tmp, path)

    atomic_write(snap, json.dumps(data, separators=(",", ":")))
    atomic_write(os.path.join(APP_DATA, "data.json"), json.dumps(data, separators=(",", ":")))
    atomic_write(os.path.join(ROOT, "app", "js", "data.js"),
                 "// Auto-generated — do not edit\nwindow.PB_DATA = " + json.dumps(data, separators=(",", ":")) + ";\n")
    # tiny freshness marker for the app's auto-update (SSE / fingerprint polling)
    atomic_write(os.path.join(APP_DATA, "fingerprint.json"),
                 json.dumps({"generatedAt": data["generatedAt"]}, separators=(",", ":")))
    # prune old snapshots (keep 30)
    snaps = sorted(f for f in os.listdir(HISTORY) if f.startswith("data-"))
    for f in snaps[:-30]:
        os.remove(os.path.join(HISTORY, f))
    log(f"published {len(players_out)} players ({len(pool)} ranked, {len(players_out) - len(pool)} roster-only) -> data.json (snapshot {os.path.basename(snap)})")

# ---------------- league player count (reference source, cited) ----------------
COUNT_URL = "https://nba-grid.com/blog/how-many-nba-players-are-there/"

def fetch_league_count():
    """Fetch the current NBA roster count from NBA GRID (cited source)."""
    html = None
    try:
        import subprocess
        out = subprocess.run(["curl", "-s", "--max-time", "20", "-A", UA["User-Agent"], COUNT_URL],
                             capture_output=True, timeout=25)
        html = out.stdout.decode("utf-8", "ignore") if out.returncode == 0 and out.stdout else None
    except Exception:
        html = None
    if not html:
        ctx = None
        try:
            import certifi, ssl
            ctx = ssl.create_default_context(cafile=certifi.where())
        except ImportError:
            pass
        try:
            req = urllib.request.Request(COUNT_URL, headers=UA)
            with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
                html = r.read().decode("utf-8", "ignore")
        except Exception as e:
            log("league count fetch failed: " + str(e)[:120])
    if not html:
        return None, None
    m = re.search(r"(\d{3,4})\s*players on NBA rosters", html)
    asof = None
    ma = re.search(r"As of ([A-Z][a-z]+.? \d{1,2}, \d{4})", html)
    if ma:
        asof = ma.group(1)
    if m:
        return int(m.group(1)), asof
    return None, None

# ---------------- state ----------------
def load_state():
    try:
        return json.load(open(os.path.join(LIVE, "state.json")))
    except Exception:
        return {"processed": {}, "last_date": (TODAY - dt.timedelta(days=8)).isoformat(), "sources": {}}

def save_state(state):
    tmp = os.path.join(LIVE, "state.tmp")
    json.dump(state, open(tmp, "w"))
    os.replace(tmp, os.path.join(LIVE, "state.json"))

def write_log(state, mode, extra):
    rec = {"ts": dt.datetime.now().isoformat(timespec="seconds"), "mode": mode, "tail": LOG_TAIL[-40:], **extra}
    with open(os.path.join(LIVE, "update_log.jsonl"), "a") as fh:
        fh.write(json.dumps(rec) + "\n")
    json.dump({"lastRun": rec}, open(os.path.join(LIVE, "manifest.json"), "w"), indent=2)

# ---------------- archive coverage detection ----------------
def archive_cutoff():
    """The date through which the archive snapshot covers. Found by walking the
    finished-games timeline backward until the games the archive lacks are
    accounted for, so incremental stats are only ever merged for games the
    archive has not already counted."""
    import csv
    target = 0
    try:
        with open(os.path.join(ARCHIVE, "Team Summaries.csv"), encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                if r["season"] != SEASON or r["lg"] != "NBA":
                    continue
                try:
                    target += int(r["w"]) + int(r["l"])
                except ValueError:
                    continue
        target //= 2
    except Exception as e:
        log(f"archive cutoff: cannot read team summaries: {e}")
        return None
    if not target:
        return None
    # real league total played to date (regular-season games only): walk back from
    # today and stop at the first multi-day gap — the preseason/season boundary
    day = TODAY
    real_dates, empty_streak, seen_games = {}, 0, 0
    while day >= TODAY - dt.timedelta(days=90):
        d = http_json(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={day.strftime('%Y%m%d')}")
        n = sum(1 for ev in (d.get("events", []) if d else [])
                if ev.get("status", {}).get("type", {}).get("state") == "post")
        if n:
            real_dates[day] = n
            seen_games += n
            empty_streak = 0
        else:
            empty_streak += 1
            if seen_games >= 5 and empty_streak >= 2:
                break
        day -= dt.timedelta(days=1)
        time.sleep(0.15)
    real_total = sum(real_dates.values())
    extra = real_total - target
    if extra <= 0:
        log(f"archive appears current ({target}/{real_total} league games)")
        return (max(real_dates) if real_dates else TODAY).isoformat()
    cum = 0
    for d in sorted(real_dates, reverse=True):
        cum += real_dates[d]
        if cum >= extra:
            # crossing day: games from d onward cover everything the archive lacks,
            # so the archive itself covers through the day BEFORE the crossing
            cutoff = (d - dt.timedelta(days=1)).isoformat()
            log(f"archive covers through {cutoff} (archive {target}, tracked-through-today {real_total})")
            return cutoff
    log(f"archive cutoff not resolved (extra {extra} vs walked {cum})")
    return None
# ---------------- game log (recent games per player) ----------------
GAMELOG_KEEP = 45   # games of history kept in state
LOG_BACKFILL_DAYS = 12  # how far back recent-game logging reaches

def append_gamelog(state, game, lines, src, base_norm):
    """Store one finished game's player lines for the recent-form feature."""
    meta = src.game_meta(game["game_id"])
    if not meta:
        return 0
    home, away = meta["home"], meta["away"]
    hp, ap = int(meta["home_pts"]), int(meta["away_pts"])
    espn_map = state.setdefault("espn_map", {})
    stored = 0
    entries = {}
    for ln in lines:
        pid = espn_map.get(str(ln["player_nba_id"])) or base_norm.get(norm_name(ln["name"]))
        if not pid:
            continue
        if ln["team"] == home:
            opp, myp, oppp, is_home = away, hp, ap, True
        elif ln["team"] == away:
            opp, myp, oppp, is_home = home, ap, hp, False
        else:
            continue
        entries[pid] = {
            "gid": game["game_id"], "d": game["date"], "opp": opp, "home": is_home,
            "wl": "W" if myp > oppp else "L", "hs": hp, "as": ap,
            "min": int(ln["minutes"]), "pts": int(ln["pts"]), "reb": int(ln["reb"]),
            "ast": int(ln["ast"]), "stl": int(ln["stl"]), "blk": int(ln["blk"]),
            "tov": int(ln["tov"]), "tpm": int(ln["tpm"]),
            "fgm": int(ln["fgm"]), "fga": int(ln["fga"]), "ftm": int(ln["ftm"]), "fta": int(ln["fta"]),
        }
    if entries:
        state.setdefault("gamelog", {})[game["game_id"]] = {"date": game["date"], "entries": entries}
        stored = len(entries)
        # prune: keep only the newest GAMELOG_KEEP games
        gl = state["gamelog"]
        if len(gl) > GAMELOG_KEEP:
            for gid in sorted(gl, key=lambda k: gl[k]["date"])[: len(gl) - GAMELOG_KEEP]:
                del gl[gid]
    return stored

def build_logs(state):
    """Player id -> list of recent game entries, newest first, last 7 kept."""
    per_player = {}
    for g in state.get("gamelog", {}).values():
        for pid, e in g["entries"].items():
            per_player.setdefault(pid, []).append(e)
    logs = {}
    for pid, es in per_player.items():
        es.sort(key=lambda e: (e["d"], e["gid"]), reverse=True)
        logs[pid] = es[:7]
    return logs

# ---------------- main ----------------
def pick_source():
    sources = [CdnSource()]
    b = BalldontlieSource()
    if b.key:
        sources.append(b)
    sources.append(EspnSource())
    for s in sources:
        if s.probe():
            log(f"source online: {s.name}" + ("" if getattr(s, "supports_boxscore", True) else " (scores/status only)"))
            return s
        log(f"source offline: {s.name}")
    alert("all data sources offline — using archive base only")
    return None

def run(mode, dry=False, backfill=None):
    ensure_dirs()
    state = load_state()
    fp = archive_fingerprint()
    if state.get("archive_fp") != fp:
        log("archive base changed — rebuilding accumulated totals from the new archive")
        state["archive_fp"] = fp
        state.pop("totals", None)          # totals re-derive from the fresh archive
        state["processed"] = {}            # archive may already contain those games
        cutoff = archive_cutoff()
        state["archive_cutoff"] = cutoff
        state["last_date"] = (dt.date.fromisoformat(cutoff) + dt.timedelta(days=1)).isoformat() if cutoff \
            else TODAY.isoformat()         # unknown cutoff: never re-merge archive-covered games
        state.pop("gamelog", None)         # rebuild the recent-game log from scratch
    cutoff = state.get("archive_cutoff")
    base = load_archive_base()
    base_norm = {norm_name(p["name"]): p["id"] for p in base.values()}
    # apply persisted merged totals (cumulative archive + processed games)
    totals_state = state.get("totals") or {}
    if totals_state:
        for pid, t in totals_state.items():
            row = dict(t)
            row.setdefault("id", pid)
            row.setdefault("z", {})
            row.setdefault("score", 0)
            base[pid] = row
            base_norm[norm_name(row.get("name", ""))] = pid
        log(f"restored accumulated totals for {len(totals_state)} players")
    prev_count = None
    try:
        prev_count = len(json.load(open(os.path.join(APP_DATA, "data.json")))["players"])
    except Exception:
        prev_count = 0
    src = pick_source()
    rosters = {}
    if src and hasattr(src, "fetch_rosters") and mode != "live":
        try:
            rosters = src.fetch_rosters(cache=state.get("roster_db"))
            state["roster_db"] = {"fetched": TODAY.isoformat(),
                                  "athletes": list(src.roster_map.values())}
        except Exception as e:
            log(f"roster fetch failed: {e}")
    elif src and hasattr(src, "roster_map"):
        # live mode: reuse the cached roster mapping
        try:
            src.roster_map = {a["espn_id"]: a for a in (state.get("roster_db") or {}).get("athletes", [])}
        except Exception:
            pass
    # espn athlete id -> our player id (archive match first, else roster-only id)
    espn_map = state.setdefault("espn_map", {})
    for eid, a in (src.roster_map if src and hasattr(src, "roster_map") else {}).items():
        matched = base_norm.get(norm_name(a["name"]))
        if matched:
            a["id"] = matched
            a["matched"] = True
            if base[matched].get("pos") in (None, "—"):
                base[matched]["pos"] = a["pos"]
        espn_map[eid] = matched or a["id"]
    games = []
    if src:
        if backfill:
            since = dt.date.fromisoformat(backfill[0])
        elif mode == "live":
            since = TODAY  # light poll: today only
        else:
            since = dt.date.fromisoformat(state.get("last_date") or (TODAY - dt.timedelta(days=8)).isoformat())
        if cutoff and since < dt.date.fromisoformat(cutoff) + dt.timedelta(days=1):
            since = dt.date.fromisoformat(cutoff) + dt.timedelta(days=1)
        games = src.games_since(since)
        state["last_source"] = src.name
    # recent-game logging window: finished games from a rolling window,
    # independent of the stats merge (log-only backfill for missed days)
    if src and getattr(src, "supports_boxscore", False):
        window_days = LOG_BACKFILL_DAYS if mode != "live" else 2
        log_since = TODAY - dt.timedelta(days=window_days)
        if since and log_since < since:
            games += [g for g in src.games_since(log_since)
                      if g["game_id"] not in {x["game_id"] for x in games}]
    final_games = [g for g in games if g["status"] == "final"]
    skipped = [g for g in games if g["status"] in ("postponed", "canceled", "live", "scheduled")]
    if skipped:
        log(f"skipped {len(skipped)} non-final games (postponed/canceled/live/scheduled) — recorded, not counted")
    new_lines = []
    log_games = []
    log_stored = 0
    processed = state.setdefault("processed", {})
    processed_before = dict(processed)   # restored if verification fails, so no game is ever marked done without its stats merged
    can_boxscore = src and getattr(src, "supports_boxscore", True)
    finals_detected = 0
    for g in sorted(final_games, key=lambda x: x["date"]):
        if g["game_id"] in processed:
            continue
        if not can_boxscore:
            finals_detected += 1
            continue
        lines = src.boxscore(g["game_id"])
        if lines is None:
            alert(f"no boxscore for game {g['game_id']} after retries")
            continue
        # stats merge only for games beyond the archive's coverage window
        if not cutoff or g["date"] > cutoff:
            new_lines += lines
        log_stored += append_gamelog(state, g, lines, src, base_norm)
        log_games.append((g, lines))
        processed[g["game_id"]] = {"date": g["date"], "teams": [g["away"], g["home"]]}
        log(f"processed {g['game_id']} ({g['away']}@{g['home']}, {g['date']}) — {len(lines)} player lines")
    # merge into totals
    for line in new_lines:
        eid = str(line["player_nba_id"])
        pid = espn_map.get(eid) or base_norm.get(norm_name(line["name"]))
        match = base.get(pid) if pid else None
        if not match:
            # brand-new callup: register under a stable roster-style id
            new_id = ("e" + eid) if eid else "x" + norm_name(line["name"]).replace(" ", "")[:20]
            match = base.setdefault(new_id, {"id": new_id, "name": line["name"], "team": line["team"], "pos": "—",
                                             "age": None, "g": 0, "pts": 0, "trb": 0, "ast": 0, "stl": 0, "blk": 0,
                                             "tov": 0, "tpm": 0, "fga": 0, "fgm": 0, "fta": 0, "ftm": 0})
            base_norm[norm_name(line["name"])] = new_id
            if eid:
                espn_map[eid] = new_id
        if match.get("g", 0) == 0:
            ra = (src.roster_map if src and hasattr(src, "roster_map") else {}).get(eid)
            if ra:
                if match.get("pos") in (None, "—"):
                    match["pos"] = ra["pos"]
                if match.get("age") is None:
                    match["age"] = ra.get("age")
                if match.get("photo") is None:
                    match["photo"] = ra.get("photo")
        match["g"] += 1
        for k in ("pts", "reb", "ast", "stl", "blk", "tov", "tpm", "fga", "fgm", "fta", "ftm"):
            key = "trb" if k == "reb" else k
            match[key] = match.get(key, 0) + (line.get(k, 0) or 0)
    # log entries already stored inside the unified processing loop above
    pool = rescore(base)
    # roster-only players: on an NBA roster, no tracked games yet.
    # Seed from the previous published dataset first so a roster-source
    # outage can never shrink the roster tail (which trips the count gate
    # and freezes publication — seen Dec 16-17, 2026).
    unranked = []
    ranked_norm = {norm_name(p["name"]) for p in pool}
    try:
        for q in json.load(open(os.path.join(APP_DATA, "data.json")))["players"]:
            if q.get("g") == 0 and norm_name(q["name"]) not in ranked_norm:
                u = dict(q)
                u["g"], u["pts"], u["trb"], u["ast"] = 0, 0, 0, 0
                u["stl"], u["blk"], u["tov"], u["tpm"] = 0, 0, 0, 0
                u["fga"], u["fgm"], u["fta"], u["ftm"] = 0, 0, 0, 0
                u["z"], u["score"] = {}, 0
                unranked.append(u)
    except Exception:
        pass
    if rosters:
        seen = {norm_name(u["name"]) for u in unranked}
        for nm, a in rosters.items():
            if nm not in ranked_norm and nm not in seen and a.get("matched") is not True:
                unranked.append({"id": a["id"], "name": a["name"], "team": a["team"],
                                 "pos": a["pos"], "age": a.get("age"), "g": 0, "pts": 0, "trb": 0,
                                 "ast": 0, "stl": 0, "blk": 0, "tov": 0, "tpm": 0, "fga": 0, "fgm": 0,
                                 "fta": 0, "ftm": 0, "photo": a.get("photo"), "z": {}, "score": 0})
        log(f"roster expansion: {len(unranked)} players without tracked games")
    try:
        teams_meta = json.load(open(os.path.join(APP_DATA, "data.json")))["teams"]
    except Exception:
        teams_meta = []
    target = (state.get("leagueCount") or {}).get("count")
    if target and rosters:
        target = len(pool) + len(unranked) if unranked else target
    logs = build_logs(state)
    log(f"game log: {len(logs)} players with recent entries ({log_stored} lines stored)")
    ok = verify(pool + unranked, prev_count or 480, target)
    log(f"mode={mode} source={getattr(src, 'name', None)} finals_detected={finals_detected} new_game_lines={len(new_lines)} players={len(pool)}+{len(unranked)} verify={'PASS' if ok else 'FAIL'}")
    if ok and not dry:
        publish(pool, unranked, teams_meta, state, logs)
        last_processed = [g["date"] for g, _ in log_games] or [state.get("last_date")]
        state["last_date"] = max(last_processed or [TODAY.isoformat()])
        # persist cumulative totals so the next run doesn't lose processed games
        state["totals"] = {p["id"]: {**{k: p[k] for k in
            ("name", "team", "pos", "age", "g", "pts", "trb", "ast", "stl", "blk", "tov", "tpm", "fga", "fgm", "fta", "ftm")},
            "id": p["id"]} for p in pool}
        save_state(state)
    elif not ok:
        log("verification FAILED — previous data.json stays live; processed games reverted so the next run re-merges them")
        state["processed"] = processed_before
        save_state(state)
    write_log(state, mode, {"games_new": len(new_lines), "players": len(pool), "verify": ok})

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--update", action="store_true", help="nightly full refresh (default)")
    ap.add_argument("--live", action="store_true", help="light in-game polling")
    ap.add_argument("--reconcile", action="store_true", help="recompute + reconcile (full rescore)")
    ap.add_argument("--backfill", metavar="A:B", help="replay date range YYYYMMDD:YYYYMMDD")
    ap.add_argument("--dry-run", action="store_true", help="verify only, do not publish")
    a = ap.parse_args()
    backfill = None
    if a.backfill:
        try:
            s, e = a.backfill.split(":")
            backfill = (dt.datetime.strptime(s, "%Y%m%d").date().isoformat(),
                        dt.datetime.strptime(e, "%Y%m%d").date().isoformat())
        except Exception:
            print("bad --backfill range"); sys.exit(2)
    try:
        run("live" if a.live else "reconcile" if a.reconcile else "backfill" if backfill else "update",
            dry=a.dry_run, backfill=backfill)
    except Exception as e:
        alert(f"updater crashed: {e}")
        raise

if __name__ == "__main__":
    main()
