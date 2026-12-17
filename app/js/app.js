/* ============================================================
   PROJECT BASKETBALL — app logic
   ============================================================ */
"use strict";

/* `let` so DataSync can hot-swap fresh datasets without a page reload */
let { players, teams, season, published } = window.PB_DATA;

/* ---------------- utilities ---------------- */
const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const nf = (v, d = 1) => (v == null ? "—" : Number(v).toFixed(d));
const fmtInt = (v) => (v == null ? "—" : Number(v).toLocaleString("en-US"));
const catVal = (p, k) => k === "fg" ? pctf(p.fgp) : k === "ft" ? pctf(p.ftp) : nf(p[k]);
const htFormat = (inches) => (inches ? `${Math.floor(inches / 12)}'${inches % 12}"` : "—");
const pctf = (v) => (v == null ? "—" : (v * 100).toFixed(1) + "%");
const initials = (name) => name.split(/\s+/).map(w => w[0]).slice(0, 2).join("").toUpperCase();
const debounce = (fn, ms = 180) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
/* 1st, 2nd, 3rd, 4th… — correct English ordinals for any integer */
const ordinal = (n) => {
  n = Math.round(Number(n));
  if (!isFinite(n)) return "—";
  const s = ["th", "st", "nd", "rd"], v = n % 100;
  return n + (s[(v - 20) % 10] || s[v] || s[0]);
};
/* the data's `season` field is the ending year ("2027") — display the
   real-world NBA season "2026–27" so visitors know which season it is */
const SEASON_LABEL = (s) => {
  const y = parseInt(s, 10);
  return y ? `${y - 1}–${String(y).slice(2)}` : String(s);
};
/* single source of truth for player counts, derived from the dataset:
   tracked = everyone on an NBA roster in the data; ranked = qualified pool
   with a PB Score rank (players without a logged game are unranked) */
const RANKED = () => players.filter(p => p.rank != null);
const TRACKED_COUNT = () => players.length;
const injBadge = (p) => p.inj
  ? `<span class="inj-badge" title="Injured / limited availability — only ${p.g} game${p.g === 1 ? "" : "s"} this season. Small-sample stats.">I</span>`
  : "";

const store = {
  get(k, d) { try { const v = localStorage.getItem("pb:" + k); return v ? JSON.parse(v) : d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem("pb:" + k, JSON.stringify(v)); } catch { /* storage unavailable */ } },
};

const SCORE_TIER = (s) => s >= 6 ? "score-elite" : s >= 2 ? "score-good" : s >= -1 ? "score-ok" : "score-low";

const ICONS = {
  ball: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M3.5 9h17M3.5 15h17M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18"/></svg>',
  spark: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2l2.4 7.2H22l-6 4.4 2.3 7.4-6.3-4.6-6.3 4.6L8 13.6 2 9.2h7.6z"/></svg>',
  ai: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="4" width="16" height="16" rx="4"/><circle cx="9" cy="10" r="1.4" fill="currentColor" stroke="none"/><circle cx="15" cy="10" r="1.4" fill="currentColor" stroke="none"/><path d="M9 15c2 1.4 4 1.4 6 0"/></svg>',
  chart: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/></svg>',
  check: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M4 12.5l5 5L20 6.5"/></svg>',
  warn: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18.2v.1"/></svg>',
  search: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>',
  users: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="9" cy="8" r="3.4"/><path d="M2.5 20c.7-3.6 3.4-5.5 6.5-5.5s5.8 1.9 6.5 5.5"/><circle cx="17.5" cy="9" r="2.6"/><path d="M15.8 14.6c2.8.3 4.9 2 5.4 4.9"/></svg>',
  shield: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2l8 3.5v5.7c0 5-3.4 8.9-8 10.8-4.6-1.9-8-5.8-8-10.8V5.5z"/><path d="M8.5 12l2.5 2.5 4.5-5"/></svg>',
  star: '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2l2.4 7.2H22l-6 4.4 2.3 7.4-6.3-4.6-6.3 4.6L8 13.6 2 9.2h7.6z"/></svg>',
};

/* ---------------- toast ---------------- */
function toast(msg, kind = "ok") {
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.innerHTML = `${ICONS[kind === "ok" ? "check" : kind === "err" ? "warn" : "warn"]} <span>${esc(msg)}</span>`;
  $("#toasts").appendChild(el);
  setTimeout(() => el.remove(), 3800);
}

/* ---------------- auth ---------------- */
/* Accounts live in the host's SQLite database (served by scripts/serve_app.py).
   When the API isn't reachable (e.g. on static hosting) the app transparently
   falls back to localStorage-only accounts. */
const API = {
  ok: null,   // null = not probed yet, true/false after probe
  base: "api/",
  async probe() {
    try {
      const r = await fetch(this.base + "ping", { cache: "no-store" });
      this.ok = r.ok;
    } catch { this.ok = false; }
    return this.ok;
  },
  async req(path, opts = {}, token) {
    const headers = { "Content-Type": "application/json" };
    if (token) headers.Authorization = "Bearer " + token;
    const r = await fetch(this.base + path, { ...opts, headers });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error || "Request failed (" + r.status + ")");
    return d;
  },
};

const Auth = {
  user() { return store.get("user", null); },
  save(u) { store.set("user", u); },
  logout() {
    const t = store.get("token", null);
    if (t && API.ok) API.req("logout", { method: "POST" }, t).catch(() => { /* best effort */ });
    store.set("token", null);
    store.set("user", null);
  },
  /* restore the session from the server on boot (token in localStorage) */
  async restore() {
    const t = store.get("token", null);
    if (!t || !API.ok) return;
    try {
      const d = await API.req("me", {}, t);
      this.save({ email: d.user.email, name: d.user.name, provider: "email", api: true });
      renderUserZone();
    } catch {
      store.set("token", null);   // expired/invalid session
    }
  },
};

function renderUserZone() {
  const u = Auth.user();
  const z = $("#userZone");
  if (!u) {
    z.innerHTML = `
      <a class="btn btn-primary btn-sm" href="#/auth"><span class="lbl-long">Log In / Sign Up</span><span class="lbl-short">Log In</span></a>`;
  } else {
    z.innerHTML = `
      <span class="pos-tag" title="${esc(u.email)}">${esc(u.name)}</span>
      <button class="btn btn-ghost btn-sm" id="uzOut">Log Out</button>`;
    $("#uzOut").onclick = () => { Auth.logout(); renderUserZone(); toast("Logged out"); };
  }
}

/* ---------------- draft state ----------------
   Stored locally at all times; when the user has a cloud account and the
   API is reachable, every change also syncs to the server database. */
const DKEY = "draft";
const Draft = {
  _syncTimer: null,
  reset() { this.set(null); },
  get() { return store.get(DKEY, null); },
  set(v) { store.set(DKEY, v); this._queue(); },
  _queue() {
    if (!store.get("token", null) || !API.ok) return;
    clearTimeout(this._syncTimer);
    this._syncTimer = setTimeout(() => this._push(), 1500);   // debounce bursts of picks
  },
  async _push() {
    const t = store.get("token", null);
    if (!t || !API.ok) return;
    try { await API.req("draft", { method: "PUT", body: JSON.stringify({ draft: this.get() }) }, t); }
    catch { /* network hiccup — the next draft change retries */ }
  },
  /* pull the cloud draft after sign-in; seed the cloud from local if empty */
  async pull() {
    const t = store.get("token", null);
    if (!t || !API.ok) return;
    try {
      const d = await API.req("draft", {}, t);
      if (d.draft) store.set(DKEY, d.draft);
      else if (this.get()) this._push();
    } catch { /* ignore */ }
  },
};

const AI_NAMES = ["Coach Kev", "DraftBot Prime", "PickMaster Pat", "The GM", "Swish Sentinel", "Hoop Hawkeye", "Bracket Baron", "Zone Zapper", "Court Curator", "Baseline Baron", "Rim Reader", "Paint Patroller"];
const aiName = (i, n) => AI_NAMES[i % AI_NAMES.length];

/* Snake order: returns team index picking `overall` pick */
function teamForPick(overall, nTeams) {
  const round = Math.floor((overall - 1) / nTeams);
  const idx = (overall - 1) % nTeams;
  return round % 2 === 0 ? idx : nTeams - 1 - idx;
}

function draftedIds() {
  const d = Draft.get();
  if (!d) return new Set();
  return new Set(d.picks.map(p => p.pid));
}

function availablePlayers() {
  const taken = draftedIds();
  return players.filter(p => !taken.has(p.id));
}

/* ---------------- fantasy draft engine ---------------- */
/* Roster: PG, SG, SF, PF, C + 3 UTIL (standard fantasy basketball).
   Picks beyond the 8 starter slots go to BEN (bench). */
const STARTER_SLOTS = ["PG", "SG", "SF", "PF", "C"];
const EMPTY_SLOT_KEY = { PG: "PG", SG: "SG", SF: "SF", PF: "PF", C: "C", UTIL: "U" };

function slotsOf(p) {
  if (p._slots) return p._slots;
  const ht = (p.career && p.career.bio && p.career.bio.ht) || 79;
  const tags = new Set();
  (p.pos || "").split("-").forEach(tok => {
    tok = tok.trim();
    if (["G", "PG", "SG"].includes(tok)) {
      if (ht <= 75) { tags.add("PG"); tags.add("SG"); } else tags.add("SG");
    } else if (["F", "SF", "PF"].includes(tok)) {
      if (ht >= 80) { tags.add("PF"); tags.add("SF"); } else tags.add("SF");
    } else if (tok === "C") tags.add("C");
  });
  if (!tags.size) tags.add("UTIL");
  const ORDER = ["PG", "SG", "SF", "PF", "C", "UTIL"];
  p._slots = ORDER.filter(t => tags.has(t));
  return p._slots;
}

function emptyRoster() { return { PG: null, SG: null, SF: null, PF: null, C: null, U0: null, U1: null, U2: null, BEN: [] }; }

/* assign pick to the best-fitting empty slot; fills in the standard
   depth-chart order PG, SG, SF, PF, C, then UTIL, then Bench */
function assignSlot(p, r) {
  const s = slotsOf(p);
  const priority = ["PG", "SG", "SF", "PF", "C"];
  const fit = priority.find(x => s.includes(x) && !r[x]);
  if (fit) { r[fit] = p; return fit; }
  for (const u of ["U0", "U1", "U2"]) if (!r[u]) { r[u] = p; return "UTIL"; }
  r.BEN.push(p);
  return "BEN";
}

function rosterPlayers(r) {
  return ["PG", "SG", "SF", "PF", "C", "U0", "U1", "U2"].map(k => r[k]).filter(Boolean).concat(r.BEN);
}

function rostersOf(d) {
  const rs = Array.from({ length: d.nTeams }, emptyRoster);
  for (const pk of d.picks) {
    if (pk.p) pk.slot = assignSlot(pk.p, rs[pk.teamIdx]);
  }
  return rs;
}

function emptyStarterSlots(r) {
  const out = [];
  ["PG", "SG", "SF", "PF", "C"].forEach(k => { if (!r[k]) out.push(k); });
  ["U0", "U1", "U2"].forEach(k => { if (!r[k]) out.push("UTIL"); });
  return out;
}

/* scoring modes — 9-cat (z-score composite) or Yahoo-style points */
function scoreOf(p, mode) {
  if (mode === "pts") return p.pts + 1.2 * p.trb + 1.5 * p.ast + 3 * p.stl + 3 * p.blk - p.tov + p.tpm;
  return p.score;
}

/* Multi-factor recommendation engine. Considers: projected value, roster
   construction & positional eligibility, positional scarcity, tier drop-off
   (replacement value), category balance, upside and injury/sample risk,
   remaining rounds — and adapts to every pick already made. */
function recEngine(d, teamIdx, n = 5) {
  const pool = availablePlayers();
  if (!pool.length) return [];
  const mode = scoreModeOf(d);
  const sorted = pool.slice().sort((a, b) => scoreOf(b, mode) - scoreOf(a, mode));
  const top60 = sorted.slice(0, Math.max(60, d.nTeams * 6));
  const supply = {};
  ["PG", "SG", "SF", "PF", "C"].forEach(s => { supply[s] = top60.filter(q => slotsOf(q).includes(s)).length; });

  const rs = rostersOf(d);
  const r = rs[teamIdx];
  const mine = rosterPlayers(r);
  const myNeeds = emptyStarterSlots(r);
  const made = d.picks.filter(pk => pk.teamIdx === teamIdx).length;
  const remainingPicks = Math.max(0, d.rounds - made);
  const zsum = {};
  ["pts", "trb", "ast", "stl", "blk", "tpm"].forEach(k => { zsum[k] = mine.reduce((s, q) => s + ((q.z && q.z[k]) || 0), 0); });
  const weakest = Object.entries(zsum).sort((a, b) => a[1] - b[1])[0];

  const MODE_LABEL = mode === "pts" ? "High Score" : "Head-to-Head";
  const CAT_NAME = { pts: "scoring", trb: "rebounding", ast: "playmaking", stl: "steals", blk: "shot-blocking", tpm: "three-point shooting" };
  const guardsForwards = (supply.PG || 0) + (supply.SG || 0) + (supply.SF || 0) + (supply.PF || 0);

  const recs = sorted.slice(0, 30).map(p => {
    const base = scoreOf(p, mode);
    const slots = slotsOf(p);
    let v = base;
    const why = [];

    // 1. projected value, grounded in the player's actual statistical strengths
    const zl = Object.entries(p.z || {}).sort((a, b) => b[1] - a[1]).filter(x => x[1] > 0.4).slice(0, 2);
    why.push(zl.length
      ? `projected ${MODE_LABEL} value ${nf(base)} — built on ${zl.map(([k, v2]) => `${CAT_NAME[k] || k} (${v2 > 0 ? "+" : ""}${nf(v2, 1)} z)`).join(" and ")}`
      : `projected ${MODE_LABEL} value ${nf(base)} on a balanced, no-hole stat profile`);

    // 2. recent performance from the tracked game log
    const logs = Array.isArray(p.logs) ? p.logs.slice(0, 7) : [];
    if (logs.length) {
      const avg = (k) => logs.reduce((s2, g) => s2 + (g[k] || 0), 0) / logs.length;
      why.push(`recent form: ${nf(avg("pts"), 1)} PTS · ${nf(avg("reb"), 1)} REB · ${nf(avg("ast"), 1)} AST over his last ${logs.length} games`);
    }

    // 3. roster fit — name the exact positional need it fills
    const fit = myNeeds.filter(s2 => slots.includes(s2) || s2 === "UTIL");
    if (fit.length && made < 8) { v += 1.2; why.push(fit[0] === "UTIL" ? `fills one of your UTIL flex slots` : `fills your empty ${fit[0]} slot${made < 3 ? " — your roster still needs a starter there" : ""}`); }
    else if (made < 8) { v -= 0.6; why.push(`your ${fit.length ? "" : "starter slots are full — "}best slot is ${slots[0]}, currently taken: flex/bench value only`); }
    else if (remainingPicks > 0) why.push(`adds rotation depth for the ${remainingPicks} picks you have left`);

    // 4. positional scarcity — the scarce-position logic, quantified against guards/forwards
    const prim = slots.includes("C") ? "C" : slots[0];
    const sup = supply[prim] ?? 9;
    const nextAtSlot = sorted.find(q => q !== p && slotsOf(q).includes(prim));
    const drop = nextAtSlot ? base - scoreOf(nextAtSlot, mode) : 2;
    if (sup <= d.nTeams * 1.2) {
      v += 1.0;
      why.push(`position scarcity: only ${sup} quality ${prim}s left among the top ${top60.length}, versus ${guardsForwards} guards/forwards — if you want one, take him early`);
    }
    if (drop >= 2) {
      v += 1.0;
      why.push(`tier edge: next best ${prim} falls ${nf(Math.abs(drop))} points of value — the drop-off says draft him now`);
    }

    // 5. category balance — ties the pick to the weakest part of your roster
    if (p.z && (p.z[weakest[0]] || 0) > 0.5) {
      v += 0.8;
      why.push(`repairs your weakest category (${CAT_NAME[weakest[0]] || weakest[0].toUpperCase()} — his ${nf(p.z[weakest[0]], 1)} z leads this pool)`);
    }

    // 6. draft strategy, upside vs risk
    if (made < 3 && base > 1.5) why.push("premium pick — spend an early round on the best available, not on position reach");
    if (p.age != null && p.age <= 22 && base > 1) { v += 0.5; why.push("age-upside play — young enough to outperform this projection"); }
    if ((p.bpm || 0) >= 5) { v += 0.4; why.push(`elite advanced impact (BPM ${nf(p.bpm, 1)})`); }
    if (p.inj) { v -= 1.6; why.push(`injury risk — only ${p.g} GP tracked this season`); }
    else if (p.g != null && p.g < 10) { v -= 0.4; why.push("small tracked sample — projection carries uncertainty"); }
    if (p.age != null && p.age >= 34) { v -= 0.4; why.push("age-decline risk at 34+"); }

    return { p, v, why: why.slice(0, 4), fit: fit.length > 0 };
  }).sort((a, b) => b.v - a.v);

  return recs.slice(0, n);
}
/* ---------------- player table helpers ---------------- */
const CAT_COLS = [
  { key: "pts", label: "PTS" }, { key: "trb", label: "REB" }, { key: "ast", label: "AST" },
  { key: "stl", label: "STL" }, { key: "blk", label: "BLK" }, { key: "tpm", label: "3PM" },
  { key: "tov", label: "TOV" }, { key: "fgp", label: "FG%", raw: true }, { key: "ftp", label: "FT%", raw: true },
];

function playerRowHTML(p, opts = {}) {
  const as = p.allstar ? `<span class="as-badge" title="All-Star">${ICONS.star}AS</span>` : "";
  return `
  <tr class="${opts.dim ? "dim" : ""}" data-id="${p.id}">
    <td class="num rk ${p.rank && p.rank <= 3 ? "rk-" + p.rank : ""}">${p.rank ?? "—"}</td>
    <td><div class="player-cell">${avatarMarkup(p)}
      <div><div class="nm"><a href="#/player/${p.id}" style="text-decoration:none;color:inherit">${esc(p.name)}</a> ${injBadge(p)} ${as}</div><div class="meta">${esc(p.teamName || p.team)} · ${p.g} GP</div></div>
    </div></td>
    <td><span class="pos-tag">${esc(p.pos)}</span></td>
    <td class="num">${esc(p.team)}</td>
    <td class="num">${nf(p.pts)}</td><td class="num">${nf(p.trb)}</td><td class="num">${nf(p.ast)}</td>
    <td class="num">${nf(p.stl)}</td><td class="num">${nf(p.blk)}</td><td class="num">${nf(p.tpm)}</td>
    <td class="num">${pctf(p.fgp)}</td><td class="num">${pctf(p.ftp)}</td>
    <td><span class="score-badge ${SCORE_TIER(p.score)}">${nf(p.score)}</span></td>
    ${opts.pick ? `<td><button class="btn btn-primary btn-sm" data-pick="${p.id}">Draft</button></td>` : ""}
  </tr>`;
}

function scoreCell(p) {
  return `<span class="score-badge ${SCORE_TIER(p.score)}">${nf(p.score)}</span>`;
}


function isTeamStar(p) {
  if (!p) return false;
  const roster = players.filter(x => x.team === p.team);
  return roster.length > 0 && roster[0].id === p.id;
}

/* Original PB player glyphs - lightweight symbols for star players' avatars.
   These are our own simple line-art (NOT official player/team logos); any
   player without a glyph falls back to the initials monogram. */
const GLYPHS = {
  wembavi01: { name: "Alien", svg: '<ellipse cx="12" cy="11" rx="6.4" ry="7.6"/><ellipse cx="9.2" cy="10" rx="1.9" ry="3" transform="rotate(-18 9.2 10)"/><ellipse cx="14.8" cy="10" rx="1.9" ry="3" transform="rotate(18 14.8 10)"/><path d="M10 16.5h4"/>' },
  curryst01: { name: "Chef hat", svg: '<path d="M6 13a4 4 0 0 1 .6-7.9A5 5 0 0 1 12 3.2a5 5 0 0 1 5.4 1.9A4 4 0 0 1 18 13v5H6z"/><path d="M9 18v3M12 18v3M15 18v3"/>' },
  jokicni01: { name: "Joker card", svg: '<rect x="5" y="3.5" width="14" height="17" rx="2.4"/><path d="M12 8.2c2.6 2.4 4.4 3.9 4.4 6a2.5 2.5 0 0 1-4.4 1.4 2.5 2.5 0 0 1-4.4-1.4c0-2.1 1.8-3.6 4.4-6z"/>' },
  jamesle01: { name: "Crown", svg: '<path d="M4 17h16l-1.2-9-4 4L12 6l-2.8 6-4-4z"/><path d="M6.5 20h11"/>' },
  doncilu01: { name: "Magic wand", svg: '<path d="M5 19L15 9"/><path d="M16.5 4.5l.9 2 2 .9-2 .9-.9 2-.9-2-2-.9 2-.9z"/><path d="M19.5 12l.6 1.4 1.4.6-1.4.6-.6 1.4-.6-1.4-1.4-.6 1.4-.6z"/>' },
  antetgi01: { name: "Bolt", svg: '<path d="M13 3L5.5 13.5h5L9.5 21l8-11h-5.2z"/>' },
  halibty01: { name: "Clutch target", svg: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.6"/><circle cx="12" cy="12" r="1.2"/>' },
  tatumja01: { name: "The Anomaly", svg: '<circle cx="12" cy="12" r="8.5"/><path d="M8.5 14.5c2-1 5-1 7 0M9 9.5h6"/>' },
  gilgesh01: { name: "Dagger", svg: '<path d="M5 19L19 5"/><path d="M14 5h5v5"/>' },
  edwaran01: { name: "Antidote", svg: '<path d="M8 20L16 4"/><path d="M9 4h7l-3 5"/>' },
  flaggco01: { name: "Flag", svg: '<path d="M7 21V4"/><path d="M7 5c4-2 7 2 11 0v7c-4 2-7-2-11 0"/>' },
  holmgch01: { name: "Twin towers", svg: '<rect x="5" y="5" width="5.5" height="15" rx="1.2"/><rect x="13.5" y="8" width="5.5" height="12" rx="1.2"/>' },
  cunnica01: { name: "Compass", svg: '<circle cx="12" cy="12" r="8.5"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/>' },
  foxde01: { name: "Swerve", svg: '<path d="M4 18c6 0 4-8 10-8"/><path d="M12 6l4 4-5 2"/>' },
  maxeyty01: { name: "Overdrive", svg: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5v4.5l3 2"/>' },
  herroty01: { name: "Heat check", svg: '<path d="M12 3c2 3.5-1 4.5 1.5 7 1.8 1.8 3.5 3.2 3.5 5.5a5 5 0 0 1-10 0c0-2 1-3.5 2-4.5.3 2 1.2 2.7 2.2 3 0-3.5-1.2-6.5 1-11z"/>' },
  murraja01: { name: "Blue arrow", svg: '<path d="M5 17L17 5"/><path d="M10 5h7v7"/><path d="M5 21h14"/>' },
  davisan02: { name: "Brow", svg: '<path d="M5 10c2-4 5-6 7-6s5 2 7 6c-2 1.4-4 2-7 2s-5-.6-7-2z"/><path d="M8 16h8M9.5 19h5"/>' },
  leonaka01: { name: "The Claw", svg: '<path d="M7 4v6M10.5 3.5V11M14 4v7M17.5 5v6"/><path d="M7 10c0 4 2 7 5 7s5-3 5-7"/>' },
  townska01: { name: "Big KAT", svg: '<circle cx="12" cy="9" r="5"/><path d="M4 20c1.5-4 4.5-6 8-6s6.5 2 8 6"/>' },
  barnesc01: { name: "Maple north", svg: '<path d="M12 3l2 3h3l-2 3 1.5 3h-3L12 21l-1.5-9h-3L9 9 7 6h3z"/>' },
  sengual01: { name: "Turkish delight", svg: '<path d="M5 14a7 7 0 0 1 14 0c0 3-2 4-2 6H7c0-2-2-3-2-6z"/><path d="M10 8c1 1 3 1 4 0"/>' },
  clingdo01: { name: "Anchor", svg: '<circle cx="12" cy="6" r="2.4"/><path d="M12 8.4V20M5 14c1 4 4 6 7 6s6-2 7-6M4 12h3M17 12h3"/>' },
  willizi01: { name: "Z-lift", svg: '<path d="M6 5h12l-8 9h8"/><path d="M6 19h12"/>' },
  adebaba01: { name: "Bam wall", svg: '<path d="M4 20V8l4-3 4 3 4-3 4 3v12z"/><path d="M4 14h16M9 14v6M15 14v6"/>' },
  mitchdo01: { name: "Spida web", svg: '<circle cx="12" cy="12" r="2.2"/><path d="M12 3v7M12 14v7M3.5 7.5l6 3M14.5 13.5l6 3M3.5 16.5l6-3M14.5 10.5l6-3"/>' },
  durenja01: { name: "Rim runner", svg: '<circle cx="12" cy="7" r="4.4"/><path d="M12 11.4V21M8 14.5c2.5 1.5 5.5 1.5 8 0"/>' },
  mcdanja02: { name: "Frost", svg: '<path d="M12 3v18M5.5 7l13 10M18.5 7l-13 10"/><path d="M9.8 4.8h4.4"/>' },
};
function playerGlyph(p) {
  if (!p) return null;
  const g = GLYPHS[p.id];
  if (!g) return null;
  return `<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${g.svg}</svg>`;
}

/* deterministic generated avatar: every player gets a distinct monochrome
   line-art icon — curated logos for the well-known players, a unique
   procedural sigil for everyone else. No color, one consistent style. */
function hashNum(str) {
  let h = 2166136261;
  for (const c of String(str || "")) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619) >>> 0; }
  return h >>> 0;
}
function prng(seed) {
  return function () {
    seed = (seed + 0x6D2B79F5) >>> 0;
    let t = seed;
    t = Math.imul(t ^ t >>> 15, t | 1);
    t ^= t + Math.imul(t ^ t >>> 7, t | 61);
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}
function sigilOf(p) {
  const rnd = prng(hashNum((p?.name || "") + "|" + (p?.team || "")));
  const n = 3 + Math.floor(rnd() * 5);
  const rot = rnd() * Math.PI * 2;
  const style = Math.floor(rnd() * 4);
  const pts = [];
  for (let i = 0; i < n; i++) {
    const a = rot + (i / n) * Math.PI * 2;
    const r = 6.2 + rnd() * 3.8;
    pts.push([12 + Math.cos(a) * r, 12 + Math.sin(a) * r]);
  }
  const P = (q) => q[0].toFixed(2) + " " + q[1].toFixed(2);
  const poly = "M" + pts.map(P).join("L") + "Z";
  let art = "";
  if (style === 0) art = `<path d="${poly}"/><circle cx="${pts[0][0].toFixed(2)}" cy="${pts[0][1].toFixed(2)}" r="1.3"/>`;
  else if (style === 1) {
    let d = "M" + P(pts[0]);
    for (let i = 2; i < n + 2; i += 2) d += "L" + P(pts[i % n]);
    art = `<path d="${d}Z"/>`;
  } else if (style === 2) art = `<path d="${poly}"/><circle cx="12" cy="12" r="9.4"/>`;
  else art = `<circle cx="12" cy="12" r="1.4"/>` + pts.map(q => `<path d="M12 12L${P(q)}"/>`).join("");
  return art;
}
function playerIconArt(p) {
  const g = p && GLYPHS[p.id];
  const art = g ? g.svg : sigilOf(p);
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${art}</svg>`;
}
function avatarArt(p) {
  return `<svg viewBox="0 0 48 48" aria-hidden="true" preserveAspectRatio="xMidYMid slice">
    <rect width="48" height="48" fill="#242e40"/>
    <circle cx="24" cy="24" r="21" fill="none" stroke="rgba(255,255,255,.22)" stroke-width="1.4"/>
    <svg viewBox="0 0 24 24" x="9" y="9" width="30" height="30" fill="none" stroke="#e9eef9" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p && GLYPHS[p.id] ? GLYPHS[p.id].svg : sigilOf(p)}</svg>
  </svg>`;
}
function avatarMarkup(p, opts = {}) {
  const cls = `avatar ${(p.allstar || opts.star) ? "as" : ""}${opts.star ? " pb-star" : ""}`;
  const label = `${p?.name || ""}${opts.star ? " (team star)" : ""}`;
  return `<div class="${cls}" title="${esc(label)}" ${opts.star ? `aria-label="${esc(label)}, team star"` : `aria-label="${esc(label)}"`}>${avatarArt(p)}</div>`;
}

/* ---- 5s auto-refresh manager (visibility-aware, no duplicate work) ---- */
let autoRefreshTimer = null;
let pageRefresh = null;   // per-view refresh fn (network polls)
function setupAutoRefresh() {
  if (autoRefreshTimer) { clearInterval(autoRefreshTimer); autoRefreshTimer = null; }
  autoRefreshTimer = setInterval(() => {
    if (document.hidden) return;              // no background requests
    if (typeof pageRefresh === "function") {
      try { pageRefresh(); } catch { /* refresh failures are non-fatal */ }
    }
  }, 5000);
}

/* ---- dataset auto-update (no manual reload needed) ----
   Prefers server push over SSE (served by scripts/serve_app.py);
   falls back to polling the tiny fingerprint file on any static host.
   When the pipeline publishes new data, the fresh dataset is hot-swapped
   into the running page and the current view re-renders — no reload. */
const DataSync = {
  booted: window.PB_DATA.generatedAt || "",
  fallbackTimer: null, sse: null, checking: false,
  init() {
    this.renderStatus();
    /* ?nosse=1 → skip the push stream (testing on static hosts, probes) */
    const noSSE = /[?&]nosse=1/.test(location.search);
    if (!("EventSource" in window) || noSSE) { this.mode = "poll"; this.renderStatus(); return this.poll(); }
    try {
      this.sse = new EventSource("/events");
      this.sse.addEventListener("data", () => this.check());
      this.sse.onerror = () => {
        if (this.sse) this.sse.close();
        this.sse = null;
        if (this.fallbackTimer) { clearInterval(this.fallbackTimer); this.fallbackTimer = null; }
        this.mode = "poll";
        this.renderStatus();
        this.poll();   // no push server (static hosting) → 60s fingerprint polling
      };
    } catch { this.mode = "poll"; this.renderStatus(); this.poll(); }
    this.poll();         // safety net even with push: a slow check catches anything missed
  },
  poll() {
    if (this.fallbackTimer) return;
    const ms = this.mode === "live" ? 300000 : 60000;
    this.fallbackTimer = setInterval(() => { if (!document.hidden) this.check(); }, ms);
  },
  mode: "live",
  renderStatus() {
    const el = document.getElementById("syncStatus");
    if (!el) return;
    const applied = store.get("applied", null);
    el.textContent = this.mode === "live"
      ? (applied ? `Live push on · applied ${applied.slice(11, 16)}` : "Live push on")
      : (applied ? `Auto-check on · applied ${applied.slice(11, 16)}` : "Auto-check on");
  },
  /* swap a fresh dataset into the running page without reloading */
  async apply(f) {
    const r = await fetch("data/data.json?t=" + Date.now(), { cache: "no-store" });
    if (!r.ok) throw new Error("data.json fetch failed");
    const d = await r.json();
    // only swap when the payload matches the fingerprint we reacted to —
    // if the pipeline is mid-publish, bail and let the next tick retry
    if (!d.generatedAt || d.generatedAt !== f.generatedAt) return;
    if (!Array.isArray(d.players) || !Array.isArray(d.teams)) return;
    window.PB_DATA = d;
    players = d.players;
    teams = d.teams;
    season = d.season;
    published = d.published;
    this.booted = d.generatedAt;
    store.set("applied", d.generatedAt);
    this.renderStatus();
    toast("Fresh data applied — page updated in place", "ok");
    // re-render the current view so every number on screen is the new one
    const y = window.scrollY;
    navigate();
    setTimeout(() => window.scrollTo(0, y), 60);   // keep the reader's place
  },
  async check() {
    if (this.checking) return;
    this.checking = true;
    try {
      const r = await fetch("data/fingerprint.json?t=" + Date.now(), { cache: "no-store" });
      if (!r.ok) return;
      const f = await r.json();
      const applied = store.get("applied", null);
      // apply each new fingerprint at most once, and only a strictly newer one
      if (f.generatedAt && f.generatedAt > this.booted && f.generatedAt !== applied) {
        try {
          await this.apply(f);          // in-place hot-swap
        } catch {
          // hot-swap unavailable (offline fetch, mid-publish mismatch) →
          // fall back to the original behavior: reload once the toast shows
          store.set("applied", f.generatedAt);
          toast("Fresh data published — updating…", "ok");
          setTimeout(() => location.reload(), 1200);
        }
      }
    } catch { /* offline — next tick retries */ }
    finally { this.checking = false; }
  },
};


/* ================================================================
   ROUTER
   ================================================================ */
const ROUTES = { home: renderHome, players: renderPlayers, draft: renderDraft, team: renderTeam, teams: renderTeams, player: renderPlayer, compare: renderCompare, glossary: renderGlossary, auth: renderAuthChooser, schedule: renderSchedule, game: renderGameBoard, teaminfo: renderTeamInfo, legal: renderLegal, legends: renderLegends };

let pageCleanup = null;
function navigate() {
  const hash = (location.hash || "#/home").replace(/^#\/?/, "") || "home";
  const parts = hash.split("/");
  const route = parts[0];
  const arg = parts.slice(1).join("/");
  const view = ROUTES[route] || renderHome;
  if (typeof pageCleanup === "function") { try { pageCleanup(); } catch { /* ignore */ } pageCleanup = null; }
  pageRefresh = null;
  gameStop();
  $("#main").innerHTML = `<div class="page skeleton-loading"><div><div class="ring"></div><div>Loading…</div></div></div>`;
  requestAnimationFrame(() => {
    view(route, arg);
    $$(".nav-link, .nav-cta, .nav-legend").forEach(a => a.classList.toggle("active", a.dataset.nav === route || (route === "player" && a.dataset.nav === "players")));
    $("#main").focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: "instant" in window ? "instant" : "auto" });
  });
}
window.addEventListener("hashchange", navigate);

/* ---------------- mobile nav menu ---------------- */
const NavMenu = {
  init() {
    const t = $("#navToggle"), nav = $("#mainNav"), bd = $("#navBackdrop");
    if (!t || !nav || !bd) return;
    const close = () => {
      nav.classList.remove("open");
      bd.classList.remove("show");
      t.classList.remove("open");
      t.setAttribute("aria-expanded", "false");
    };
    t.addEventListener("click", () => {
      const open = nav.classList.toggle("open");
      bd.classList.toggle("show", open);
      t.classList.toggle("open", open);
      t.setAttribute("aria-expanded", String(open));
    });
    bd.addEventListener("click", close);
    nav.addEventListener("click", (e) => { if (e.target.closest("a")) close(); });
    window.addEventListener("hashchange", close);
    window.addEventListener("resize", () => { if (window.innerWidth > 760) close(); });
  },
};
NavMenu.init();

/* ================================================================
   HOME
   ================================================================ */
function renderHome() {
  const u = Auth.user();
  const topPlayers = players.slice(0, 3);
  $("#main").innerHTML = `
  <div class="page">
    <section class="hero">
      <div>
        <span class="hero-badge"><span class="dot"></span>Season ${SEASON_LABEL(season)} — live NBA data</span>
        <h1>Welcome to <span class="grad">Project Basketball</span></h1>
        <p class="lead">Draft help, meta data and progress tracking for your fantasy league — powered by ${RANKED().length} ranked players (${TRACKED_COUNT()} tracked) and updated with every patch. Search, compare, and let the AI flag what the raw stats won't tell you.</p>
        <div class="hero-actions">
          ${u ? `<a class="btn btn-primary btn-xl" href="#/draft">${ICONS.ball} Start Draft</a>
                 <a class="btn btn-ghost btn-xl" href="#/schedule">Upcoming Matchups</a>
                 <a class="btn btn-ghost btn-xl" href="#/players">${ICONS.chart} Browse Players</a>`
              : `<a class="btn btn-primary btn-xl" href="#/auth">${ICONS.ball} Sign Up / Log In</a>
                 <a class="btn btn-ghost btn-xl" href="#/schedule">Upcoming Matchups</a>`}
        </div>
      </div>
      <div class="hero-art"><img src="assets/logo.png" alt="Project Basketball logo" /></div>
    </section>

    <div class="stat-strip">
      <div class="stat-chip"><div class="k">Players ranked</div><div class="v orange">${RANKED().length}</div>
        <div class="k" style="margin-top:4px;font-size:.66rem">${TRACKED_COUNT()} players tracked across all NBA rosters</div></div>
      <div class="stat-chip"><div class="k">NBA teams</div><div class="v">${teams.length}</div></div>
      <div class="stat-chip"><div class="k">Stat categories</div><div class="v">9 CATS</div></div>
      <div class="stat-chip"><div class="k">Last updated</div><div class="v" style="font-size:1rem">${esc(published)}</div></div>
    </div>

    <div class="feature-grid">
      <div class="feature"><div class="ico">${ICONS.search}</div><h3>Player Database</h3><p>Search by name, team or position. Sort by any stat and see every player's PB Score and overall rank.</p></div>
      <div class="feature"><div class="ico">${ICONS.ai}</div><h3>AI Recommendations</h3><p>Draft-time advice that weighs positional scarcity — sometimes the top center beats the guard with better raw stats.</p></div>
      <div class="feature"><div class="ico">${ICONS.users}</div><h3>Live Draft Room</h3><p>Record every real manager's pick as it happens — PB re-ranks your best options on the clock. It never drafts for anyone.</p></div>
      <div class="feature"><div class="ico">${ICONS.shield}</div><h3>Progress Tracking</h3><p>Your roster, compared to the overall field, with a recap of what to do next.</p></div>
    </div>

    <section style="margin-top:26px">
      <div class="page-head"><h2 class="page-title">Top of the <span class="accent">Board</span></h2><a class="btn btn-ghost btn-sm" href="#/players">See all ${RANKED().length} →</a></div>
      <div class="table-scroll">
        <table>
          <thead><tr><th>#</th><th>Player</th><th>Pos</th><th>Team</th><th>PTS</th><th>REB</th><th>AST</th><th>Score</th></tr></thead>
          <tbody>${topPlayers.map(p => `
            <tr><td class="num rk rk-${p.rank}">${p.rank}</td>
            <td><div class="player-cell">${avatarMarkup(p)}<div><div class="nm"><a href="#/player/${p.id}" style="text-decoration:none;color:inherit">${esc(p.name)}</a> ${injBadge(p)}</div><div class="meta">${esc(p.team)} · ${esc(p.pos)}</div></div></div></td>
            <td><span class="pos-tag">${esc(p.pos)}</span></td><td class="num">${esc(p.team)}</td>
            <td class="num">${nf(p.pts)}</td><td class="num">${nf(p.trb)}</td><td class="num">${nf(p.ast)}</td>
            <td>${scoreCell(p)}</td></tr>`).join("")}</tbody>
        </table>
      </div>
    </section>
  </div>`;
}

/* ================================================================
   PLAYERS
   ================================================================ */
const PState = { q: "", pos: "ALL", team: "ALL", sort: "rank", dir: "asc", shown: 50 };

function filteredPlayers() {
  const q = PState.q.trim().toLowerCase();
  let list = players.filter(p => {
    if (q && !(`${p.name} ${playerNickText(p)} ${p.team} ${p.teamName} ${p.pos}`.toLowerCase().includes(q))) return false;
    if (PState.pos === "INJ") { if (!p.inj) return false; }
    else if (PState.pos !== "ALL" && !p.pos.includes(PState.pos)) return false;
    if (PState.team !== "ALL" && p.team !== PState.team) return false;
    return true;
  });
  const dir = PState.dir === "asc" ? 1 : -1;
  const k = PState.sort;
  list.sort((a, b) => {
    const av = a[k], bv = b[k];
    if (av == null) return 1; if (bv == null) return -1;
    if (typeof av === "string") return dir * av.localeCompare(bv);
    return dir * (av - bv);
  });
  return list;
}

function renderPlayers(_r, arg) {
  if (arg) PState.q = decodeURIComponent(arg).replace(/\+/g, " ").trim();
  $("#main").innerHTML = `
  <div class="page">
    <div class="page-head">
      <div><h1 class="page-title">Player <span class="accent">Database</span></h1>
      <p class="page-sub">Season ${SEASON_LABEL(season)} per-game stats (live, season-to-date) · PB Score ranking · search by name, nickname, team or position.</p></div>
    </div>
    <div class="controls">
      <div class="search-wrap">${ICONS.search}<input class="input" id="pQ" placeholder="Search name, nickname, team or position…" value="${esc(PState.q)}" /></div>
      <div id="pTeamDD" aria-label="Team filter"></div>
      <div class="chip-row" id="pPos">
        ${["ALL", "PG", "SG", "SF", "PF", "C", "INJ"].map(x => `<button class="chip ${PState.pos === x ? "active" : ""}" data-pos="${x}" ${x === "INJ" ? `title="Only injured / limited-availability players"` : ""}>${x === "ALL" ? "All" : x === "INJ" ? "Injured" : x}</button>`).join("")}
      </div>
      <span class="count-pill" id="pCount"></span>
    </div>
    <div class="table-scroll">
      <table id="pTable">
        <thead><tr>
          <th data-sort="rank">#</th><th data-sort="name">Player</th><th data-sort="pos">Pos</th><th data-sort="team">Team</th>
          ${CAT_COLS.map(c => `<th data-sort="${c.key}">${c.label}</th>`).join("")}
          <th data-sort="score">Score</th><th data-sort="usg">USG</th>
        </tr></thead>
        <tbody id="pBody"></tbody>
      </table>
      <div style="padding:14px;text-align:center;border-top:1px solid var(--line)">
        <button class="btn btn-ghost btn-sm" id="pMore">Show more</button>
      </div>
    </div>
  </div>`;

  const paint = () => {
    const list = filteredPlayers();
    $("#pCount").textContent = `${list.length} players`;
    const view = list.slice(0, PState.shown);
    $("#pBody").innerHTML = view.length
      ? view.map(p => playerRowHTML(p)).join("")
      : `<tr><td colspan="14"><div class="empty-state"><div class="big">🏀</div><h3>No players match</h3><p>Try clearing the search or filters — the season is young, some players may have logged few games.</p></div></td></tr>`;
    $("#pMore").style.display = list.length > PState.shown ? "" : "none";
    $$("#pTable thead th[data-sort]").forEach(th => {
      const active = th.dataset.sort === PState.sort;
      th.classList.toggle("sorted", active);
      th.innerHTML = th.innerHTML.replace(/ <span class="arrow">.*<\/span>$/, "");
      if (active) th.innerHTML += ` <span class="arrow">${PState.dir === "asc" ? "▲" : "▼"}</span>`;
    });
  };

  $("#pQ").addEventListener("input", debounce(e => { PState.q = e.target.value; PState.shown = 50; paint(); }));
  makeDropdown($("#pTeamDD"), {
    value: PState.team,
    placeholder: "All teams",
    options: [{ value: "ALL", label: "All teams" }, ...teams.slice().sort((a, b) => a.name.localeCompare(b.name)).map(t => ({ value: t.abbr, label: t.name }))],
    onChange: (v) => { PState.team = v; PState.shown = 50; paint(); },
  });
  $("#pPos").addEventListener("click", e => {
    const b = e.target.closest("[data-pos]"); if (!b) return;
    PState.pos = b.dataset.pos; PState.shown = 50;
    $$("#pPos .chip").forEach(c => c.classList.toggle("active", c === b));
    paint();
  });
  $("#pTable thead").addEventListener("click", e => {
    const th = e.target.closest("th[data-sort]"); if (!th) return;
    const k = th.dataset.sort;
    if (PState.sort === k) PState.dir = PState.dir === "asc" ? "desc" : "asc";
    else { PState.sort = k; PState.dir = (k === "rank" || k === "name") ? "asc" : "desc"; }
    paint();
  });
  $("#pMore").addEventListener("click", () => { PState.shown += 50; paint(); });
  paint();
}

/* ================================================================
   DRAFT ROOM — fantasy basketball mock-draft assistant
   Standard league: PG·SG·SF·PF·C + 3 UTIL, snake draft, configurable
   league size / draft order / rounds / scoring. Record real managers'
   picks manually or let AI league-mates autopick.
   ================================================================ */
const DRAFT_SLOT_PRESET = [...STARTER_SLOTS, "UTIL", "UTIL", "UTIL"];
const MAX_TEAM_PLAYERS = 10; // hard cap: at most 10 drafted players per team
const LEAGUE_FORMATS = {
  h2h: "Head-to-Head — weekly 9-category matchups (PTS REB AST STL BLK TOV 3PM FG% FT%)",
  high: "High Score — cumulative points: PTS + REB×1.2 + AST×1.5 + STL×3 + BLK×3 + 3PM − TOV",
};
/* scoring mode for a draft state: H2H uses 9-cat, High Score uses points */
function scoreModeOf(d) { return d.format === "high" ? "pts" : "cat"; }

function renderDraft() {
  const d = Draft.get();
  if (d && !d.done) return renderDraftLive();
  if (d && d.done) return renderDraftDone();
  return renderDraftConfig();
}

/* ---------------- setup ---------------- */
const LEAGUE_TEAMS = 10;    // fixed: exactly 10 managers
const LEAGUE_ROUNDS = 10;   // fixed: exactly 10 drafted players per team

function renderDraftConfig() {
  const cfg = { pos: 3, format: "h2h" };
  $("#main").innerHTML = `
  <div class="page">
    <div class="page-head">
      <div><h1 class="page-title">Draft <span class="accent">Room</span></h1>
      <p class="page-sub">Track your real fantasy league: 10 teams, snake draft, 5 position slots + 3 UTIL + 2 bench (10 players each). Enter every manager's actual picks as they happen — PB ranks your best options on the clock.</p></div>
    </div>

    <div class="draft-config">
      <div class="config-card"><div class="lbl">League size — fixed</div>
        <div class="roster-preview" style="margin:0"><span class="slot-chip filled">10 teams</span></div>
      </div>
      <div class="config-card"><div class="lbl">Your draft slot</div>
        <div class="seg" id="segPos"></div>
      </div>
      <div class="config-card"><div class="lbl">Rounds — fixed</div>
        <div class="roster-preview" style="margin:0"><span class="slot-chip filled">10 rounds · 10 players per team</span></div>
      </div>
      <div class="config-card"><div class="lbl">League</div>
        <div class="seg" id="segFormat">
          <button data-v="h2h" class="active" title="${LEAGUE_FORMATS.h2h}">Head-to-Head</button>
          <button data-v="high" title="${LEAGUE_FORMATS.high}">High Score</button>
        </div>
      </div>
    </div>

    <div class="card card-pad" style="margin-top:16px">
      <h3 class="card-title">${ICONS.users} Roster format (standard — tap a slot type to see eligibility)</h3>
      <div class="roster-preview" id="rosterPreview"></div>
      <p style="color:var(--text-faint);font-size:.8rem;margin:10px 0 0">Eligibility derived from each player's listed position + height (multi-position players qualify for every listed slot). Utility spots accept anyone.</p>
    </div>

    <div class="card card-pad" style="margin-top:14px">
      <h3 class="card-title">${ICONS.chart} Draft order preview</h3>
      <div class="roster-preview" id="orderPreview" style="margin-top:10px"></div>
    </div>

    <div style="margin-top:18px;display:flex;gap:12px;flex-wrap:wrap;align-items:center">
      <button class="btn btn-primary btn-xl" id="startDraft">${ICONS.ball} START DRAFT</button>
      <span class="count-pill" id="pickCount"></span>
    </div>
  </div>`;

  let pos = 3;
  const seg = (id, cb) => $(id).addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b) return;
    $$(id + " button").forEach(x => x.classList.toggle("active", x === b));
    cb(b.dataset.v === "h2h" || b.dataset.v === "high" ? b.dataset.v : +b.dataset.v);
  });
  const paint = () => {
    $("#segPos").innerHTML = Array.from({ length: LEAGUE_TEAMS }, (_, i) => `<button data-v="${i + 1}" ${i + 1 === pos ? "class=active" : ""}>${i + 1}</button>`).join("");
    $("#rosterPreview").innerHTML = DRAFT_SLOT_PRESET.map(s => `<span class="slot-chip">${s}</span>`).join("") +
      `<span class="slot-chip">+${LEAGUE_ROUNDS - 8} bench</span>`;
    $("#orderPreview").innerHTML = Array.from({ length: LEAGUE_TEAMS }, (_, i) =>
      `<span class="slot-chip ${i === pos - 1 ? "filled" : ""}">${i + 1}. ${i === pos - 1 ? "YOU" : esc(aiName(i))}</span>`).join("");
    $("#pickCount").textContent = `${LEAGUE_TEAMS * LEAGUE_ROUNDS} total picks · ${LEAGUE_ROUNDS} rounds · 10 players per team`;
  };
  $("#segPos").addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b) return;
    pos = +b.dataset.v;
    $$("#segPos button").forEach(x => x.classList.toggle("active", x === b));
    paint();
  });
  seg("#segFormat", v => { cfg.format = v; });
  paint();

  $("#startDraft").onclick = () => {
    Draft.reset();
    Draft.set({
      nTeams: LEAGUE_TEAMS, myPos: pos, rounds: LEAGUE_ROUNDS,
      format: cfg.format,
      autopick: Array.from({ length: LEAGUE_TEAMS }, (_, i) => "manual"),
      picks: [], done: false, started: Date.now(),
    });
    toast(`Draft started — 10 teams, ${LEAGUE_ROUNDS} rounds (${cfg.format === "h2h" ? "Head-to-Head" : "High Score"}), you pick #${pos}`);
    renderDraftLive();
  };
}

/* ---------------- live draft ---------------- */
function teamLabel(d, i) {
  return i === d.myPos - 1 ? "YOU" : aiName(i, d.nTeams);
}

function renderDraftLive() {
  const d = Draft.get();
  const total = d.nTeams * d.rounds;
  $("#main").innerHTML = `
  <div class="page">
    <div class="draft-grid">
      <div style="min-width:0">
        <div class="card" style="margin-bottom:16px">
          <div class="draft-board-head">
            <div class="draft-status" id="draftStatus"></div>
            <div class="draft-toolbar">
              <button class="btn btn-ghost btn-sm" id="dUndo" title="Undo the last pick (manager misclicks)">Undo</button>
              <button class="btn btn-ghost btn-sm" id="dReset">Reset</button>
            </div>
          </div>
          <div style="padding:12px 16px;border-bottom:1px solid var(--line)">
            <div class="search-wrap">${ICONS.search}<input class="input" id="dQ" placeholder="${'Search available player — then press Enter'}" /></div>
            <div id="dSearchResults" style="margin-top:8px"></div>
          </div>
          <div class="pick-grid" id="pickGrid"></div>
        </div>
        <div class="card card-pad">
          <h3 class="card-title">${ICONS.chart} Recent picks</h3>
          <div id="recentPicks" style="margin-top:10px;display:flex;flex-direction:column;gap:6px"></div>
        </div>
      </div>

      <aside class="reco-panel">
        <div id="needsCard"></div>
        <div id="recoCard"></div>
        <div id="availCard"></div>
      </aside>
    </div>
  </div>`;

  $("#dReset").onclick = () => {
    if (!confirm("Reset this draft and return to setup?")) return;
    Draft.reset(); renderDraftConfig(); toast("Draft reset");
  };
  $("#dUndo").onclick = () => {
    const dd = Draft.get();
    if (!dd.picks.length) return;
    const last = dd.picks.pop();
    Draft.set(dd);
    toast(`Undo — ${last.p ? last.p.name : "pick"} returned to the pool`, "warn");
    paintAll();
    advance();
  };

  $("#dQ").addEventListener("input", debounce(() => paintSearch()));

  const paintAll = () => {
    const dd = Draft.get();
    if (!dd || !document.getElementById("draftStatus")) return;
    paintStatus(dd);
    paintBoard(dd);
    paintNeeds(dd);
    paintReco(dd);
    paintAvail(dd);
    paintRecent(dd);
    paintSearch();
  };

  const paintStatus = (dd) => {
    const cur = teamForPick(dd.picks.length + 1, dd.nTeams);
    const isUser = cur === dd.myPos - 1;
    const el = $("#draftStatus");
    if (dd.picks.length >= total) {
      el.innerHTML = `Draft complete — <span class="rd">${dd.rounds} rounds</span>`;
    } else if (isUser) {
      el.innerHTML = `Round <span class="rd">${Math.floor(dd.picks.length / dd.nTeams) + 1}</span> · Pick <span class="rd">${(dd.picks.length % dd.nTeams) + 1}</span> — <b style="color:var(--green)">YOU'RE ON THE CLOCK</b>`;
    } else {
      el.innerHTML = `Round <span class="rd">${Math.floor(dd.picks.length / dd.nTeams) + 1}</span> · <b style="color:var(--orange-2)">Record the pick for ${esc(aiName(cur))}</b>`;
    }
  };

  const paintBoard = (dd) => {
    const cols = Array.from({ length: dd.nTeams }, () => []);
    dd.picks.forEach(pk => cols[pk.teamIdx].push(pk));
    $("#pickGrid").innerHTML = cols.map((col, ti) => `
      <div class="pick-col">
        <div class="pick-col-head ${ti === dd.myPos - 1 ? "me" : ""}" title="${esc(teamLabel(dd, ti))}">${esc(ti === dd.myPos - 1 ? "YOU" : aiName(ti))}</div>
        ${Array.from({ length: dd.rounds }, (_, r) => {
          const pk = col.find(x => x.round === r);
          const rowIdx = r * dd.nTeams + (r % 2 === 0 ? ti : dd.nTeams - 1 - ti) + 1;
          return pk
            ? `<div class="pick-cell filled ${pk.teamIdx === dd.myPos - 1 ? "me" : ""}" title="${esc(pk.p.name)} · ${esc(pk.slot || "BEN")}"><span class="num">${rowIdx}</span><span class="px">${esc(pk.p.name)}</span><span class="sc">${esc(pk.slot || "BEN")}</span></div>`
            : `<div class="pick-cell"><span class="num">${rowIdx}</span></div>`;
        }).join("")}
      </div>`).join("");
  };

  const paintNeeds = (dd) => {
    const rs = rostersOf(dd);
    const r = rs[dd.myPos - 1];
    const needs = emptyStarterSlots(r);
    const benchLeft = Math.max(0, dd.rounds - 8 - r.BEN.length);
    $("#needsCard").innerHTML = `
      <div class="card reco-card">
        <div class="head">${ICONS.users}<span class="card-title" style="margin:0">Your remaining needs</span></div>
        <div class="roster-preview" style="margin-top:8px">
          ${STARTER_SLOTS.map(s => `<span class="slot-chip ${r[s] ? "filled" : ""}" title="${r[s] ? esc(r[s].name) : "empty"}">${s}${r[s] ? " ✓" : ""}</span>`).join("")}
          ${["U0", "U1", "U2"].filter(k => !r[k]).map(() => `<span class="slot-chip">UTIL</span>`).join("")}
          ${Array.from({ length: benchLeft }, () => `<span class="slot-chip">BEN</span>`).join("")}
        </div>
        <div class="reco-note">${needs.length
          ? `Still need: <b>${[...new Set(needs)].join(", ")}</b>. ${dd.rounds - dd.picks.filter(pk => pk.teamIdx === dd.myPos - 1).length} picks left for you.`
          : `All starter slots filled — go best available / bench upside.`}</div>
      </div>`;
  };

  const paintReco = (dd) => {
    const cur = teamForPick(dd.picks.length + 1, dd.nTeams);
    const isUserTurn = cur === dd.myPos - 1 && dd.picks.length < total;
    const recs = recEngine(dd, isUserTurn ? dd.myPos - 1 : dd.myPos - 1, 5);
    $("#recoCard").innerHTML = `
      <div class="card reco-card">
        <div class="head">${ICONS.ai}<span class="card-title" style="margin:0">AI Recommendations ${isUserTurn ? '<span class="pos-tag" style="margin-left:auto">your pick</span>' : ""}</span></div>
        ${recs.map((rec, i) => `
          <div class="reco-item">
            <span class="rk">${i + 1}</span>
            <div class="who">
              <div class="nm"><a href="#/player/${rec.p.id}" style="color:inherit;text-decoration:none">${esc(rec.p.name)}</a> ${injBadge(rec.p)}</div>
              <div class="why">${rec.why.map((w) => esc(w)).join(" · ")}</div>
            </div>
            <span class="score-badge ${SCORE_TIER(rec.p.score)}">${nf(rec.p.score)}</span>
          </div>`).join("")}
        <div class="reco-note">${isUserTurn ? "You're on the clock — this ranking accounts for your empty slots, positional scarcity and every pick already recorded." : `Next pick belongs to ${esc(teamLabel(dd, cur))} — record it with the search above; advice re-ranks instantly after it.`}</div>
        <div class="reco-explain">
          <b>How these recommendations work.</b> Every available player starts with a projected value from his season per-game stats (Head-to-Head 9-cat or High Score format). That base is then adjusted: <b>+</b> for filling one of your empty starter slots, <b>+</b> when his position is scarce among the top available players, <b>+</b> when the next player at his position drops sharply in value (take him before the tier ends), and <b>+</b> for repairing your roster's weakest category. <b>−</b> for injury risk, small tracked samples and age-decline risk. The list is ordered by that adjusted value, and each entry names the exact reasons it earned its spot — strengths, recent form, roster fit and draft strategy.
        </div>
      </div>`;
    $$("#recoCard .reco-item").forEach((el, i) => {
      el.onclick = () => { /* click = quick view profile */ location.hash = `#/player/${recs[i].p.id}`; };
    });
  };

  const paintAvail = (dd) => {
    const pool = availablePlayers().sort((a, b) => scoreOf(b, scoreModeOf(dd)) - scoreOf(a, scoreModeOf(dd)));
    $("#availCard").innerHTML = `
      <div class="card reco-card">
        <div class="head">${ICONS.chart}<span class="card-title" style="margin:0">Best available</span>
          <span class="count-pill" style="margin-left:auto">${pool.length} left</span></div>
        ${pool.slice(0, 8).map((p, i) => `
          <div class="reco-item">
            <span class="rk">${i + 1}</span>
            <div class="who"><div class="nm">${esc(p.name)} ${injBadge(p)}</div><div class="why">${esc(slotsOf(p).join("/"))} · ${esc(p.pos)} · ${esc(p.team)}</div></div>
            ${scoreCell(p)}
          </div>`).join("")}
        ${!pool.length ? `<div class="picker-empty" style="padding:14px">Pool empty.</div>` : ""}
      </div>`;
  };

  const paintRecent = (dd) => {
    $("#recentPicks").innerHTML = dd.picks.slice(-6).reverse().map(pk => {
      const idx = dd.picks.indexOf(pk);
      return `<div class="reco-item"><span class="rk">#${idx + 1}</span>
        <div class="who"><div class="nm">${esc(pk.p.name)}</div><div class="why">${esc(pk.teamIdx === dd.myPos - 1 ? "YOU" : aiName(pk.teamIdx))} · R${Math.floor(idx / dd.nTeams) + 1} · ${esc(pk.slot || "BEN")}</div></div>
        ${scoreCell(pk.p)}</div>`;
    }).join("") || `<div class="picker-empty" style="padding:14px">The board is fresh — first pick incoming.</div>`;
  };

  const paintSearch = () => {
    const box = document.getElementById("dSearchResults");
    if (!box) return;
    const dd = Draft.get();
    const q = $("#dQ").value.trim().toLowerCase();
    if (!q) { box.innerHTML = ""; return; }
    const cur = teamForPick(dd.picks.length + 1, dd.nTeams);
    const isUser = cur === dd.myPos - 1;
    const actionLabel = isUser ? "DRAFT" : "RECORD";
    const pool = availablePlayers()
      .filter(p => `${p.name} ${p.team} ${p.pos}`.toLowerCase().includes(q))
      .sort((a, b) => scoreOf(b, scoreModeOf(dd)) - scoreOf(a, scoreModeOf(dd))).slice(0, 6);
    box.innerHTML = pool.length ? pool.map(p => `
      <div class="reco-item">
        <div class="who"><div class="nm">${esc(p.name)} ${injBadge(p)}</div><div class="why">${esc(slotsOf(p).join("/"))} · ${esc(p.team)} · rank #${p.rank}</div></div>
        ${scoreCell(p)}
        ${actionLabel ? `<button class="btn btn-primary btn-sm" data-spid="${p.id}">${actionLabel}</button>` : `<a class="btn btn-ghost btn-sm" href="#/player/${p.id}">Profile</a>`}
      </div>`).join("")
      : `<div class="picker-empty" style="padding:12px">No available match.</div>`;
    $$("[data-spid]", box).forEach(b => b.onclick = () => { $("#dQ").value = ""; makePick(b.dataset.spid); });
  };

  const finishCheck = () => {
    const dd = Draft.get();
    if (dd.picks.length >= total) {
      dd.done = true; Draft.set(dd);
      toast("Draft complete! Check My Team for your recap.", "warn");
      setTimeout(() => { location.hash = "#/team"; }, 800);
      return true;
    }
    return false;
  };

  const makePick = (pid) => {
    const dd = Draft.get();
    if (dd.done) return;
    const cur = teamForPick(dd.picks.length + 1, dd.nTeams);
    const isUser = cur === dd.myPos - 1;
    const p = players.find(x => x.id === pid);
    if (!p) { toast("Player not found in season data", "err"); return; }
    if (draftedIds().has(pid)) { toast("Already drafted — pick someone else", "err"); return; }
    dd.picks.push({ overall: dd.picks.length + 1, round: Math.floor(dd.picks.length / dd.nTeams), teamIdx: cur, pid: p.id, p, byUser: isUser });
    Draft.set(dd);
    toast(`${isUser ? "You drafted" : "Recorded"} ${p.name} (R${Math.floor(dd.picks.length / dd.nTeams) + 1})`);
    if (finishCheck()) return;
    paintAll();
    advance();
  };

  /* No simulated drafting: every pick (yours and every other manager's) is entered
     by a real person. advance() only refreshes the view after a recorded pick. */
  const advance = () => {
    const dd = Draft.get();
    if (!dd || dd.done || !document.getElementById("draftStatus")) return;
    if (finishCheck()) return;
    paintAll();
  };

  /* legacy states: ensure round fields + enforce the 10-player team cap */
  const dd0 = Draft.get();
  if (dd0.rounds > MAX_TEAM_PLAYERS) { dd0.rounds = MAX_TEAM_PLAYERS; }
  if (!dd0.format) dd0.format = "h2h";
  dd0.picks.forEach(pk => { if (pk.round == null) pk.round = Math.floor((pk.overall - 1) / dd0.nTeams); });
  Draft.set(dd0);

  paintAll();
  advance();
}

/* ---------------- draft recap ---------------- */
function renderDraftDone() {
  const d = Draft.get();
  const mine = d.picks.filter(pk => pk.teamIdx === d.myPos - 1);
  $("#main").innerHTML = `
  <div class="page">
    <div class="page-head">
      <div><h1 class="page-title">Draft <span class="accent">Recap</span></h1>
      <p class="page-sub">${mine.length} players on your roster. Open My Team for the score breakdown, or run a new mock.</p></div>
      <div style="display:flex;gap:10px">
        <button class="btn btn-primary" id="dAgain">${ICONS.ball} New Draft</button>
        <a class="btn btn-ghost" href="#/team">My Team →</a>
      </div>
    </div>
    <div class="table-scroll"><table><thead><tr><th>Pick</th><th>Slot</th><th>Player</th><th>Pos</th><th>Team</th><th>Score</th></tr></thead>
    <tbody>${mine.map(pk => `
      <tr><td class="num rk">R${pk.round + 1}</td><td class="num">${esc(pk.slot || "BEN")}</td>
      <td><div class="player-cell">${avatarMarkup(pk.p)}<div class="nm"><a href="#/player/${pk.p.id}" style="text-decoration:none;color:inherit">${esc(pk.p.name)}</a> ${injBadge(pk.p)}</div></div></td>
      <td><span class="pos-tag">${esc(pk.p.pos)}</span></td><td class="num">${esc(pk.p.team)}</td><td>${scoreCell(pk.p)}</td></tr>`).join("")}</tbody></table></div>
  </div>`;
  $("#dAgain").onclick = () => { Draft.reset(); renderDraftConfig(); };
}

/* ---------------- picker overlay ---------------- */
function openPicker({ title, results, onPick }) {
  const layer = $("#pickerLayer");
  layer.hidden = false;
  layer.innerHTML = `
    <div class="picker">
      <div class="picker-head">
        <h3>${ICONS.search} ${esc(title)}</h3>
        <div class="search-wrap">${ICONS.search}<input class="input" id="pkQ" placeholder="Type a player's name — press Enter to pick the first match" autofocus /></div>
      </div>
      <div class="picker-results" id="pkResults"></div>
    </div>`;
  const paint = (q = "") => {
    const ql = q.trim().toLowerCase();
    const list = (results || []).filter(p => !ql || `${p.name} ${p.team} ${p.pos}`.toLowerCase().includes(ql)).slice(0, 10);
    $("#pkResults").innerHTML = list.length
      ? list.map(p => `
        <button class="picker-row" data-id="${p.id}">
          ${avatarMarkup(p)}
          <div class="who"><div class="nm">${esc(p.name)} ${injBadge(p)} ${p.allstar ? `<span class="as-badge">${ICONS.star}AS</span>` : ""}</div>
          <div class="meta">${esc(p.pos)} · ${esc(p.team)} · rank #${p.rank} · ${nf(p.pts)} PTS / ${nf(p.trb)} REB / ${nf(p.ast)} AST · <a href="#/player/${p.id}" onclick="event.stopPropagation()">profile →</a></div></div>
          ${scoreCell(p)}
        </button>`).join("")
      : `<div class="picker-empty">No matches — try another name or check the Players page.</div>`;
  };
  paint();
  layer.onclick = (e) => {
    if (e.target === layer) return closePicker();
    const row = e.target.closest(".picker-row");
    if (row) { closePicker(); onPick(row.dataset.id); }
  };
  const qEl = $("#pkQ");
  qEl.addEventListener("input", () => paint(qEl.value));
  qEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      const first = $("#pkResults .picker-row");
      if (first) { closePicker(); onPick(first.dataset.id); }
    } else if (e.key === "Escape") closePicker();
  });
  qEl.focus();
}
function closePicker() {
  const layer = $("#pickerLayer");
  if (!layer.hidden) { layer.hidden = true; layer.innerHTML = ""; }
}

/* ================================================================
   MY TEAM
   ================================================================ */
function renderTeam() {
  const d = Draft.get();
  const u = Auth.user();
  const mine = d ? d.picks.filter(pk => pk.teamIdx === d.myPos - 1) : [];
  if (!mine.length) {
    $("#main").innerHTML = `
    <div class="page">
      <div class="card card-pad"><div class="empty-state">
        <div class="big">🏀</div>
        <h3>No team yet</h3>
        <p>Run a draft to build your roster, then come back for the score breakdown and AI recommendations.</p>
        <a class="btn btn-primary" href="#/draft">${ICONS.ball} Start Draft</a>
      </div></div>
    </div>`;
    return;
  }
  const roster = mine.map(pk => pk.p);
  const avg = (k) => roster.reduce((s, p) => s + (p[k] || 0), 0) / roster.length;
  const leagueAvg = (k) => players.reduce((s, p) => s + (p[k] || 0), 0) / players.length;
  const cats = ["pts", "trb", "ast", "stl", "blk", "tpm"];
  const teamScore = roster.reduce((s, p) => s + p.score, 0);
  const bestCat = cats.slice().sort((a, b) => avg(b) / leagueAvg(b) - avg(a) / leagueAvg(a))[0];
  const worstCat = cats.slice().sort((a, b) => avg(a) / leagueAvg(a) - avg(b) / leagueAvg(b))[0];
  const topAvail = availablePlayers().sort((a, b) => b.score - a.score)[0];
  const weakestPlayer = roster.slice().sort((a, b) => a.score - b.score)[0];

  const CATL = { pts: "PTS", trb: "REB", ast: "AST", stl: "STL", blk: "BLK", tpm: "3PM" };
  $("#main").innerHTML = `
  <div class="page">
    <div class="page-head">
      <div><h1 class="page-title">My <span class="accent">Team</span></h1>
      <p class="page-sub">${u ? `${esc(u.name)}'s` : "Your"} roster from the last draft · compared to the overall ${TRACKED_COUNT()}-player field.</p></div>
      <div style="display:flex;gap:10px"><a class="btn btn-ghost" href="#/draft">${ICONS.ball} New Draft</a></div>
    </div>

    <div class="team-summary-bar">
      <div class="stat-chip"><div class="k">Players</div><div class="v orange">${roster.length}</div></div>
      <div class="stat-chip"><div class="k">Total score</div><div class="v orange">${nf(teamScore)}</div></div>
      <div class="stat-chip"><div class="k">Avg score</div><div class="v">${nf(roster.reduce((s, p) => s + p.score, 0) / roster.length)}</div></div>
      <div class="stat-chip"><div class="k">All-Stars</div><div class="v">${roster.filter(p => p.allstar).length}</div></div>
    </div>

    <div class="roster-grid" style="margin-bottom:20px">
      ${roster.map(p => `
        <div class="player-card">
          <div class="pc-top">
            ${avatarMarkup(p)}
            <div><div class="nm">${esc(p.name)} ${injBadge(p)}</div>
            <div class="meta"><span class="pos-tag">${esc(p.pos)}</span> ${esc(p.team)} ${p.allstar ? `<span class="as-badge">${ICONS.star}AS</span>` : ""}</div></div>
            <div class="pc-score"><div class="v">${nf(p.score)}</div><div class="k">score</div></div>
          </div>
          <div class="pc-cats">
            ${cats.map(c => `<div class="pc-cat ${avg(c) && p[c] > leagueAvg(c) ? "up" : p[c] < leagueAvg(c) ? "down" : ""}"><div class="v">${nf(p[c])}</div><div class="k">${CATL[c]}</div></div>`).join("")}
          </div>
          <div style="margin-top:10px;color:var(--text-faint);font-size:.78rem">Rank <b style="color:var(--orange-2)">#${p.rank}</b> overall${p.posr != null ? ` · #${p.posr} at ${p.pos[0]}` : ""}${p.usg != null ? ` · ${nf(p.usg)} USG` : ""}</div>
        </div>`).join("")}
    </div>

    <div class="card card-pad" style="margin-bottom:18px">
      <h3 class="card-title">${ICONS.chart} Your team vs the league average</h3>
      <div class="stat-strip" style="margin-top:12px">
        ${cats.map(c => {
          const ratio = avg(c) / (leagueAvg(c) || 1);
          return `<div class="stat-chip"><div class="k">${CATL[c]}</div>
          <div class="v ${ratio > 1.05 ? "win" : ratio < .9 ? "loss" : ""}" style="font-size:1.1rem">${nf(avg(c))} <span style="font-size:.75rem;color:var(--text-faint)">/ lg ${nf(leagueAvg(c))}</span></div>
          <div style="margin-top:6px"><span class="z-bar ${ratio < 1 ? "" : ""}" style="width:${Math.min(ratio / 2 * 100, 100)}%; ${ratio < 1 ? "background:linear-gradient(90deg,var(--red),#ff8fa3)" : ""}"></span></div></div>`;
        }).join("")}
      </div>
    </div>

    <div class="card reco-card" style="padding:16px">
      <h3 class="card-title">${ICONS.ai} AI Recommendation</h3>
      <div class="reco-note warn" style="margin-top:12px">
        Your strongest category is <b>${CATL[bestCat]}</b> (${nf(avg(bestCat))} vs league ${nf(leagueAvg(bestCat))}). Weakest is <b>${CATL[worstCat]}</b> (${nf(avg(worstCat))} vs ${nf(leagueAvg(worstCat))}).
        ${topAvail ? ` Best player still on the board: <b>${esc(topAvail.name)}</b> (${nf(topAvail.score)}). Consider targeting ${CATL[worstCat]} specialists over marginal upgrades — e.g. streaming at ${CATL[worstCat]} instead of a slightly better scorer.` : " Draft is complete — trade from strength to fix weak spots."}
        ${weakestPlayer && roster.length > 1 ? ` <b>${esc(weakestPlayer.name)}</b> (${nf(weakestPlayer.score)}) is your weakest link; watch the waiver wire for a replacement.` : ""}
      </div>
    </div>
  </div>`;
}

/* ================================================================
   PLAYER PROFILES
   ================================================================ */
const ZCATS = [
  { key: "pts", label: "PTS" }, { key: "trb", label: "REB" }, { key: "ast", label: "AST" },
  { key: "stl", label: "STL" }, { key: "blk", label: "BLK" }, { key: "tpm", label: "3PM" },
  { key: "tov", label: "BALL SECURITY" }, { key: "fg", label: "FG IMPACT" }, { key: "ft", label: "FT IMPACT" },
];

function normCdf(z) {
  // percentile from z-score (approx erf)
  const t = 1 / (1 + 0.2316419 * Math.abs(z));
  const d = 0.3989423 * Math.exp(-z * z / 2);
  const p = d * t * (1.330274 * Math.pow(t, 4) - 1.821256 * Math.pow(t, 3) + 1.781478 * t * t - 0.356538 * t + 0.3193815);
  return z >= 0 ? 1 - p : p;
}

function teamInfo(abbr) {
  return teams.find(t => t.abbr === abbr) || null;
}
function teamNameOf(abbr) {
  return teamInfo(abbr)?.name || abbr;
}

function archetypes(p) {
  const z = p.z, pos = (p.pos || "").replace("-", " ").split(" ")[0];
  const tags = [], role = [];
  if (pos === "C") {
    role.push(z.blk > 0.8 ? "rim-protecting anchor" : z.trb > 0.8 ? "glass-cleaning anchor" : "paint anchor");
    if (z.tpm > 0.3) tags.push("Stretch Five");
    if (z.ast > 0.8) tags.push("Playmaking Hub");
    if (z.pts > 1 && (p.usg || 0) >= 26) tags.push("Go-To Scorer");
    if (z.blk > 0.8) tags.push("Rim Protector");
    if (z.trb > 0.8) tags.push("Glass Cleaner");
  } else if (pos === "G") {
    role.push(z.ast > 1 ? "floor general" : z.tpm > 0.8 && z.stl > 0.4 ? "3&D combo guard" : (p.usg || 0) > 26 ? "primary ball-handler" : "combo guard");
    if (z.ast > 1) tags.push("Floor General");
    if (z.tpm > 0.8 && z.stl > 0.4) tags.push("3&D Guard");
    if (z.pts > 1.2 && (p.usg || 0) > 26) tags.push("Bucket-Getter");
    if (z.fg < -0.5 && z.pts > 0.5) tags.push("Volume Shooter");
    if (z.stl > 0.8) tags.push("Passing-Lane Menace");
  } else {
    role.push(z.tpm > 0.8 && z.stl > 0.3 ? "3&D wing" : z.trb > 0.8 && z.blk > 0.5 ? "small-ball big" : z.tpm > 0.5 ? "stretch four" : (p.usg || 0) > 25 ? "two-way scorer" : "wing");
    if (z.tpm > 0.8 && z.stl > 0.3) tags.push("3&D Wing");
    if (z.trb > 0.8 && z.blk > 0.5) tags.push("Small-Ball Big");
    if (z.tpm > 0.5) tags.push("Stretch Four");
    if (z.pts > 1 && (p.usg || 0) > 25) tags.push("Two-Way Scorer");
    if (z.stl > 0.8 || z.blk > 0.8) tags.push("Two-Way Wing");
  }
  if (z.tov < -0.6) tags.push("Loose with the Rock");
  if (z.fg > 0.7) tags.push("Efficient Finisher");
  if ((p.per || 0) >= 22) tags.push("Elite PER");
  return { tags: tags.slice(0, 4), role: role[0], pos };
}

const TIER_LABEL = (r) => r <= 5 ? "Top-5 franchise piece" : r <= 15 ? "First-round cornerstone" : r <= 40 ? "Early-round starter" : r <= 80 ? "Core rotation piece" : r <= 150 ? "Depth / streaming option" : "League-bottom depth";

function buildAnalysis(p) {
  const z = p.z;
  const cats = ZCATS.filter(c => c.key !== "tov").map(c => ({ ...c, z: z[c.key] }));
  const strengths = cats.slice().sort((a, b) => b.z - a.z).slice(0, 2);
  const weak = cats.slice().sort((a, b) => a.z - b.z)[0];
  const arch = archetypes(p);
  const pct = (z) => Math.round(normCdf(z) * 100);
  const posName = { C: "center", F: "forward", G: "guard" }[arch.pos] || "forward-guard";
  const team = teamInfo(p.team);
  const sentences = [];

  sentences.push(`<b>${esc(p.name)}</b> is a ${posName} that plays as a <b>${arch.role}</b>. This season he's putting up <b>${nf(p.pts)} PTS</b>, <b>${nf(p.trb)} REB</b> and <b>${nf(p.ast)} AST</b> per game${(p.usg || 0) > 0 ? ` on a ${nf(p.usg)}% usage rate` : ""}${team ? ` for a ${team.w ?? "?"}-${team.l ?? "?"} <b>${esc(team.name)}</b> side` : ""}.`);

  // career-arc color (bio, draft pedigree, elite framing, evolution)
  const bio = p.career?.bio, draft = p.career?.draft, tot = p.career?.totals;
  if (draft?.overall === 1) sentences.push(`He arrived with weight on his shoulders: the <b>No. 1 overall pick</b> of the <b>${draft.year}</b> draft.`);
  else if (draft?.overall) sentences.push(`Drafted <b>#${draft.overall} overall</b> in <b>${draft.year}</b>${draft.round === 2 ? " — a second-round steal, one of the great value picks of his class" : ""}.`);
  if (bio?.from) {
    const yearsIn = (new Date()).getFullYear() - bio.from;
    if (yearsIn >= 10) sentences.push(`Now in his <b>${ordinal(yearsIn)} NBA season</b> since debuting in <b>${bio.from}</b>, his evolution over the years reflects his dedication to the game and his ability to adapt to different roles and responsibilities — his playstyle is a blend of athleticism, versatility and strategic playmaking.`);
    else if (yearsIn >= 4) sentences.push(`In his <b>${ordinal(yearsIn)} NBA season</b> since debuting in <b>${bio.from}</b>, he keeps adding layers to his game each year.`);
  }
  const allstarN = p.career?.allStarYears?.length || 0;
  const hasMvp = (p.career?.awards || []).some(([k]) => /MVP/.test(k));
  const allNbaFirsts = (p.career?.allNba || []).some(([t, list]) => t === "NBA" && list.some(([, tier]) => tier === "1st"));
  if (hasMvp || allNbaFirsts || (allstarN >= 4 && p.rank <= 15)) sentences.push(`${allstarN ? `A <b>${allstarN}-time All-Star</b>${hasMvp ? " and league MVP" : ""}` : hasMvp ? "A league MVP" : "An All-NBA caliber star"}, he's widely regarded as <b>one of the best players of his era</b>${p.rank <= 10 ? " — and his current numbers put him in the conversation for the very best in the game today" : ""}.`);
  if (tot?.g >= 300) sentences.push(`Career to date: <b>${fmtInt(tot.pts)} points</b> across <b>${fmtInt(tot.g)} games</b> (${nf(tot.pts / tot.g)} PPG)${tot.ptsRank && tot.ptsRank <= 150 ? ` — that's <b>#${tot.ptsRank}</b> in NBA history` : ""}.`);

  const s = strengths[0];
  sentences.push(`His game is built on <b>${strengths.map(x => x.label.toLowerCase()).join(" and ")}</b> — he grades ${s.z >= 1.5 ? "elite" : s.z >= 0.5 ? "well above" : "above"} the league at both, sitting in the <b>${ordinal(pct(strengths[0].z))}</b>${strengths[1] ? ` and ${ordinal(pct(strengths[1].z))}` : ""} percentile${z.tov > 0.5 ? ` while taking care of the ball (${nf(p.tov)} TOV)` : ""}.`);

  if (z.tpm > 0.5) sentences.push(`The shooting gravity is real: <b>${nf(p.tpm)} threes</b> a game stretches defenses and is a big part of why his fantasy floor is so safe.`);
  if (z.blk > 0.8 || z.stl > 0.8) sentences.push(`Defensively he piles up <b>${nf(p.stl)} STL</b> and <b>${nf(p.blk)} BLK</b> — those counting stocks are gold in Head-to-Head formats and a big reason he holds this rank.`);
  if (z.fg < -0.4 && z.pts > 0.5) sentences.push(`The trade-off: efficiency. His shot diet is heavy on tough looks, and the FG impact drags his overall score down despite the volume.`);
  if (z.tov < -0.6) sentences.push(`Ball security is the weak spot — <b>${nf(p.tov)} turnovers</b> per game costs real points in cat leagues.`);
  if (p.inj) sentences.push(`<b>Injury alert</b>: he's appeared in only <b>${p.g} game${p.g === 1 ? "" : "s"}</b> so far (marked with the red <b>I</b> across the app). These numbers are per-game and small-sample — the upside is real if he returns to form, but the availability risk is priced into fantasy more than stats.`);
  else if (p.g != null && p.g < 12) sentences.push(`Availability check: only <b>${p.g} games</b> logged so far this season, so there's risk — and upside — in these numbers.`);

  // why this rank
  const reasons = [];
  reasons.push(`Ranked <b>#${p.rank} overall</b> by PB Score (<b>${nf(p.score)}</b> = the sum of his z-scores vs the league across PTS, REB, AST, STL, BLK, 3PM, TOV, FG% and FT%).`);
  strengths.forEach(x => reasons.push(`<span class="up">▲</span> <b>${x.label}</b> is a top driver: z-score <b>${x.z > 0 ? "+" : ""}${nf(x.z, 2)}</b> (${ordinal(pct(x.z))} percentile).`));
  reasons.push(`<span class="down">▼</span> Biggest drag: <b>${weak.label}</b>, z-score <b>${nf(weak.z, 2)}</b> (${ordinal(pct(weak.z))} percentile).`);
  if (p.posr != null) reasons.push(`He's the <b>#${p.posr} ${arch.pos}</b> on the board — positional context matters for when you can afford him.`);
  if ((p.bpm || 0) !== 0) reasons.push(`Advanced stats back it up: <b>${nf(p.per)} PER</b>, <b>${p.bpm > 0 ? "+" : ""}${nf(p.bpm)} BPM</b>.`);
  if (p.g != null && p.g < 12) reasons.push(`Caveat: small sample (${p.g} GP) — the rank may shift as the season fills in.`);

  return { arch, strengths, weak, sentences, reasons, pct, tier: TIER_LABEL(p.rank) };
}

/* Curated nicknames with their origin story (basketball-reference ids).
   Everyone else gets a stat-derived "PB nickname" so the box is always populated. */
const NICKNAMES = {
  wembavi01: [
    ["Wemby", "A natural shortening of Wembanyama — teammates and media collapsed the four-syllable surname into the two-syllable shorthand that stuck instantly."],
    ["The Alien", "Coined for his physically impossible profile: a 7'4\" frame with guard skills, three-point range and rim-protecting timing. Scouts literally describe his build as alien."],
  ],
  jokicni01: [
    ["The Joker", "Broadcasters struggled with the Serbian pronunciation of Jokić, so the phonetic 'Joker' became universal — and he embraced it with deadpan humor."],
    ["Big Honey", "A club nickname from his early Denver days — an ironic, affectionate tag for a big man with soft touch and a laid-back demeanor."],
  ],
  edwaran01: [
    ["Ant-Man", "From his initials (Anthony Edwards) doubled with the Marvel hero — fits his explosive, shrinking-the-court athletic superpowers."],
    ["Ant", "The simplest version of the same nickname; announcers, teammates and fans all default to it."],
  ],
  antetgi01: [
    ["The Greek Freak", "Given by NBA fans and media for the unthinkable blend of freakish athleticism and ball control coming out of Greece — now a global brand."],
    ["The Alphabet", "Early-league joke about his 13-letter, hard-to-spell surname (Antetokounmpo) that reporters gave up on and shortened."],
  ],
  curryst01: [
    ["Chef Curry", "From 'cooking' opponents — a reference to his habit of heating up until the game is done, popularized alongside the 'chef' celebration gesture."],
    ["Baby-Faced Assassin", "An early-career media nickname: youthful looks hiding a cold-blooded, record-breaking shooter."],
  ],
  doncilu01: [
    ["Luka Magic", "Fans tagged him after a run of impossible step-backs and no-look dimes — the playground-level creativity looked like sleight of hand."],
    ["The Don", "A play on Dončić — carries the mob-boss 'he runs the show' connotation."],
  ],
  jamesle01: [
    ["King James", "Anointed while still in high school — Sports Illustrated's 'The Chosen One' cover evolved into the crown, and he has carried the throne for two decades."],
    ["LBJ", "Straight initials — the shorthand for the most scrutinized career in league history."],
  ],
  duranke01: [
    ["The Slim Reaper", "A fan nickname pairing his uniquely thin frame with his merciless habit of ending teams' seasons in the fourth quarter."],
    ["KD", "His initials, and the name on every sneaker box since 2007."],
  ],
  hardeja01: [
    ["The Beard", "Self-explanatory and self-owned: the beard became his identity, his brand logo and his rally cry ('Fear the Beard')."],
  ],
  gilgesh01: [
    ["SGA", "His initials in name order — Shai Gilgeous-Alexander shortened by everyone, everywhere."],
    ["The Point God", "A recent honorific from his stretch of leading guards in scoring efficiency while running an entire offense."],
  ],
  irvinky01: [
    ["Uncle Drew", "Started as the elderly-streetball character he created for a Pepsi Max ad series — the persona became so popular it turned into a feature film."],
  ],
  embiijo01: [
    ["The Process", "From Philadelphia's 'Trust the Process' rebuild — Embiid was the emblem of the plan that tanked for talent, then delivered."],
  ],
  davisan02: [
    ["The Brow", "The world-famous unibrow — he trademarked it."],
  ],
  lillada01: [
    ["Dame Time", "His personal clock: the final minutes of close games, where his deep, sudden threes have buried more contenders than any buzzer-beater résumé in memory."],
    ["Dame D.O.L.L.A.", "His rap alias — a nod to Portland's G-shadow and his platinum side career."],
  ],
  moranja01: [
    ["Night Night", "From his signature 'night-night' celebration — the finger-to-temper gesture he flashes after dunking a team to sleep in the fourth."],
  ],
  youngtr01: [
    ["Ice Trae", "Given in college for his cold-blooded range and has followed him through every deep playoff dagger in Atlanta."],
  ],
  mitchdo01: [
    ["Spida", "Inspired by his spider-like hang and long arms — he glides through the air as if crawling on glass."],
  ],
  ballla01: [
    ["Melo", "The family's childhood nickname (his middle name is LaFrance) — and the household shorthand long before the NBA."],
  ],
  adebaba01: [
    ["Bam", "Named as a toddler after wrestling legend Bam Bam Bigelow because he kept headbutting the couch — his grandmother's choice stuck forever."],
  ],
  foxde01: [
    ["Swiper", "Kings branding embraced his pickpocket instincts — quick hands swiping the ball like the Dora character he was nicknamed after."],
  ],
  siakapa01: [
    ["Spicy P", "A Toronto fan invention pairing his Cameroonian warmth with his second-half scoring spice."],
  ],
  townska01: [
    ["KAT", "Initials — Karl-Anthony Towns compressed into three letters that became his entire brand."],
  ],
  sabondo01: [
    ["Domas", "The Lithuanian diminutive of Domantas — what family, teammates and international fans have always called him."],
  ],
  halibty01: [
    ["Hali", "Half of his surname — the crowd-friendly shorthand for Indiana's conductor."],
  ],
  leonaka01: [
    ["The Klaw", "For the giant hands that swallow passing lanes and the stoic, unblinking presence that earned the San Antonio comparison to a horror-movie villain."],
    ["Fun Guy", "His own deadpan label — the smile he claims only appears in victory, delivered with a completely straight face."],
  ],
  tatumja01: [
    ["Big Deuce", "His chosen handle — a play on his initials (JT) and the No. 0 jersey, plus the '02' nod to the year of his birth cohort."],
    ["The Anomaly", "The name of his signature Jordan sneaker line — a tag for a 6-foot-8 wing with a guard's handle and a big's finishing kit."],
  ],
  murraja01: [
    ["Blue Arrow", "Denver's locker-room shorthand for his long-distance launching — arrows from deep that always seem to find the target."],
  ],
  maxeyty01: [
    ["Mad Max", "From his full-throttle pace: the fastest player in the building, every building."],
  ],
  bookede01: [
    ["Book", "A surname contraction, plus the fan tag 'The Cash Machine' for his mid-range accounting."],
  ],
};

function curatedNicks(p) { return NICKNAMES[p.id] || null; }

/* nickname text used for display and search — real, curated nicknames only */
function playerNickText(p) {
  const c = curatedNicks(p);
  return c ? c.map(x => x[0]).join(" ") : "";
}

/* stat-derived fallback so the box is never empty. Variants rotate by a stable
   hash of the player id; if a variant is already taken by another player, the
   franchise name disambiguates it so no two players share a nickname. */
const _genNickTaken = {};
function generatedNick(p) {
  const z = p.z || {};
  const ranked = Object.entries({ pts: z.pts, trb: z.trb, ast: z.ast, stl: z.stl, blk: z.blk, tpm: z.tpm })
    .sort((a, b) => (b[1] || 0) - (a[1] || 0));
  const best = ranked[0], second = ranked[1];
  const MAP = {
    pts: [["The Bucket", "pure scoring volume — the bucket-getter of the roster"],
          ["The Volcano", "scoring that erupts in waves, quarter after quarter"],
          ["The Bucket Machine", "a manufacture of points on schedule, every night"]],
    trb: [["The Glass Cleaner", "owns the boards night after night — opponents miss, he sweeps"],
          ["The Landlord", "everything inside the paint is his property"],
          ["The Board Chairman", "presides over every rebound with authority"]],
    ast: [["The Architect", "designs the offense possession by possession"],
          ["The Conductor", "every teammate plays at his tempo"],
          ["The Maestro", "orchestrates the passing game like sheet music"]],
    stl: [["The Pickpocket", "steals possessions before the offense blinks"],
          ["The Thief", "hands that appear from nowhere at the passing lanes"],
          ["The Snatcher", "denies dribbles the moment they touch the floor"]],
    blk: [["The Eraser", "erases shots at the rim"],
          ["The Wall", "a constant rim-protecting presence"],
          ["The Block Party Host", "every rejection starts a fast break"]],
    tpm: [["The Flamethrower", "live by the three"],
          ["The Range Unlimited", "shot chart extends past the logo"],
          ["The Igniter", "one make from deep flips an entire game"]],
  };
  const h = [...String(p.id || "")].reduce((acc, c) => (acc * 31 + c.charCodeAt(0)) >>> 0, 7);
  const pool = MAP[best[0]] || MAP.pts;
  let pick = pool[h % pool.length];
  if (_genNickTaken[pick[0]] && _genNickTaken[pick[0]] !== p.id) {
    const team = p.teamName || p.team || "his squad";
    pick = [`${pick[0]} of ${team}`, pick[1]];
  }
  _genNickTaken[pick[0]] = p.id;
  const ztxt = best[1] != null && best[1] > 0.5 ? ` (${nf(best[1])} z-score)` : "";
  const sec = second && second[1] != null && second[1] > 0.3 ? ` His next-best trait is ${second[0].toUpperCase()} — a genuine two-category build.` : "";
  const team = p.teamName || p.team || "";
  return [[pick[0], `A Project Basketball stat nickname — no famous moniker on record yet, so the board named him from his numbers: his defining trait is ${best[0].toUpperCase()}${ztxt}${team ? `, and ${team} benefits every night` : ""}. ${pick[1]}.${sec}`]];
}

/* concise specialty read: the category that most defines the player */
function specialtyOf(p) {
  const z = p.z || {};
  const cands = [
    ["tpm", "Three-point shooting", p.tpm],
    ["blk", "Rim protection", p.blk],
    ["ast", "Playmaking", p.ast],
    ["stl", "Perimeter defense", p.stl],
    ["trb", "Rebounding", p.trb],
    ["fg", "Efficient finishing", null],
    ["ft", "Free-throw reliability", null],
    ["pts", "Primary scoring option", p.pts],
  ].sort((a, b) => (z[b[0]] || 0) - (z[a[0]] || 0));
  const [key, label] = cands[0];
  const zv = z[key] || 0;
  const detail = {
    tpm: `${nf(p.tpm)} threes per game at ${pctf(p.fgp)} from the field`,
    blk: `${nf(p.blk)} blocks per game`,
    ast: `${nf(p.ast)} assists per game`,
    stl: `${nf(p.stl)} steals per game`,
    trb: `${nf(p.trb)} rebounds per game`,
    fg: `${pctf(p.fgp)} from the field on real volume`,
    ft: `${pctf(p.ftp)} at the line`,
    pts: `${nf(p.pts)} points per game${p.usg ? ` on ${nf(p.usg)}% usage` : ""}`,
  }[key];
  return { label, z: zv, detail };
}

/* Curated signature skills — the move/skill each player is best known for,
   grounded in our season evidence. Players without an entry fall back to the
   stat-derived specialty below. */
const SIGNATURES = {
  curryst01: ["Three-Point Shooting", "The most feared deep shooter in history — defenders pick him up at half court because his release needs zero daylight. The evidence in this data: {TPM} at {FGP} from the field ({ZTPM} z)."],
  halibty01: ["Clutch Shot-Making & Late-Clock Passing", "Cold-blooded in the final minutes — deep pull-ups and lobs that decide tight games. The evidence: {AST} assists to go with {TPM} threes per game ({ZAST} z playmaking)."],
  jokinu01: ["Post Playmaking (the Sombor Shuffle)", "A 7-foot point-center: back-down passes, soft touch from the post, and the unorthodox one-leg fade. The evidence: {AST} assists and {TRB} rebounds per game from the center spot."],
  donculu01: ["Step-Back Craft", "The rhythm step-back three and a bag of hesitations that generate space out of nothing. The evidence: {PTS} points and {AST} assists per game on high usage."],
  wembavi01: ["Rim Protection & Self-Creation at Seven-Four", "Alters every drive before it happens, then grabs a board and leads the break himself. The evidence: {BLK} blocks and {TPM} threes per game — a unicorn combination."],
  antetgi01: ["The Unstoppable Drive", "A full-head-of-steam Euro-step that covers half the court in two strides. The evidence: {PTS} points on high-percentage finishes at the rim."],
  edwaran01: ["Explosive Transition Dunking", "Turns any leak-out into a poster opportunity — among the most violent downhill guards in the league. The evidence: {PTS} points per game with volume from deep."],
  gilgesh01: ["Midrange Pull-Up Mastery", "A silky, rhythm-based pull-up that punishes defenses that go under screens. The evidence: {PTS} points per game at {FGP} from the field."],
  hardeja01: ["Isolation Step-Back", "The dribble-jab step-back that freezes defenders — historically backed by an elite foul-drawing game. The evidence: {PTS} points per game."],
  jamesle01: ["Transition Power & Court Vision", "A freight train in the open floor with a quarterback's passing read. The evidence: {PTS} points, {AST} assists and {TRB} rebounds per game in year 20+."],
  duranke01: ["Effortless Midrange Shot-Making", "A 7-foot release point on a textbook pull-up — the cleanest midrange package ever. The evidence: {PTS} points per game at {FGP}."],
  irvinky01: ["Elite Handle & Finishing", "A bag of crossovers, spin finishes and contested-layup imagination. The evidence: {AST} assists with shot-making at all three levels."],
  embiijo01: ["Post Fadeaway & Foul Drawing", "A throwback post game: drop-steps, face-up fades and relentless pressure at the rim. The evidence: {PTS} points and {TRB} rebounds per game."],
  davisan01: ["Two-Way Big Versatility", "Protects the rim like a center and switches like a wing. The evidence: {BLK} blocks with {TPM} threes per game."],
  lillada01: ["Dame Time — Logo Threes", "Sudden, deep, back-breaking threes in the final minutes. The evidence: {TPM} threes per game and a career of late-game daggers."],
  youngtr01: ["Deep Range & Creative Floater", "Pulls from well beyond the line and floats over any rim protector. The evidence: {AST} assists with {TPM} threes per game."],
  mitchdo01: ["Aerial Finishing", "Explosive vertical grace — lobs, posters and hanging finishes. The evidence: {PTS} points per game with downhill force."],
  ballla01: ["Showtime Passing", "No-look, full-court, behind-the-back feeds at full speed. The evidence: {AST} assists per game."],
  adebaba01: ["Interior Defense & Short-Roll Playmaking", "An elite defensive anchor who also runs offense from the elbow. The evidence: {BLK} blocks and {AST} assists per game."],
  townska01: ["Three-Level Big Scoring", "Post, midrange and logo threes from a 7-footer. The evidence: {PTS} points and {TPM} threes per game."],
  sabondo01: ["Handoff Orchestration", "DHOs, pocket passes and second-chance boards — the offense runs through his touches. The evidence: {AST} assists and {TRB} rebounds per game."],
  foxde01: ["Full-Court Speed", "The fastest end-to-end guard in the league once he turns the corner. The evidence: {PTS} points and {STL} steals per game."],
  bookede01: ["Midrange Scoring", "A polished pull-up and turnaround game from the elbows. The evidence: {PTS} points per game at {FGP}."],
  brunsonja01: ["Crafty Footwork & Floater", "Sneaky-fast pivots, shoulder fakes and tiny floaters over bigs. The evidence: {PTS} points per game."],
  tatumja01: ["Two-Way Wing Scoring", "A six-eight wing who can create from anywhere and guard multiple spots. The evidence: {PTS} points and {TRB} rebounds per game."],
  porzukr01: ["The Unicorn Stretch Game", "A seven-three shot-blocker who walks into threes. The evidence: {TPM} threes and {BLK} blocks per game."],
  siakapa01: ["Spin Cycle Finishing", "The signature spin move through the paint — powerful, seamless, hard to time. The evidence: {PTS} points per game at {FGP}."],
};

/* defining basketball specialties, ranked by category impact */
function specialtiesOf(p) {
  const z = p.z || {};
  const defs = [
    ["tpm", "Three-point shooting", p.tpm, "threes per game", "stretches defenses to the arc and creates driving lanes for everyone else"],
    ["blk", "Rim protection", p.blk, "blocks per game", "deters drives and turns misses into instant offense"],
    ["ast", "Playmaking", p.ast, "assists per game", "orchestrates the offense and consistently creates quality shots for teammates"],
    ["stl", "Perimeter defense", p.stl, "steals per game", "disrupts ball-handlers and fuels transition offense"],
    ["trb", "Rebounding", p.trb, "rebounds per game", "controls possessions on both ends and limits second chances"],
    ["fg", "Efficient finishing", null, null, "converts attempts at an above-average clip without sacrificing volume"],
    ["ft", "Free-throw reliability", null, null, "makes opponents pay for fouling and closes out tight games from the line"],
    ["pts", "Primary scoring option", p.pts, "points per game", "carries the scoring load and commands constant defensive attention"],
  ].map(([k, label, stat, unit, why]) => ({ k, label, stat, unit, why, z: z[k] || 0 }))
    .sort((a, b) => b.z - a.z);
  const primary = defs[0];
  const ev = primary.stat != null ? `<b>${catVal(p, primary.k)}</b> ${primary.unit || ""} — ${nf(Math.max(primary.z, 0), 2)} z (${ordinal(Math.round(normCdf(primary.z) * 100))} percentile)` : `<b>${catVal(p, primary.k)}</b>`;
  const sig = SIGNATURES[p.id];
  if (sig) {
    const fill = {
      "{PTS}": nf(p.pts), "{TRB}": nf(p.trb), "{AST}": nf(p.ast), "{BLK}": nf(p.blk),
      "{STL}": nf(p.stl), "{TPM}": nf(p.tpm), "{FGP}": pctf(p.fgp),
      "{ZTPM}": nf((z.tpm || 0), 2), "{ZAST}": nf((z.ast || 0), 2),
    };
    let txt = sig[1];
    Object.entries(fill).forEach(([k, v]) => { txt = txt.split(k).join(v); });
    return { primary: { label: sig[0], desc: txt }, secondary: defs.slice(1, 3).map(x => ({
      label: x.label,
      text: `${x.stat != null ? `${catVal(p, x.k)} ${x.unit || ""} (${x.z > 0 ? "+" : ""}${nf(x.z, 2)} z)` : `${catVal(p, x.k)} (${nf(x.z, 2)} z)`} — ${x.why}.`,
    })) };
  }
  const desc = primary.stat != null ? `${primary.label} is his calling card: ${primary.why}. The numbers back it up — ${ev}.` : `${primary.label}: ${ev} — the efficiency marks that define his game.`;
  const secondary = defs.slice(1, 3).map(x => ({
    label: x.label,
    text: `${x.stat != null ? `${catVal(p, x.k)} ${x.unit || ""} (${x.z > 0 ? "+" : ""}${nf(x.z, 2)} z)` : `${catVal(p, x.k)} (${nf(x.z, 2)} z)`} — ${x.why}.`,
  }));
  return { primary: { label: primary.label, desc }, secondary };
}

function specialtiesHTML(p) {
  const { primary, secondary } = specialtiesOf(p);
  return `
  <div class="card card-pad">
    <h3 class="card-title">${ICONS.spark} Specialties</h3>
    <div style="margin-top:12px">
      <div class="spec-item primary">
        <div class="spec-name">${esc(primary.label)} <span class="spec-z">defining trait</span></div>
        <p>${primary.desc}</p>
      </div>
      ${secondary.map(x => `
        <div class="spec-item">
          <div class="spec-name" style="font-size:.92rem">${esc(x.label)}</div>
          <p>${x.text}</p>
        </div>`).join("")}
    </div>
  </div>`;
}

function nickHTML(p) {
  const nicks = curatedNicks(p) || [];
  if (!nicks.length) return "";   // no invented nicknames — only verified monikers
  return `
  <div class="card card-pad">
    <h3 class="card-title">${ICONS.spark} Nicknames</h3>
    <div style="margin-top:12px">
      ${nicks.map(([nick, why]) => `
        <div class="nick-item">
          <span class="nick-name">“${esc(nick)}”</span>
          <p>${why}</p>
        </div>`).join("")}
      <div class="reco-note" style="margin-top:10px">Both fan-given and media-given names — the ones broadcast crews actually use.</div>
    </div>
  </div>`;
}

const AGE_STR = (p) => {
  const b = p.career?.bio?.birth;
  if (!b) return p.age != null ? p.age : null;
  const d = new Date(b);
  return Math.floor((Date.now() - d) / (365.25 * 24 * 3600 * 1000));
};

function careerCardsHTML(p) {
  const c = p.career || {};
  const bio = c.bio || {};
  const draft = c.draft || {};
  const tot = c.totals || {};

  // — Profile tiles —
  const profTiles = [
    { k: "Born", v: bio.birth ? esc(bio.birth.slice(0, 10)) : "—", s: `Age ${AGE_STR(p) ?? "—"}` },
    { k: "Size", v: `${htFormat(bio.ht)}`, s: bio.wt ? `${bio.wt} lbs` : "—" },
    { k: "College", v: bio.college || draft.college ? esc(bio.college || draft.college) : "None", s: bio.college || draft.college ? "Drafted from" : "Preps / overseas" },
    draft.year ? { k: "Draft", v: `<span class="num">${draft.year}</span>`, s: `Round ${draft.round ?? "—"} · Pick #${draft.overall ?? "—"}${draft.team ? ` · ${esc(draft.team)}` : ""}` } : null,
    bio.from ? { k: "NBA Debut", v: `<span class="num">${bio.from}</span>`, s: bio.hof ? "HALL OF FAMER" : `${Math.max(1, new Date().getFullYear() - bio.from)} seasons in` } : null,
  ].filter(Boolean);

  // — Honors badges —
  const honorBadges = [];
  (c.awards || []).forEach(([k, yrs]) =>
    honorBadges.push(`<span class="ach-badge gold-badge" style="border-color:rgba(255,122,26,.5);background:linear-gradient(135deg,rgba(255,122,26,.16),rgba(255,181,71,.06))">${ICONS.spark}<span><b>${esc(k)}</b>${yrs.length > 1 ? ` ×${yrs.length}` : ""}</span><span class="yrs">${yrs.slice().sort().join(", ")}</span></span>`));
  (c.allNba || []).forEach(([type, list]) => {
    const tiers = {};
    list.forEach(([yr, tier]) => (tiers[tier] = tiers[tier] || []).push(yr));
    Object.entries(tiers).forEach(([tier, yrs]) =>
      honorBadges.push(`<span class="ach-badge">${ICONS.star}<span>All-${esc(type)} ${tier}</span><span class="yrs">×${yrs.length} · ${yrs.slice().sort().join(", ")}</span></span>`));
  });
  const asg = c.allStarYears || [];
  if (asg.length)
    honorBadges.push(`<span class="ach-badge">${ICONS.star}<span>All-Star ×${asg.length}</span><span class="yrs">${asg.join(", ")}</span></span>`);

  // — Career numbers tiles —
  const statTiles = [];
  if (tot.g) {
    statTiles.push({ k: "Career Points", v: `<span class="num">${fmtInt(tot.pts)}</span>`, s: tot.ptsRank && tot.ptsRank <= 200 ? `All-time #${fmtInt(tot.ptsRank)}` : `in ${fmtInt(tot.g)} games`, gold: tot.ptsRank && tot.ptsRank <= 50 });
    statTiles.push({ k: "Career Rebounds", v: `<span class="num">${fmtInt(tot.trb)}</span>`, s: tot.trbRank && tot.trbRank <= 200 ? `All-time #${fmtInt(tot.trbRank)}` : `in ${fmtInt(tot.g)} games` });
    statTiles.push({ k: "Career Assists", v: `<span class="num">${fmtInt(tot.ast)}</span>`, s: tot.astRank && tot.astRank <= 200 ? `All-time #${fmtInt(tot.astRank)}` : `in ${fmtInt(tot.g)} games` });
    statTiles.push({ k: "Steals / Blocks", v: `<span class="num">${fmtInt(tot.stl)} / ${fmtInt(tot.blk)}</span>`, s: "Career totals" });
    statTiles.push({ k: "Games Played", v: `<span class="num">${fmtInt(tot.g)}</span>`, s: bio.from ? `since ${bio.from}` : "career" });
  }
  if (c.best) statTiles.push({ k: "Best Season", v: `<span class="num">${nf(c.best.pts)} / ${nf(c.best.trb)} / ${nf(c.best.ast)}</span>`, s: `${c.best.season} · PTS/REB/AST`, wide: true, gold: true });
  if (p.inj && c.last) statTiles.push({ k: "Last Full Season", v: `<span class="num">${nf(c.last.pts)} / ${nf(c.last.trb)} / ${nf(c.last.ast)}</span>`, s: `${c.last.season} — the baseline he's working back to`, wide: true });

  const tile = (t) => `<div class="ach-tile ${t.gold ? "gold" : ""} ${t.wide ? "wide" : ""}"><div class="k">${t.k}</div><div class="v">${t.v}<small>${t.s || ""}</small></div></div>`;

  const teamsHTML = (c.teams || []).map(([a, b, t]) =>
    `<span class="team-chip" title="${esc(teamNameOf(t))}"><b>${esc(t)}</b> <span>${a}${b && b !== a ? "–" + String(b).slice(2) : ""}</span></span>`).join("");

  return `
  <div class="card card-pad" style="margin-top:14px">
    <h3 class="card-title">${ICONS.shield} Career &amp; Achievements</h3>
    <div style="margin-top:14px">
      <div class="ach-sec"><div class="sec-label">Profile</div><div class="ach-grid">${profTiles.map(tile).join("")}</div></div>
      ${honorBadges.length ? `<div class="ach-sec"><div class="sec-label">Honors</div><div class="ach-badges">${honorBadges.join("")}</div></div>` : ""}
      ${statTiles.length ? `<div class="ach-sec"><div class="sec-label">Career Numbers</div><div class="ach-grid">${statTiles.map(tile).join("")}</div></div>` : ""}
      ${!(profTiles.length || honorBadges.length || statTiles.length) ? `<div class="empty-state" style="padding:16px"><p style="margin:0">Rookie or first-year player — the resume starts this season.</p></div>` : ""}
    </div>
  </div>
  ${teamsHTML ? `<div class="card card-pad" style="margin-top:14px">
    <h3 class="card-title">${ICONS.users} Teams he's been on</h3>
    <div class="arch-tags" style="margin-bottom:0">${teamsHTML}</div>
  </div>` : ""}`;
}

const PHOTO_CACHE = {};
async function fetchPlayerPhoto(p, img, fallbackEl) {
  // Official NBA headshot from the NBA CDN (matched at build time via official player IDs)
  const url = p.photo;
  if (!url) { fallbackEl.hidden = false; return; }
  img.onload = () => { img.style.display = ""; fallbackEl.hidden = true; };
  img.onerror = () => {
    PHOTO_CACHE[p.id] = "none";
    img.remove();
    fallbackEl.hidden = false;
  };
  img.src = url;
}

/* recent 7-game history: every row opens the full game center */
function recentGamesHTML(p) {
  const logs = Array.isArray(p.logs) ? p.logs.slice(0, 7) : [];
  const w = logs.filter(g => g.wl === "W").length;
  const rows = logs.map(g => {
    const my = g.home ? g.hs : g.as, opp = g.home ? g.as : g.hs;
    const won = g.wl === "W";
    return `
    <a class="log-row" href="#/game/${g.gid}" title="Open the full game center — box score, shot log, lineups &amp; game feed">
      <span class="log-badge ${won ? "w" : "l"}">${won ? "W" : "L"}</span>
      <span class="log-when">${esc(String(g.d || "").slice(5))} ${g.home ? "vs" : "@"} ${esc(g.opp || "—")}</span>
      <span class="log-score num">${won ? my : opp}–${won ? opp : my}</span>
      <span class="log-line num">${g.pts ?? 0}p · ${g.reb ?? 0}r · ${g.ast ?? 0}a</span>
      <span class="log-open">${ICONS.chart}</span>
    </a>`;
  }).join("");
  return `
  <div class="card card-pad">
    <h3 class="card-title">${ICONS.spark} ${logs.length >= 7 ? "Last 7 games" : "Recent games"}</h3>
    ${logs.length ? `
      <div class="log-summary" style="margin:10px 0 6px">${w}–${logs.length - w} in the tracked window — every game opens the full box score.</div>
      <div class="log-list">${rows}</div>`
    : `
      <div class="empty-state" style="padding:18px">
        <div class="big">🗓️</div>
        <h3>No tracked games yet</h3>
        <p>His recent game history appears here as soon as finished games are processed. Season stats above are current.</p>
      </div>`}
  </div>`;
}

function renderPlayer(_route, id) {
  const p = players.find(x => x.id === id);
  if (!p) {
    $("#main").innerHTML = `<div class="page"><div class="card card-pad"><div class="empty-state"><div class="big">🏀</div><h3>Player not found</h3><p>He may not have logged enough games this season to be ranked. <a href="#/players">Back to the database</a>.</p></div></div></div>`;
    return;
  }
  const a = buildAnalysis(p);
  const unranked = p.rank == null;
  if (unranked) a.tier = "Awaiting first game";
  $("#main").innerHTML = `
  <div class="page">
    <a class="back-link" href="#/players">← Back to players</a>
    <section class="profile-hero">
      <div class="profile-photo">
        <img id="pPhoto" alt="${esc(p.name)}" style="display:none" />
        <div class="fallback" id="pPhotoFallback">${avatarArt(p)}</div>
      </div>
      <div class="profile-id">
        <h1>${esc(p.name)} ${(() => { const g = playerGlyph(p) || playerIconArt(p); return `<span class="glyph-badge" title="${esc(GLYPHS[p.id]?.name || "Player icon")}">${g}</span>`; })()}</h1>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin:6px 0 2px;align-items:center">
          ${(curatedNicks(p) || []).slice(0, 2).map(([n]) => `<span class="nick-tag">“${esc(n)}”</span>`).join("")}
          ${(() => { const sp = specialtyOf(p); return `<span class="arch-tag" title="${esc(sp.detail)}">${esc(sp.label)}${sp.z == null ? "" : ` · ${sp.z > 0 ? "+" : ""}${nf(sp.z, 2)} z`}</span>`; })()}
        </div>
        <div style="color:var(--text-dim);font-size:.8rem;margin:0 0 10px">Specialty: <b style="color:var(--text)">${esc(specialtyOf(p).label)}</b>${unranked ? " — no per-game sample yet" : ` — ${esc(specialtyOf(p).detail)}`}.</div>
        <div class="meta-row">
          <span class="pos-tag">${esc(p.pos)}</span>
          <span class="dotsep">·</span><span>${esc(p.teamName || p.team)}</span>
          <span class="dotsep">·</span><span>Age ${AGE_STR(p) ?? p.age ?? "—"}</span>
          <span class="dotsep">·</span><span>${p.g} GP</span>
          ${p.inj ? `<span class="inj-badge" style="width:auto;padding:2px 8px" title="Injured / limited availability this season">INJURED — ${p.g} GP</span>` : ""}
          ${p.allstar ? `<span class="as-badge">${ICONS.star}ALL-STAR</span>` : ""}
        </div>
        <div class="arch-tags">${a.arch.tags.map(t => `<span class="arch-tag">${esc(t)}</span>`).join("")}</div>
        <div class="profile-scorecard">
          <div class="stat-chip"><div class="k">Overall rank</div><div class="v orange">${unranked ? "Unranked" : "#" + p.rank}</div></div>
          <div class="stat-chip"><div class="k">PB Score</div><div class="v orange">${nf(p.score)}</div></div>
          <div class="stat-chip"><div class="k">${a.arch.pos} rank</div><div class="v">${p.posr != null ? "#" + p.posr : "—"}</div></div>
          <div class="stat-chip"><div class="k">Tier</div><div class="v" style="font-size:.95rem">${esc(a.tier)}</div></div>
        </div>
        <div class="profile-actions">
          <button class="btn btn-primary" id="pDraftBtn">${ICONS.ball} Draft him</button>
          <button class="btn btn-ghost" id="pCmpBtn">${ICONS.chart} Compare others</button>
        </div>
      </div>
    </section>

    ${unranked ? `
    <div class="card card-pad" style="margin-top:14px">
      <h3 class="card-title">${ICONS.warn} No tracked games yet</h3>
      <p class="analysis-text" style="margin-top:10px">He's on an NBA roster but hasn't logged a tracked game this season, so there's no per-game line, z-score profile or ranking yet. His per-game numbers, recent-game history and PB Score appear here automatically after his first tracked game.</p>
    </div>` : `
    <div class="profile-grid">
      <div style="display:flex;flex-direction:column;gap:14px;min-width:0">
        <div class="card card-pad">
          <h3 class="card-title">${ICONS.spark} Playstyle Analysis</h3>
          <div style="margin-top:12px">${a.sentences.map(s => `<p class="analysis-text">${s}</p>`).join("")}</div>
        </div>
        ${nickHTML(p)}
        <div class="card card-pad">
          <h3 class="card-title">${ICONS.chart} Per-game numbers</h3>
          <div class="stat-strip" style="margin-top:12px">
            ${[["PTS", p.pts], ["REB", p.trb], ["AST", p.ast], ["STL", p.stl], ["BLK", p.blk], ["3PM", p.tpm], ["TOV", p.tov], ["FG%", p.fgp == null ? null : p.fgp * 100], ["FT%", p.ftp == null ? null : p.ftp * 100], ["MP", p.mp]].map(([k, v]) => `
              <div class="stat-chip"><div class="k">${k}</div><div class="v" style="font-size:1.1rem">${v == null ? "—" : nf(v)}</div></div>`).join("")}
          </div>
        </div>
      </div>
      <div style="display:flex;flex-direction:column;gap:14px;min-width:0">
        <div class="card card-pad">
          <h3 class="card-title">${ICONS.chart} Category impact (z-scores)</h3>
          <div style="margin-top:10px">
            ${ZCATS.map(c => {
              const z = p.z[c.key];
              const w = Math.min(Math.abs(z) / 3 * 50, 50);
              return `<div class="zcat-row">
                <span class="k">${c.label}</span>
                <div class="ztrack"><span class="mid"></span><span class="zfill ${z >= 0 ? "pos" : "neg"}" style="${z >= 0 ? `left:50%;width:${w}%` : `right:50%;width:${w}%`}"></span></div>
                <span class="val" style="color:${z > 0.4 ? "var(--green)" : z < -0.4 ? "var(--red)" : "var(--text-dim)"}">${z > 0 ? "+" : ""}${nf(z, 2)}</span>
              </div>`;
            }).join("")}
          </div>
        </div>
        <div class="card card-pad">
          <h3 class="card-title">${ICONS.ai} Why he's ranked #${p.rank}</h3>
          <ul class="rank-explain" style="margin:12px 0 0;padding-left:20px">${a.reasons.map(r => `<li>${r}</li>`).join("")}</ul>
        </div>
        ${specialtiesHTML(p)}
      </div>
    </div>`}

    ${unranked ? "" : recentGamesHTML(p)}
    ${careerCardsHTML(p)}
  </div>`;

  const img = $("#pPhoto"), fb = $("#pPhotoFallback");
  img.onload = () => { img.style.display = ""; fb.hidden = true; };
  fetchPlayerPhoto(p, img, fb);

  $("#pCmpBtn").onclick = () => {
    Compare.add(p.id);
    location.hash = "#/compare";
    toast(`${p.name} added to the comparison`);
  };

  $("#pDraftBtn").onclick = () => {
    const d = Draft.get();
    if (!d || d.done) { toast("Start a draft first — then grab him on the clock.", "warn"); location.hash = "#/draft"; return; }
    const cur = teamForPick(d.picks.length + 1, d.nTeams);
    if (cur !== d.myPos - 1) { toast("Not your pick yet — you'll jump to him from the Draft Room.", "warn"); location.hash = "#/draft"; return; }
    if (draftedIds().has(p.id)) { toast("Already drafted.", "err"); return; }
    d.picks.push({ overall: d.picks.length + 1, teamIdx: d.myPos - 1, pid: p.id, p });
    Draft.set(d);
    toast(`Drafted ${p.name} (#${p.rank} overall)`);
    location.hash = "#/draft";
  };
}

/* ================================================================
   COMPARE (FC Mobile-style head-to-head)
   ================================================================ */
const CKEY = "compare";
const Compare = {
  MAX: 4,
  get() { const v = store.get(CKEY, []); return Array.isArray(v) ? v.filter(id => players.some(p => p.id === id)) : []; },
  add(id) {
    const cur = this.get();
    if (cur.includes(id)) return cur;
    if (cur.length >= this.MAX) { toast(`Compare holds up to ${this.MAX} players — removed the oldest`); store.set(CKEY, [...cur.slice(1), id]); }
    else store.set(CKEY, [...cur, id]);
    return this.get();
  },
  remove(id) { store.set(CKEY, this.get().filter(x => x !== id)); },
  clear() { store.set(CKEY, []); },
};

/* row definitions — consistent metrics/labels/formatting with player profiles */
function cmpRowDefs() {
  return [
    { key: "pts", cat: "Points", get: p => p.pts },
    { key: "trb", cat: "Rebounds", get: p => p.trb },
    { key: "ast", cat: "Assists", get: p => p.ast },
    { key: "stl", cat: "Steals", get: p => p.stl },
    { key: "blk", cat: "Blocks", get: p => p.blk },
    { key: "tpm", cat: "3-Pointers", get: p => p.tpm },
    { key: "fgp", cat: "FG%", get: p => p.fgp == null ? null : p.fgp * 100, pct: true },
    { key: "ftp", cat: "FT%", get: p => p.ftp == null ? null : p.ftp * 100, pct: true },
    { key: "tov", cat: "Turnovers (lower is better)", get: p => p.tov, lower: true },
    { key: "score", cat: "PB Score", get: p => p.score },
    { key: "rank", cat: "Overall Rank (lower is better)", get: p => p.rank, lower: true, isRank: true },
  ];
}

const CMP_GROUPS = [
  { title: "Scoring & Shooting", rows: ["pts", "tpm", "fgp", "ftp"] },
  { title: "Playmaking & Rebounding", rows: ["ast", "trb"] },
  { title: "Defense & Control", rows: ["stl", "blk", "tov"] },
  { title: "Fantasy Value", rows: ["score", "rank"] },
];

function fmtValCmp(def, v) {
  if (v == null) return "—";
  if (def.isRank) return "#" + v;
  if (def.pct) return v.toFixed(1) + "%";
  return nf(v);
}

/* index of the best value in a row (−1 when empty, missing, or tied) */
function bestIdx(def, players) {
  const vals = players.map(def.get);
  const clean = vals.filter(v => v != null);
  if (clean.length < 2) return -1;
  const uniq = [...new Set(clean)];
  if (uniq.length === 1) return -1;
  const best = def.lower ? Math.min(...clean) : Math.max(...clean);
  const hits = vals.map((v, i) => [v, i]).filter(([v]) => v === best);
  return hits.length === 1 ? hits[0][1] : -1;
}

function cmpTable(sel) {
  const defs = cmpRowDefs();
  const byKey = Object.fromEntries(defs.map(d => [d.key, d]));
  const n = sel.length;
  let wA = 0, wins = Array(n).fill(0), decided = 0;
  const rowHTML = (def) => {
    const vals = sel.map(def.get);
    const b = bestIdx(def, sel);
    if (b >= 0) { wins[b]++; decided++; }
    return `<tr>
      <td class="label-cell">${esc(def.cat)}</td>
      ${vals.map((v, i) => `<td class="num ${i === b ? "best" : ""}">${fmtValCmp(def, v)}${i === b ? '<span class="tri">▲</span>' : ""}</td>`).join("")}
    </tr>`;
  };
  const groupRows = CMP_GROUPS.map(g => {
    const rows = g.rows.map(k => byKey[k]).filter(Boolean);
    return `<tr class="grp-row"><td colspan="${n + 1}">${esc(g.title)}</td></tr>` + rows.map(rowHTML).join("");
  }).join("");
  const leader = decided ? wins.indexOf(Math.max(...wins)) : -1;
  const tie = decided && wins.filter(w => w === Math.max(...wins)).length > 1;
  return `
  <div class="cmp-vs">SIDE-BY-SIDE — SAME METRICS, SAME LABELS, SAME DATA</div>
  <div class="table-scroll" style="min-width:0">
    <table class="cmp-table" aria-label="Player comparison table">
      <thead><tr>
        <th scope="col">Metric</th>
        ${sel.map(p => `<th scope="col" class="th-player"><div class="th-inner">
          ${avatarMarkup(p)}
          <div><span class="th-nm"><a href="#/player/${p.id}" style="color:inherit;text-decoration:none">${esc(p.name)}</a> ${injBadge(p)}</span>
          <span class="th-meta">${esc(p.pos)} · ${esc(p.team)} · rank #${p.rank}</span></div>
        </div></th>`).join("")}
      </tr></thead>
      <tbody>${groupRows}</tbody>
    </table>
  </div>
  <div class="reco-note ${tie ? "" : "warn"}" style="margin-top:12px">
    ${decided ? (tie
      ? `<b>Verdict:</b> Dead heat — the leaders split the categories evenly (${wins.map(w => w).join(" – ")} across ${decided} decided rows). Pick by roster need.`
      : `<b>Verdict:</b> <b>${esc(sel[leader].name)}</b> leads ${wins[leader]} of ${decided} decided metrics — <b>${esc(wins.map((w, i) => `${sel[i].name.split(" ").pop()}: ${w}`).join(", "))}</b>. The strongest all-around choice by PB Score is <b>${esc(sel.slice().sort((a, b) => b.score - a.score)[0].name)}</b> (${nf(sel.slice().sort((a, b) => b.score - a.score)[0].score)}).`)
      : `<b>Verdict:</b> Not enough comparable data this season — check the players' profiles for context.`}
    Metrics match the profiles exactly: same fields, labels and formatting, from the same dataset snapshot.
  </div>`;
}

function renderCompare() {
  const ids = Compare.get();
  const sel = ids.map(id => players.find(p => p.id === id)).filter(Boolean);
  $("#main").innerHTML = `
  <div class="page">
    <div class="page-head">
      <div><h1 class="page-title">Player <span class="accent">Compare</span></h1>
      <p class="page-sub">Select 2–${Compare.MAX} players and see their key statistics side by side — one consistent table, best value per row highlighted. Open any profile and hit <b style="color:var(--orange-2)">Compare</b> to add players.</p></div>
      <button class="btn btn-ghost btn-sm" id="cmpClear">Clear</button>
    </div>

    <div class="compare-grid" id="cmpGrid">
      ${sel.map(p => `
        <div class="cmp-card">
          <button class="rm" data-rm="${p.id}" title="Remove ${esc(p.name)}" aria-label="Remove ${esc(p.name)}">✕</button>
          ${p.photo ? `<img src="${esc(p.photo)}" alt="" onerror="this.style.display='none'" />` : ""}
          <div class="nm"><a href="#/player/${p.id}">${esc(p.name)}</a> ${injBadge(p)}</div>
          <div class="meta"><span class="pos-tag">${esc(p.pos)}</span><span>${esc(p.team)}</span><span>#${p.rank}</span></div>
          <div class="ovr"><span class="big">${nf(p.score)}</span><span class="lbl">PB SCORE</span></div>
        </div>`).join("")}
      ${sel.length < Compare.MAX ? `<button class="cmp-card cmp-add" id="cmpAdd" aria-label="Add player to comparison">＋ Add player</button>` : ""}
    </div>

    ${sel.length >= 2 ? cmpTable(sel) : `
      <div class="card card-pad" style="margin-top:18px"><div class="empty-state" style="padding:24px">
        <div class="big">⚔️</div><h3>Add at least two players</h3>
        <p>Best value in each row gets the orange highlight — PB Score and Overall Rank included.</p>
      </div></div>`}
  </div>`;

  $("#cmpClear").onclick = () => { Compare.clear(); renderCompare(); };
  $$("[data-rm]").forEach(b => b.onclick = () => { Compare.remove(b.dataset.rm); renderCompare(); });
  const addBtn = $("#cmpAdd");
  if (addBtn) addBtn.onclick = () => openPicker({
    title: `Add player to compare (${sel.length}/${Compare.MAX})`,
    results: players.filter(p => !ids.includes(p.id)).sort((a, b) => a.rank - b.rank).slice(0, 60),
    onPick: (pid) => { Compare.add(pid); renderCompare(); },
  });
}

/* ================================================================
   CUSTOM DROPDOWN (matches app style; replaces native select)
   ================================================================ */
function makeDropdown(host, { value, options, onChange, placeholder = "Select…" }) {
  host.classList.add("dd");
  const cur = options.find(o => o.value === value);
  host.innerHTML = `
    <button type="button" class="dd-btn" aria-haspopup="listbox" aria-expanded="false">
      <span class="val">${esc(cur ? cur.label : placeholder)}</span>
      <svg class="caret" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"><path d="M6 9l6 6 6-6"/></svg>
    </button>
    <div class="dd-menu" hidden role="listbox"></div>`;
  const btn = $(".dd-btn", host), menu = $(".dd-menu", host);
  const paintMenu = () => {
    menu.innerHTML = options.map(o => `
      <button type="button" class="dd-item ${o.value === value ? "active" : ""}" data-v="${esc(o.value)}" role="option" aria-selected="${o.value === value}">
        <span>${esc(o.label)}</span><span class="chk">✓</span>
      </button>`).join("");
  };
  const close = () => { menu.hidden = true; btn.classList.remove("open"); btn.setAttribute("aria-expanded", "false"); document.removeEventListener("click", onDoc, true); };
  const open = () => {
    paintMenu(); menu.hidden = false; btn.classList.add("open"); btn.setAttribute("aria-expanded", "true");
    setTimeout(() => document.addEventListener("click", onDoc, true));
    const act = $(".dd-item.active", menu); if (act) act.scrollIntoView({ block: "nearest" });
  };
  const onDoc = (e) => { if (!host.contains(e.target)) close(); };
  btn.onclick = () => (menu.hidden ? open() : close());
  menu.onclick = (e) => {
    const it = e.target.closest(".dd-item"); if (!it) return;
    value = it.dataset.v;
    const cur2 = options.find(o => o.value === value);
    $(".val", btn).textContent = cur2 ? cur2.label : placeholder;
    $$(".dd-item", menu).forEach(x => x.classList.toggle("active", x === it));
    close();
    onChange && onChange(value);
  };
  return {
    set(v) {
      value = v;
      const c = options.find(o => o.value === v);
      $(".val", btn).textContent = c ? c.label : placeholder;
      paintMenu();
    },
  };
}

/* ================================================================
   GLOSSARY
   ================================================================ */
function renderGlossary() {
  const G = (abb, full, text) => `
    <div class="glo-card">
      <div class="term"><span class="abb">${abb}</span><span class="full">${full}</span></div>
      <p>${text}</p>
    </div>`;
  const groups = [
    { label: "Counting stats — the raw numbers", items: [
      G("PTS", "Points", "Total points scored per game. The headline number, but in Head-to-Head formats raw points are just one of nine buckets — volume without efficiency or stocks can be a trap."),
      G("REB", "Rebounds", "Total rebounds per game, split into offensive (ORB — extra possessions for your team) and defensive (DRB). Bigs usually dominate this category."),
      G("AST", "Assists", "Passes leading directly to a made basket. High-usage guards and playmaking hubs lead the league here; assists fuel fast breaks and teammate confidence."),
      G("STL", "Steals", "Taking the ball from the opponent. Steals are rare and swing category weeks — every steal is a possession won."),
      G("BLK", "Blocks", "Shots rejected. Rim protectors anchor this category; a great shot-blocker gives you a weekly edge that's hard to replace on the wire."),
      G("TOV", "Turnovers", "Possessions lost. The only counting stat that <b>hurts</b> you in Head-to-Head — high-usage scorers and sloppy ball-handlers cost you here."),
      G("3PM", "Three-pointers made", "Made threes per game. Floor-spacers give you volume here while also helping percentages if efficient."),
      G("MP", "Minutes played", "Per-game floor time. More minutes usually means more of everything — a quietly important signal for upside."),
      G("GP", "Games played", "Availability. An injured player (red <b>I</b>) can post great per-game numbers but wreck your week by not playing."),
    ]},
    { label: "Shooting & efficiency", items: [
      G("FG / FGA", "Field goals made / attempted", "All two- and three-point shots. FGA shows <b>volume</b>, FG% shows <b>efficiency</b> — the two together define a scorer's true value."),
      G("FG%", "Field goal percentage", "FGM ÷ FGA. In fantasy, raw FG% matters less than <b>FG impact</b>: a 55% shooter on 15 attempts helps more than a 55% shooter on 3. Our FG z-score weights percentage by volume."),
      G("FT / FTA", "Free throws made / attempted", "Charity-stripe points. FTA is also a pressure stat — drawing fouls creates easy points and opponent foul trouble."),
      G("FT%", "Free throw percentage", "FTM ÷ FTA. Bigs often drag this category; guards protect it. Like FG%, we weight it by volume in the score."),
      G("TS%", "True shooting", "Points per shooting possession, normalized — captures 2s, 3s and free throws in one efficiency number. The cleanest single efficiency metric."),
    ]},
    { label: "Advanced team & player metrics", items: [
      G("ORtg", "Offensive rating", "Points produced <b>per 100 possessions</b>. Team-level: how efficient your offense is. Higher is better."),
      G("DRtg", "Defensive rating", "Points allowed <b>per 100 possessions</b>. Team-level defensive efficiency — lower is better."),
      G("NET", "Net rating", "ORtg − DRtg. The overall efficiency gap: a positive net rating means you outscore opponents per possession, the best single team-strength indicator."),
      G("PACE", "Pace", "Possessions per game. High-pace teams generate more counting stats across the board — context for every per-game number."),
      G("USG%", "Usage rate", "Share of team possessions a player uses while on the floor. High usage = more stat opportunities — and often more turnovers."),
      G("PER", "Player Efficiency Rating", "Hollinger's per-minute productivity index, league-adjusted to 15.0 as average. 20+ is strong, 25+ is superstar territory."),
      G("BPM", "Box Plus/Minus", "Estimated points contributed per 100 possessions above an average player. Positive BPM with big minutes = real impact."),
      G("WS / VORP", "Win Shares / Value over Replacement", "WS splits a team's wins among players; VORP estimates value vs a replacement-level player. Great tiebreakers between similar stat lines."),
    ]},
    { label: "Fantasy mechanics", items: [
      G("9 CATS", "The nine categories", "Head-to-Head weeks are decided category-by-category: PTS, REB, AST, STL, BLK, TOV, 3PM, FG%, FT%. Balance beats stars-in-a-vacuum."),
      G("Z", "Z-score", "How far a player's stat is from the <b>league average</b>, in units of standard deviation. +1.0 means one standard deviation better than average — the common currency that makes wildly different stats comparable."),
      G("PB SCORE", "Project Basketball composite", "The sum of a player's nine z-scores (with FG% and FT% weighted by volume, TOV inverted). This single number is our overall draft board order."),
      G("RANK / POSR", "Overall & position rank", "Rank = your spot on the full board. PosR = your rank among players at the same position — the number that tells you how scarce your slot is."),
      G("SLOTS", "PG · SG · SF · PF · C · UTIL", "Each of the 10 teams drafts exactly 10 players across five position slots plus three utility spots anyone can fill. Eligibility comes from a player's listed position and height, so multi-position players cover several slots."),
      G("BEN", "Bench", "The last 2 of your 10 picks. Bench spots are for upside swings, handcuffs and streamers — they don't count toward weekly categories."),
      G("I", "Injured flag", "Red badge for players with fewer than 5 games this season. Per-game stats stay, but the sample is tiny and availability risk is real."),
      G("SNAKE", "Snake draft", "10 teams, 10 rounds, 100 picks total. Round 1 runs pick 1→10, round 2 reverses 10→1, and so on. Pick #1 gets the best player plus the last pick of round 2 — the draft-slot trade-off shown in the setup screen."),
      G("H2H", "Head-to-Head format", "Each week your roster's nine category totals go directly against one opponent — you win or lose each category. One league win per week; balance wins tiebreakers."),
      G("HIGH", "High Score format", "Season-cumulative scoring: PTS + REB×1.2 + AST×1.5 + STL×3 + BLK×3 + 3PM − TOV. No weekly matchups — simply stack the highest total score."),
      G("RECORDING", "Recording picks", "Every manager's selections come from the <b>real draft</b> — you enter them as they happen. PB never drafts for anyone; it re-ranks <b>your</b> options after each recorded pick, factoring in your empty slots, scarcity and what's off the board."),
    ]},
    { label: "Recommendation vocabulary", items: [
      G("SCARCITY", "Positional scarcity", "How thin the remaining pool is at a slot (e.g. only 4 centers left in the top 60). Scarce positions get drafted earlier than raw value suggests."),
      G("DROP-OFF", "Tier drop-off / replacement value", "The gap between a player and the next-best at his position. A big drop-off means 'last of his tier' — grab him before the cliff."),
      G("BALANCE", "Category balance", "Building a roster that is good at <b>all</b> nine cats instead of amazing at three. Our engine flags picks that bolster your weakest category."),
      G("UPSIDE / RISK", "Upside & risk", "Upside = young players and elite advanced impact that can jump a tier. Risk = injuries, small samples, age. Every recommendation nets these out."),
    ]},
  ];

  $("#main").innerHTML = `
  <div class="page">
    <div class="page-head">
      <div><h1 class="page-title">Glossary &amp; <span class="accent">How Rankings Work</span></h1>
      <p class="page-sub">Every abbreviation, metric and fantasy term used across Project Basketball — and the exact math behind the draft board.</p></div>
      <div style="display:flex;gap:10px">
        <a class="btn btn-ghost" href="#/players">Player DB →</a>
        <a class="btn btn-ghost" href="#/draft">Draft Room →</a>
      </div>
    </div>

    <div class="howto-card" style="margin-bottom:26px">
      <h3 class="card-title">${ICONS.ai} How the ranking works — step by step</h3>
      <ol>
        <li><b>Collect the 9 categories</b> for every player with at least 1 game this season: <code>PTS · REB · AST · STL · BLK · 3PM · TOV · FG% · FT%</code>.</li>
        <li><b>Convert each category to a z-score</b>: <code>z = (player value − league mean) ÷ standard deviation</code>. This puts 33 points and 12 rebounds on the same scale.</li>
        <li><b>Invert turnovers</b> (<code>z_TOV = −(raw z)</code>) because fewer is better, and <b>weight FG% &amp; FT% by volume</b> (attempts vs league average, capped at 2×) so efficient volume shooters rank correctly.</li>
        <li><b>Sum the nine z-scores</b> into the <b>PB Score</b> — one number for drafting decisions.</li>
        <li><b>Sort by PB Score</b> to get the overall <b>Rank</b>; per-position sort gives <b>PosR</b> for scarcity-aware drafting.</li>
        <li><b>Score the intangibles</b> at draft time: positional scarcity, tier drop-off (replacement value), your roster's weakest category, upside (age/advanced metrics) and risk (injury flag, sample size) are layered on top by the live recommendation engine.</li>
      </ol>
      <p style="color:var(--text-faint);font-size:.8rem;margin:10px 0 0">League format: 10 teams × 10 rounds (100 picks), PG/SG/SF/PF/C + 3 UTIL + 2 bench. Stats: season ${SEASON_LABEL(season)} per-game data (live, season-to-date) with advanced metrics, awards and draft history — rebuilt with every patch. High Score mode uses: PTS + REB×1.2 + AST×1.5 + STL×3 + BLK×3 + 3PM − TOV.</p>
    </div>

    ${groups.map(g => `
      <div class="glo-group">
        <div class="sec-label">${esc(g.label)}</div>
        <div class="glo-grid">${g.items.join("")}</div>
      </div>`).join("")}
  </div>`;
}

/* ================================================================
   ACCOUNT CHOOSER — game-branded auth page (modeled on account choosers)
   ================================================================ */
function renderAuthChooser() {
  if (API.ok === null) {   // probe once, then re-render with the right mode
    $("#main").innerHTML = `<div class="page skeleton-loading"><div><div class="ring"></div><div>Checking account service…</div></div></div>`;
    return void API.probe().then(renderAuthChooser);
  }
  const users = store.get("users", {});
  const cur = Auth.user();
  const apiMode = API.ok === true;

  const acctCard = (name, email) => `
    <button class="picker-row" data-acct="${esc(email)}">
      <div class="avatar as">${initials(name)}</div>
      <div class="who"><div class="nm">${esc(name)}</div>
      <div class="meta">${esc(email)}</div></div>
      <span style="color:var(--text-faint);font-weight:800">›</span>
    </button>`;

  $("#main").innerHTML = `
  <div class="page" style="max-width:560px;margin:0 auto">
    <div class="card card-pad" style="text-align:center;padding:34px 26px">
      <img src="assets/logo.png" alt="Project Basketball" style="width:72px;height:72px;object-fit:contain;filter:drop-shadow(0 8px 24px rgba(255,122,26,.35))" />
      <h1 style="font-size:1.6rem;font-weight:900;margin:14px 0 4px">${apiMode ? "Sign in to Project Basketball" : "Choose an account"}</h1>
      <p style="color:var(--text-dim);margin:0 0 24px;font-size:.92rem">${apiMode
        ? `Accounts are saved in the <b style="color:var(--orange-2)">Project Basketball database</b> — your draft and roster follow you on every device.`
        : `to continue to <b style="color:var(--orange-2)">Project Basketball</b> — drafts, rankings and progress tracking`}</p>

      ${apiMode ? `
      <div style="text-align:left">
        <div class="field"><label>Display name <span style="color:var(--text-faint);font-weight:600">(new accounts only)</span></label><input class="input" id="nf-name" placeholder="e.g. Coach Chase" /></div>
        <div class="field"><label>Email</label><input class="input" id="nf-email" type="email" placeholder="you@email.com" autocomplete="email" /></div>
        <div class="field"><label>Password</label><input class="input" id="nf-pass" type="password" placeholder="••••••••" autocomplete="current-password" /></div>
        <div class="form-err" id="nfErr"></div>
        <div style="display:flex;gap:10px;margin-top:4px">
          <button class="btn btn-primary" id="nfLogin" style="flex:1">Sign In</button>
          <button class="btn btn-ghost" id="nfSave" style="flex:1">Create Account</button>
        </div>
      </div>` : `
      <div style="text-align:left;border:1px solid var(--line-strong);border-radius:14px;overflow:hidden" id="acctList">
        ${cur ? acctCard(cur.name, cur.email) : ""}
        ${Object.entries(users).filter(([email]) => !cur || cur.email !== email).map(([email, u]) => acctCard(u.name || email.split("@")[0], email)).join("")}
      </div>

      <button class="picker-row" id="newAcct" style="margin-top:10px;border:1px dashed var(--line-strong);border-radius:12px">
        <div class="avatar">＋</div>
        <div class="who"><div class="nm">Use another account</div><div class="meta">Sign up or log in with email</div></div>
      </button>

      <div id="newForm" hidden style="text-align:left;margin-top:18px;border-top:1px solid var(--line);padding-top:16px">
        <div class="field"><label>Display name</label><input class="input" id="nf-name" placeholder="e.g. Coach Chase" /></div>
        <div class="field"><label>Email</label><input class="input" id="nf-email" type="email" placeholder="you@email.com" autocomplete="email" /></div>
        <div class="field"><label>Password</label><input class="input" id="nf-pass" type="password" placeholder="••••••••" autocomplete="current-password" /></div>
        <div class="form-err" id="nfErr"></div>
        <button class="btn btn-primary" id="nfSave" style="width:100%">Continue as this account</button>
      </div>`}

      <p style="color:var(--text-faint);font-size:.76rem;margin:20px 0 0">${apiMode
        ? `Passwords are stored salted &amp; hashed. Used only by Project Basketball.`
        : `Accounts are stored on this device and used only by Project Basketball.`} <a href="#/home" style="color:var(--text-dim)">Continue without signing in →</a></p>
    </div>
  </div>`;

  if (!apiMode) {
    $$("[data-acct]").forEach(b => b.onclick = () => {
      const email = b.dataset.acct;
      const u = Object.entries(users).find(([e]) => e === email);
      Auth.save({ email, name: (u && u[1].name) || email.split("@")[0], provider: u && u[1].provider ? u[1].provider : "email" });
      toast(`Signed in as ${Auth.user().name}`);
      renderUserZone();
      location.hash = "#/home";
    });
    $("#newAcct").onclick = () => { $("#newForm").hidden = !$("#newForm").hidden; $("#nf-name").focus(); };
    $("#nfSave").onclick = () => {
      const email = $("#nf-email").value.trim().toLowerCase();
      const pass = $("#nf-pass").value;
      const name = $("#nf-name").value.trim() || email.split("@")[0];
      if (!email.includes("@") || pass.length < 4) { $("#nfErr").textContent = "Valid email and a 4+ character password, please."; return; }
      const users2 = store.get("users", {});
      users2[email] = { name, provider: "email" };
      store.set("users", users2);
      Auth.save({ email, name, provider: "email" });
      toast(`Welcome, ${name}!`);
      renderUserZone();
      location.hash = "#/home";
    };
    return;
  }

  /* ---- API mode: real sign in / sign up against the server database ---- */
  const finish = async (d) => {
    store.set("token", d.token);
    Auth.save({ email: d.user.email, name: d.user.name, provider: "email", api: true });
    await Draft.pull();
    toast(`Welcome, ${d.user.name}!`);
    renderUserZone();
    location.hash = "#/home";
  };
  const creds = () => {
    const email = $("#nf-email").value.trim().toLowerCase();
    const pass = $("#nf-pass").value;
    const name = $("#nf-name").value.trim() || email.split("@")[0];
    return { email, pass, name };
  };
  $("#nfLogin").onclick = async () => {
    $("#nfErr").textContent = "";
    const { email, pass } = creds();
    if (!email.includes("@") || pass.length < 4) { $("#nfErr").textContent = "Valid email and a 4+ character password, please."; return; }
    $("#nfLogin").disabled = true;
    try {
      await finish(await API.req("login", { method: "POST", body: JSON.stringify({ email, password: pass }) }));
    } catch (e) { $("#nfErr").textContent = e.message; }
    $("#nfLogin").disabled = false;
  };
  $("#nfSave").onclick = async () => {
    $("#nfErr").textContent = "";
    const { email, pass, name } = creds();
    if (!email.includes("@") || pass.length < 4) { $("#nfErr").textContent = "Valid email and a 4+ character password, please."; return; }
    $("#nfSave").disabled = true;
    try {
      await finish(await API.req("signup", { method: "POST", body: JSON.stringify({ email, name, password: pass }) }));
    } catch (e) { $("#nfErr").textContent = e.message; }
    $("#nfSave").disabled = false;
  };
}

/* ================================================================
   MATCHUP SCHEDULE — timezone-aware
   Tip-off times arrive as UTC ISO instants (source: league scoreboard feed,
   fetched per league date). Every time renders in the viewer's chosen zone
   via Intl, so DST shifts resolve automatically. Day chips group by the
   viewer's LOCAL day, not the league's Eastern day.
   ================================================================ */
const Sched = { cache: {}, sel: null };
const TZ_KEY = "tz";
const TZ_LIST = [
  "America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles",
  "America/Sao_Paulo", "Europe/London", "Europe/Paris", "Europe/Berlin",
  "Africa/Cairo", "Asia/Dubai", "Asia/Kolkata", "Asia/Shanghai", "Asia/Tokyo",
  "Australia/Sydney", "Pacific/Auckland",
];
const deviceTz = () => Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
const tzOf = () => store.get(TZ_KEY, null) || deviceTz();
const tzLabel = (tz) => tz === deviceTz() ? "Your device (auto)" : (tz.split("/").pop() || tz).replace(/_/g, " ");
const fmtIn = (iso, tz, opts) => {
  try {
    const d = new Date(iso);
    if (isNaN(d.getTime())) return "—"; // never surface "Invalid Date"
    return new Intl.DateTimeFormat("en-US", { timeZone: tz, ...opts }).format(d);
  } catch { return "—"; }
};
/* local calendar day as a parseable ISO key: en-CA yields YYYY-MM-DD */
const localDayKey = (iso, tz) => {
  try {
    const d = new Date(iso);
    if (isNaN(d.getTime())) return "1970-01-01";
    return new Intl.DateTimeFormat("en-CA", { timeZone: tz, year: "numeric", month: "2-digit", day: "2-digit" }).format(d);
  } catch { return "1970-01-01"; }
};

/* map feed abbreviations onto the archive's team abbreviations */
const LEAGUE_ABBR = { BKN: "BRK", CHA: "CHO", SA: "SAS", PHX: "PHO", NO: "NOP", GS: "GSW", UT: "UTA", NY: "NYK", NOR: "NOP" };
function resolveTeam(srcAbbr, srcName) {
  const abbr = LEAGUE_ABBR[srcAbbr] || srcAbbr;
  if (teams.some(t => t.abbr === abbr)) return abbr;
  const words = (srcName || "").toLowerCase().replace(/[^a-z ]/g, "").split(/\s+/).filter(Boolean);
  const byName = teams.find(t => {
    const ours = t.name.toLowerCase();
    return words.length && words.every(w => ours.includes(w));
  });
  return byName ? byName.abbr : abbr;
}

function teamStrength(abbr) {
  const roster = players.filter(p => p.team === abbr).sort((a, b) => b.score - a.score).slice(0, 6);
  const rosterAvg = roster.length ? roster.reduce((s, p) => s + p.score, 0) / roster.length : 0;
  const t = teams.find(x => x.abbr === abbr);
  const net = t && t.ortg != null && t.drtg != null ? t.ortg - t.drtg : 0;
  return { rosterAvg, net };
}

/* PB prediction: roster meta + team net rating + home court */
function predictGame(homeAbbr, awayAbbr) {
  const H = teamStrength(homeAbbr), A = teamStrength(awayAbbr);
  const margin = (H.rosterAvg - A.rosterAvg) * 1.6 + (H.net - A.net) * 0.55 + 2.0;
  const prob = 1 / (1 + Math.exp(-margin / 3.4));
  const winner = prob >= 0.5 ? homeAbbr : awayAbbr;
  return {
    winner, prob: Math.round((prob > 0.5 ? prob : 1 - prob) * 100),
    why: margin > 6 ? "clearly stronger roster and efficiency profile" :
         margin > 2.5 ? "better aggregate roster meta" :
         margin > -2.5 ? "home court tips a close matchup" :
         "the visitor's roster meta outweighs home court",
  };
}

/* Feed dates are league (Eastern) dates; we pull one extra day on each side
   so late-night tip-offs land in the correct LOCAL day after conversion. */
async function fetchScheduleDay(dateStr, force) {
  if (!force && Sched.cache[dateStr]) return Sched.cache[dateStr];
  // leagueJsonT carries a hard timeout, so a slow/hung feed can never
  // leave the matchups spinner spinning forever — it degrades to the
  // error card with a Try again button instead.
  const d = await leagueJsonT(`https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=${dateStr}`, 9000);
  const games = (d.events || []).map(ev => {
    const st = ev.status || {}, type = st.type || {};
    const comps = (ev.competitions && ev.competitions[0] ? ev.competitions[0].competitors : []) || [];
    const homeC = comps.find(c => c.homeAway === "home") || {};
    const awayC = comps.find(c => c.homeAway === "away") || {};
    const home = resolveTeam(homeC.team?.abbreviation, homeC.team?.displayName);
    const away = resolveTeam(awayC.team?.abbreviation, awayC.team?.displayName);
    const state = type.state || "pre";
    const detail = (type.shortDetail || "").toLowerCase();
    const status = state === "post" ? "final" : state === "in" ? "live" :
      detail.includes("ppd") || detail.includes("postponed") ? "postponed" :
      detail.includes("canc") ? "canceled" : "pre";
    return {
      id: ev.id, kickoff: ev.date, status, detail: type.shortDetail || "",
      home, away, homeName: homeC.team?.displayName || home, awayName: awayC.team?.displayName || away,
      homeScore: homeC.score, awayScore: awayC.score,
      homeRec: homeC.records?.find(r => r.type === "total")?.summary || "",
      awayRec: awayC.records?.find(r => r.type === "total")?.summary || "",
      predict: predictGame(home, away),
    };
  });
  Sched.cache["old:" + dateStr] = Sched.cache[dateStr] || [];
  Sched.cache[dateStr] = games;
  return games;
}

async function fetchScheduleWindow(days) {
  // fetch all days in parallel (each with its own timeout) — one round-trip
  // of latency instead of 8 sequential ones, so Matchups paints fast
  const results = await Promise.all(days.map(d => fetchScheduleDay(d)));
  return results.flat();
}

function renderSchedule() {
  const tz = tzOf();
  const et = "America/New_York";
  const windowDays = Array.from({ length: 8 }, (_, i) => {
    const d = new Date(); d.setDate(d.getDate() - 1 + i);
    return d.toISOString().slice(0, 10).replace(/-/g, "");
  });

  $("#main").innerHTML = `
  <div class="page">
    <div class="page-head">
      <div><h1 class="page-title">Upcoming <span class="accent">Matchups</span></h1>
      <p class="page-sub">Teams, dates and tip-off times — shown in <b style="color:var(--orange-2)">${esc(tzLabel(tz))}</b>. Days group by <i>your</i> local calendar, so a late tip-off past midnight still appears on your correct day.</p></div>
      <div style="display:flex;gap:8px;align-items:center">
        <div id="tzDD" aria-label="Time zone"></div>
        <button class="btn btn-ghost btn-sm" id="schRefresh" title="Re-fetch live schedule">↻</button>
      </div>
    </div>
    <div class="sched-days" id="schedDays" role="tablist" aria-label="Choose a day"></div>
    <div id="schedBody" aria-live="polite"></div>
    <p class="count-pill" style="display:block;margin-top:16px">Scheduling logic: tip-offs are stored as UTC instants from the league schedule, then formatted with the browser's Intl engine in the zone you pick — US, Europe, Asia, Oceania — so daylight-saving changes resolve automatically and never shift the stored data. Predictions: PB meta engine (top-6 roster score + net rating + home court).</p>
  </div>`;

  makeDropdown($("#tzDD"), {
    value: tz,
    placeholder: "Time zone",
    options: [{ value: deviceTz(), label: "Your device (auto)" },
      ...TZ_LIST.filter(z => z !== deviceTz())
        .map(z => ({ value: z, label: `${tzLabel(z)} · ${fmtIn(new Date().toISOString(), z, { hour: "numeric", minute: "2-digit" })}` }))],
    onChange: (v) => { store.set(TZ_KEY, v === deviceTz() ? null : v); renderSchedule(); },
  });
  $("#schRefresh").onclick = () => { Sched.cache = {}; renderSchedule(); };

  const gameCard = (g, localTimeStr) => {
    const st = { pre: "pre", live: "live", final: "final", postponed: "final", canceled: "final" }[g.status] || "pre";
    const stTxt = g.status === "postponed" ? "PPD" : g.status === "canceled" ? "CANC" :
      g.status === "pre" ? localTimeStr : (g.detail || (g.status === "live" ? "LIVE" : "Final"));
    const pickHome = g.predict.winner === g.home;
    const ph = pickHome ? g.predict.prob : 100 - g.predict.prob;
    const pa = 100 - ph;
    return `
    <div class="sched-card">
      <div class="head">
        <span>${fmtIn(g.kickoff, tz, { weekday: "short", month: "short", day: "numeric" })} · <span title="Arena local time (US Eastern)">${fmtIn(g.kickoff, et, { hour: "numeric", minute: "2-digit" })} ET</span></span>
        <span class="status-badge ${st}">${esc(stTxt)}</span>
      </div>
      <div class="match-row">
        <a class="club ${g.predict.winner === g.away ? "pick" : ""}" href="#/teaminfo/${g.away}" title="Open ${esc(g.awayName)} team page" style="text-decoration:none">
          <div class="abb">${esc(g.away)}</div>
          <div class="info"><div class="nm">${esc(g.awayName)}</div><div class="sub">away · roster →</div></div>
        </a>
        <span class="score">${g.status === "final" || g.status === "live" ? esc(g.awayScore ?? "—") : ""}</span>
      </div>
      <div class="match-row">
        <a class="club ${pickHome ? "pick" : ""}" href="#/teaminfo/${g.home}" title="Open ${esc(g.homeName)} team page" style="text-decoration:none">
          <div class="abb">${esc(g.home)}</div>
          <div class="info"><div class="nm">${esc(g.homeName)}</div><div class="sub">home · roster →</div></div>
        </a>
        <span class="score">${g.status === "final" || g.status === "live" ? esc(g.homeScore ?? "—") : ""}</span>
      </div>
      ${g.status === "postponed" || g.status === "canceled" ? `
        <div class="sched-note">Game ${g.status === "postponed" ? "postponed" : "canceled"} — excluded from PB stats and rankings; it reappears here with its rescheduled tip-off.</div>` : `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px">
        <span class="pick-chip">${ICONS.spark} PB pick: ${esc(g.predict.winner)} · ${g.predict.prob}%</span>
      </div>
      <div class="prob-row" aria-label="Win probability">
        <span style="color:${pickHome ? "var(--orange-2)" : "var(--text-dim)"}">${esc(g.home)}</span>
        <div class="prob-track"><i style="width:${ph}%" class="${pickHome ? "" : "lose"}"></i><i style="width:${pa}%" class="${!pickHome ? "" : "lose"}"></i></div>
        <span style="color:${!pickHome ? "var(--orange-2)" : "var(--text-dim)"}">${esc(g.away)}</span>
      </div>`}
      <div style="margin-top:2px"><a class="btn btn-ghost btn-sm" href="#/game/${g.id}" style="width:100%">🏀 Open the game center — full detail →</a></div>
      <div class="sched-note">${g.status === "pre" ? `<b>Why:</b> ${esc(g.predict.why)}. Tip-off ${localTimeStr} ${tz === deviceTz() ? "in your device's zone" : `in ${esc(tzLabel(tz))}`}.` :
        g.status === "live" ? "Game in progress — prediction locked before tip-off." : "Final result recorded."}</div>
    </div>`;
  };

  const paintView = async () => {
    const body = $("#schedBody");
    body.innerHTML = `<div class="card card-pad skeleton-loading"><div><div class="ring"></div><div>Loading matchups…</div></div></div>`;
    try {
      const all = await fetchScheduleWindow(windowDays);
      const byDay = {};
      all.forEach(g => {
        const key = localDayKey(g.kickoff, tz);
        (byDay[key] = byDay[key] || []).push(g);
      });
      const dayKeys = Object.keys(byDay).sort();
      const todayKey = localDayKey(new Date().toISOString(), tz);
      Sched.days = dayKeys.map(k => {
        const d = new Date(k + "T12:00:00");
        const diff = Math.round((d - new Date(todayKey + "T12:00:00")) / 864e5);
        return { key: k, label: diff === 0 ? "Today" : diff === 1 ? "Tomorrow" : d.toLocaleDateString("en-US", { weekday: "short" }), n: byDay[k].length };
      });
      if (!Sched.days.length) {
        $("#schedDays").innerHTML = "";
        body.innerHTML = `<div class="card card-pad"><div class="empty-state"><div class="big">🗓️</div><h3>No games scheduled</h3><p>No matchups found in the window — try Refresh later.</p></div></div>`;
        return;
      }
      if (!Sched.sel || !byDay[Sched.sel]) Sched.sel = todayKey in byDay ? todayKey : Sched.days[0].key;
      paintDays();
      const games = byDay[Sched.sel].sort((a, b) => new Date(a.kickoff) - new Date(b.kickoff));
      body.innerHTML = `<div class="sched-grid">${games.map(g => gameCard(g, fmtIn(g.kickoff, tz, { weekday: "short", hour: "numeric", minute: "2-digit" }))).join("")}</div>`;
    } catch (e) {
      body.innerHTML = `<div class="card card-pad"><div class="empty-state">
        <div class="big">📡</div><h3>Couldn't load the schedule</h3>
        <p>${esc(String(e.message || e))} — the live schedule service didn't respond. Your saved data is unaffected.</p>
        <button class="btn btn-primary" id="schRetry">Try again</button></div></div>`;
      $("#schRetry").onclick = () => { Sched.cache = {}; paintView(); };
    }
  };

  const paintDays = () => {
    $("#schedDays").innerHTML = Sched.days.map(d => `
      <button class="sched-day ${Sched.sel === d.key ? "active" : ""}" data-day="${d.key}" role="tab" aria-selected="${Sched.sel === d.key}">
        <span class="dow">${d.label}</span><span class="cnt">${d.n} games</span>
      </button>`).join("");
    $$("#schedDays [data-day]").forEach(b => b.onclick = () => { Sched.sel = b.dataset.day; paintView(); });
  };

  paintView();
}

/* ================================================================
   GAME PREVIEW + TEAM INFO — evidence-based matchup & roster hub
   Data: game summary feed (injuries, H2H series, leaders, venue),
   scoreboard for recent form, and the PB meta dataset for roster
   strength. No proprietary logos or images are used.
   ================================================================ */
/* The public shareable deployment serves the schedule/roster/league views;
   per-game analysis previews stay private to the local instance by default. */

const GameCache = {};
const FormCache = {};   // per-day recent-form results (finals never change)
const SumCache = {};    // per-event summary cache

function sscache() { try { return window.sessionStorage; } catch { return null; } }
function cacheGet(k) {
  if (k in GameCache) return GameCache[k];
  const ss = sscache();
  if (ss) { try { const v = ss.getItem("pb:" + k); if (v) { GameCache[k] = JSON.parse(v); return GameCache[k]; } } catch { /* ignore */ } }
  return undefined;
}
function cacheSet(k, v) {
  GameCache[k] = v;
  const ss = sscache();
  if (ss) { try { ss.setItem("pb:" + k, JSON.stringify(v)); } catch { /* quota — memory cache still holds */ } }
}

async function leagueJson(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`The game service returned ${r.status}`);
  return r.json();
}

/* fetch with an explicit timeout so no stage can hang the report.
   Uses AbortController when available; degrades to plain fetch otherwise. */
async function leagueJsonT(url, ms = 8000) {
  const hasAC = typeof AbortController !== "undefined" && typeof setTimeout !== "undefined";
  const ctl = hasAC ? new AbortController() : null;
  const timer = ctl ? setTimeout(() => ctl.abort("timeout"), ms) : null;
  try {
    const r = await fetch(url, ctl ? { signal: ctl.signal } : undefined);
    if (!r.ok) throw new Error(`The game service returned ${r.status}`);
    return await r.json();
  } finally {
    if (timer) clearTimeout(timer);
  }
}

/* recent form: last N finals per team from the scoreboard feed.
   Days fetch in PARALLEL and each day is cached individually, so games
   sharing recent history cost one combined round-trip. */
async function recentForm(gameDateISO, nDays = 3) {
  const days = Array.from({ length: nDays }, (_, i) => {
    const d = new Date(gameDateISO); d.setDate(d.getDate() - (i + 1));
    return d.toISOString().slice(0, 10).replace(/-/g, "");
  });
  const results = {};
  await Promise.all(days.map(async (day) => {
    let dayResults = cacheGet("form:" + day);
    if (dayResults) { Object.assign(results, dayResults); return; }
    try {
      const d = await leagueJson(`https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=${day}`);
      dayResults = {};
      for (const ev of (d.events || [])) {
        if (ev.status?.type?.state !== "post") continue;
        for (const c of (ev.competitions?.[0]?.competitors || [])) {
          const ab = LEAGUE_ABBR[c.team?.abbreviation] || c.team?.abbreviation;
          (dayResults[ab] = dayResults[ab] || []).push({ win: !!c.winner, score: c.score });
        }
      }
      cacheSet("form:" + day, dayResults);
      Object.assign(results, dayResults);
    } catch { /* one missed day is non-fatal */ }
  }));
  return results;
}

function formDots(list) {
  if (!list || !list.length) return `<span style="color:var(--text-faint)">no games</span>`;
  return `<span class="form-dots">${list.slice(0, 5).map(g => `<i class="${g.win ? "w" : "l"}">${g.win ? "W" : "L"}</i>`).join("")}</span>`;
}

const AVAIL = (status) => {
  const s = (status || "").toLowerCase();
  if (s.includes("suspend")) return { cls: "avail-out", label: "Suspended" };
  if (s === "out" || s.includes("out for season") || s.includes("injured")) return { cls: "avail-out", label: "Out" };
  if (s.includes("day-to-day") || s.includes("doubtful") || s.includes("questionable")) return { cls: "avail-dtd", label: status || "Day-to-Day" };
  if (s.includes("probable")) return { cls: "avail-dtd", label: "Probable" };
  return { cls: "avail-ok", label: "Available" };
};

function availabilityOf(p, injMap) {
  const inj = injMap[p.name];
  if (inj) return AVAIL(inj.status);
  if (p.inj) return { cls: "avail-dtd", label: `Limited — ${p.g} GP` };
  return { cls: "avail-ok", label: "Available" };
}

/* projected starting five: fit top-available players into position slots */
function projectedLineup(roster, injMap) {
  const pool = roster.slice().sort((a, b) => b.score - a.score);
  const r = emptyRoster();
  const starters = [], bench = [];
  for (const p of pool) {
    const a = availabilityOf(p, injMap);
    const slot = assignSlot(p, r);
    (slot === "BEN" ? bench : starters).push({ p, slot: slot === "UTIL" ? "UTIL" : slot, avail: a });
  }
  // depth-chart display order: PG, SG, SF, PF, C, UTIL
  const SLOT_ORDER = ["PG", "SG", "SF", "PF", "C", "UTIL"];
  starters.sort((x, y) => SLOT_ORDER.indexOf(x.slot) - SLOT_ORDER.indexOf(y.slot) ||
    (y.p.score || 0) - (x.p.score || 0));
  return { starters, bench };
}

/* ================================================================
   GAME CENTER — complete, accurate detail for every game (upcoming,
   live, or final). All six sections come from the live game summary
   feed: real box scores, real team totals, real shot-by-shot log,
   real starters/minutes and the full game feed. Auto-refreshes
   while the game is live; loading, empty and error states throughout.
   ================================================================ */
const GameView = {
  id: null, tab: "box", summary: null, stopped: false,
  timerMs: 12000, timer: null, misses: 0, lastOk: 0, state: "pre",
};

function gameStop() {
  GameView.stopped = true;
  if (GameView.timer) { clearInterval(GameView.timer); GameView.timer = null; }
}

function gameSummaryUrl(id) { return `https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=${id}`; }

/* parse one athlete's stat line against the feed's labels */
function parseAthleteRow(ath, labels) {
  const stats = ath.stats || [];
  const v = (i) => stats[i] != null ? String(stats[i]) : "";
  const idx = (k) => labels.indexOf(k);
  const split = (s) => { const [a, b] = String(s || "0-0").split("-"); return { m: Number(a) || 0, a: Number(b) || 0 }; };
  const min = v(idx("MIN"));
  const fg = split(v(idx("FG"))), tp = split(v(idx("3PT"))), ft = split(v(idx("FT")));
  const num = (k) => Number(v(idx(k))) || 0;
  return {
    id: ath.athlete?.id || "", name: ath.athlete?.displayName || "", short: ath.athlete?.shortName || "",
    pos: ath.athlete?.position?.abbreviation || "", jersey: ath.athlete?.jersey || "",
    starter: !!ath.starter, dnp: !!ath.didNotPlay, reason: ath.reason || "",
    min, pts: num("PTS"), reb: num("REB"), ast: num("AST"), stl: num("STL"), blk: num("BLK"),
    tov: num("TO"), pf: num("PF"), plusMinus: v(idx("+/-")),
    fgm: fg.m, fga: fg.a, tpm: tp.m, tpa: tp.a, ftm: ft.m, fta: ft.a,
    oreb: num("OREB"), dreb: num("DREB"),
    hasLine: stats.length > 0 && (fg.a > 0 || ft.a > 0 || num("REB") > 0 || num("AST") > 0 || num("PTS") > 0 || min && min !== "0" && min !== "00" && min !== "PT00M"),
    raw: { min, fg: v(idx("FG")), tp: v(idx("3PT")), ft: v(idx("FT")) },
  };
}

function boxscoreData(summary) {
  const sides = [];
  for (const side of (summary.boxscore?.players || [])) {
    const team = side.team || {};
    const rows = [];
    for (const st of (side.statistics || [])) {
      const labels = st.labels || st.names || [];
      for (const ath of (st.athletes || [])) {
        const row = parseAthleteRow(ath, labels);
        if (row.dnp && !row.hasLine) { rows.push({ ...row }); continue; }
        rows.push(row);
      }
    }
    const totals = {};
    for (const s of (summary.boxscore?.teams || [])) {
      if (String(s.team?.id) === String(team.id)) {
        for (const t of (s.statistics || [])) totals[t.name || t.label] = t.displayValue;
      }
    }
    sides.push({ team, abbr: resolveTeam(team.abbreviation, team.displayName), rows, totals });
  }
  return sides;
}

function gameHeaderOf(summary) {
  const comp = summary.header?.competitions?.[0] || {};
  const comps = comp.competitors || [];
  const h = comps.find(c => c.homeAway === "home") || {};
  const a = comps.find(c => c.homeAway === "away") || {};
  const type = summary.header?.competitions?.[0]?.status?.type || {};
  return {
    id: summary.header?.id, date: summary.header?.date || comp.date,
    state: type.state || "pre", detail: type.shortDetail || type.description || "",
    home: { abbr: resolveTeam(h.team?.abbreviation, h.team?.displayName), name: h.team?.displayName || "", score: h.score, winner: !!h.winner, id: h.team?.id },
    away: { abbr: resolveTeam(a.team?.abbreviation, a.team?.displayName), name: a.team?.displayName || "", score: a.score, winner: !!a.winner, id: a.team?.id },
    venue: summary.gameInfo?.venue?.fullName || "",
  };
}

async function renderGameBoard(_r, id) {
  let tab = null;
  const q = id.indexOf("?");
  if (q > -1) {
    const params = new URLSearchParams(id.slice(q + 1));
    tab = params.get("tab");
    id = id.slice(0, q);
  }
  const TABS = ["box", "perf", "cmp", "shots", "lineups", "plays"];
  if (TABS.includes(tab)) GameView.tab = tab; else GameView.tab = "box";
  GameView.id = id; GameView.summary = null; GameView.state = "pre";
  GameView.misses = 0; GameView.stopped = false; GameView.shotFilter = null;
  $("#main").innerHTML = `<div class="page"><div class="card card-pad skeleton-loading"><div><div class="ring"></div><div>Loading the game center…</div></div></div></div>`;

  const load = async () => {
    const d = await leagueJsonT(gameSummaryUrl(id), 9000);
    if (!d || !d.header) throw new Error("The game service returned no data for this game.");
    return d;
  };

  try {
    GameView.summary = await load();
  } catch (e) {
    $("#main").innerHTML = `<div class="page">
      <a class="back-link" href="#/schedule">← Back to matchups</a>
      <div class="card card-pad"><div class="empty-state">
        <div class="big">📡</div><h3>Game data couldn't load</h3>
        <p>${esc(String(e.message || e))} — the game service didn't respond. Nothing was changed; try again in a moment.</p>
        <button class="btn btn-primary" id="gcRetry">Retry</button>
        <a class="btn btn-ghost" href="#/schedule">Back to matchups</a>
      </div></div></div>`;
    $("#gcRetry").onclick = () => { gameStop(); renderGameBoard(_r, id); };
    return;
  }

  const paint = () => {
    const s = GameView.summary;
    const hd = gameHeaderOf(s);
    GameView.state = hd.state;
    const sides = boxscoreData(s);
    GameView.ctx = { s, hd, sides };
    const kick = hd.date ? fmtIn(hd.date, tzOf(), { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) : "";
    const pill = hd.state === "in" ? ["avail-ok", hd.detail || "LIVE"] :
      hd.state === "post" ? ["avail-dtd", hd.detail || "FINAL"] : ["avail-dtd", hd.detail || "Upcoming"];
    $("#main").innerHTML = `
    <div class="page">
      <a class="back-link" href="#/schedule">← Back to matchups</a>
      <section class="preview-hero" style="grid-template-columns:1fr auto 1fr">
        <div class="side"><div class="abb">${esc(hd.away.abbr)}</div><div class="nm">${esc(hd.away.name)}</div><div class="rec">${s.plays?.length ? `<span class="num" style="font-size:1.4rem;font-family:var(--mono)">${esc(hd.away.score ?? 0)}</span>` : "away"}</div></div>
        <div class="mid"><span class="avail-chip ${pill[0]}" id="gcPill">${esc(pill[1])}</span>
          <div class="time" style="font-size:.85rem;color:var(--text-dim);margin-top:6px">${esc(kick)}${hd.venue ? ` · ${esc(hd.venue)}` : ""}</div></div>
        <div class="side"><div class="abb" style="border-color:rgba(255,122,26,.5);color:var(--orange-2)">${esc(hd.home.abbr)}</div><div class="nm">${esc(hd.home.name)}</div><div class="rec">${s.plays?.length ? `<span class="num" style="font-size:1.4rem;font-family:var(--mono)">${esc(hd.home.score ?? 0)}</span>` : "home"}</div></div>
      </section>
      <div class="card" style="margin-top:12px">
        <div class="game-tabs" id="gameTabs" role="tablist" aria-label="Game sections">
          ${[["box", "Box Score"], ["perf", "Key Performers"], ["cmp", "Team Comparison"], ["shots", "Shot Log"], ["lineups", "Lineups"], ["plays", "Plays"]].map(([k, label]) =>
            `<button class="game-tab" role="tab" aria-selected="false" data-tab="${k}">${label}</button>`).join("")}
        </div>
        <div class="card-pad game-panel" id="gamePanel" aria-live="polite"></div>
      </div>
      <p class="count-pill" style="display:block;margin:12px 2px 0" id="gcNote">${hd.state === "pre" ? "Tip-off is upcoming — rosters, availability and matchup history are shown now; the box score fills in at tip-off and auto-refreshes through the final buzzer." : hd.state === "in" ? "Live game — stats and plays refresh automatically every few seconds." : "Final — complete box score, shot log and game feed."}</p>
    </div>`;

    $$("#gameTabs .game-tab").forEach(b => {
      b.setAttribute("aria-selected", String(b.dataset.tab === GameView.tab));
      b.setAttribute("aria-controls", "gamePanel");
      b.onclick = () => {
        GameView.tab = b.dataset.tab;
        $$("#gameTabs .game-tab").forEach(x => x.setAttribute("aria-selected", String(x === b)));
        paintTab();
      };
    });
    paintTab();
  };

  const paintTab = () => {
    const panel = $("#gamePanel");
    if (!panel || !GameView.ctx) return;
    panel.innerHTML = gameTabHTML(GameView.tab, GameView.ctx);
    const f = panel.querySelector("#shotFilters");
    if (f) f.onclick = (e) => {
      const b = e.target.closest("[data-shotf]");
      if (!b) return;
      GameView.shotFilter = b.dataset.shotf;
      paintTab();
    };
  };

  /* polling: live games refresh automatically; finals stop; pre-games idle longer */
  const schedulePoll = () => {
    if (GameView.timer) { clearInterval(GameView.timer); GameView.timer = null; }
    if (GameView.stopped) return;
    const ms = GameView.state === "in" ? 12000 : GameView.state === "pre" ? 45000 : 0;
    if (!ms) return;
    GameView.timer = setInterval(async () => {
      if (document.hidden || GameView.stopped) return;
      try {
        const d = await load();
        const was = GameView.state;
        GameView.summary = d;
        GameView.misses = 0; GameView.lastOk = Date.now();
        GameView.state = gameHeaderOf(d).state;
        paint();
        if (was !== "in" && GameView.state === "in") toast("Tip-off — the game center is live", "ok");
      } catch (e) {
        GameView.misses++;
        const pill = $("#gcPill");
        if (pill) {
          pill.className = "avail-chip avail-out";
          pill.textContent = `Connection trouble — retrying (${GameView.misses})`;
        }
        if (GameView.misses >= 4) { clearInterval(GameView.timer); GameView.timer = null; }
      }
    }, ms);
  };

  pageRefresh = () => { if (GameView.state === "in" && !GameView.timer && !GameView.stopped && Date.now() - GameView.lastOk > 12000) schedulePoll(); };
  pageCleanup = () => gameStop();
  paint();
  schedulePoll();
}

function gameTabHTML(tab, ctx) {
  const { s, hd, sides } = ctx;
  const empty = (msg, sub) => `<div class="empty-state" style="padding:26px"><div class="big">🏀</div><h3>${esc(msg)}</h3><p>${esc(sub || "")}</p></div>`;
  const home = sides.find(x => x.abbr === hd.home.abbr) || sides[1] || sides[0];
  const away = sides.find(x => x.abbr === hd.away.abbr) || sides[0];

  if (tab === "box") {
    if (!sides.length) return empty("No box score yet", "The box score appears when the game starts.");
    const table = (side, label) => {
      const withLine = side.rows.filter(r => r.hasLine).sort((a, b) => b.pts - a.pts || b.reb - a.reb);
      const dnp = side.rows.filter(r => !r.hasLine);
      return `
      <div class="lineup-panel">
        <div class="lp-head"><span class="nm">${esc(label)}</span><span class="count-pill">${withLine.length} players</span></div>
        <div class="table-scroll" style="border:none;border-radius:0">
        <table class="bs-table" style="min-width:640px" aria-label="Box score — ${esc(label)}">
          <thead><tr><th scope="col">Player</th><th scope="col">MIN</th><th scope="col">PTS</th><th scope="col">REB</th><th scope="col">AST</th><th scope="col">STL</th><th scope="col">BLK</th><th scope="col">TO</th><th scope="col">+/-</th><th scope="col">FG</th><th scope="col">3PT</th><th scope="col">FT</th></tr></thead>
          <tbody>
            ${withLine.map(r => `<tr>
              <td><div class="log-when"><a href="#/player/${pbIdFor(r)}" style="text-decoration:none;color:inherit;font-weight:700">${esc(r.name)}</a>${r.starter ? ' <span class="avail-chip avail-ok">start</span>' : ""}${r.pos ? ` <span class="pos-tag">${esc(r.pos)}</span>` : ""}</div></td>
              <td class="num">${esc(r.min || "—")}</td><td class="num"><b>${r.pts}</b></td><td class="num">${r.reb}</td><td class="num">${r.ast}</td>
              <td class="num">${r.stl}</td><td class="num">${r.blk}</td><td class="num">${r.tov}</td><td class="num">${esc(r.plusMinus || "—")}</td>
              <td class="num">${esc(r.raw.fg || "—")}</td><td class="num">${esc(r.raw.tp || "—")}</td><td class="num">${esc(r.raw.ft || "—")}</td></tr>`).join("")}
            <tr class="totals-row"><td>Team totals</td>
              <td class="num">—</td><td class="num">${esc(teamTotal(side, "points"))}</td><td class="num">${esc(teamTotal(side, "rebounds"))}</td><td class="num">${esc(teamTotal(side, "assists"))}</td>
              <td class="num">${esc(teamTotal(side, "steals"))}</td><td class="num">${esc(teamTotal(side, "blocks"))}</td><td class="num">${esc(teamTotal(side, "turnovers"))}</td><td class="num">—</td>
              <td class="num">${esc(teamTotal(side, "fieldGoalsMade-fieldGoalsAttempted") || "—")}</td>
              <td class="num">${esc(teamTotal(side, "threePointFieldGoalsMade-threePointFieldGoalsAttempted") || "—")}</td>
              <td class="num">${esc(teamTotal(side, "freeThrowsMade-freeThrowsAttempted") || "—")}</td></tr>
            ${dnp.length ? `<tr><td colspan="12" style="color:var(--text-faint)">Did not play: ${dnp.map(r => esc(r.name)).join(", ")}</td></tr>` : ""}
          </tbody>
        </table></div>
      </div>`;
    };
    return `<div class="lineup-cols">${table(away, "Away — " + hd.away.abbr)}${table(home, "Home — " + hd.home.abbr)}</div>`;
  }

  if (tab === "perf") {
    if (!sides.length) return empty("No performers yet", "Key performers appear once the game is underway.");
    const all = sides.flatMap(x => x.rows.filter(r => r.hasLine));
    if (!all.length) return empty("No stats recorded yet", "Player lines appear with the first stats of the night.");
    const lead = (k, label, unit) => {
      const ldr = all.slice().sort((a, b) => b[k] - a[k])[0];
      if (!ldr || !ldr[k]) return "";
      const max = Math.max(...all.map(r => r[k]), 1);
      const sideName = sides.find(x => x.rows.includes(ldr));
      return `<div class="factor-card"><div class="f-head"><span class="f-name">${label}</span><span class="f-verdict tie">${ldr[k]} ${unit}</span></div>
      <p><b>${esc(ldr.name)}</b> · ${esc(sideName?.abbr || "")} <span style="color:var(--text-faint)">${esc(ldr.raw.min || "")} MIN</span></p><div class="kp-bar" style="width:${Math.round(ldr[k] / max * 100)}%"></div></div>`;
    };
    return `<div class="factor-grid">
      ${lead("pts", "Points leader", "PTS")}${lead("reb", "Rebounds leader", "REB")}${lead("ast", "Assists leader", "AST")}${lead("blk", "Blocks leader", "BLK")}${lead("stl", "Steals leader", "STL")}${lead("tpm", "Threes leader", "3PM")}
    </div>
    <h3 class="card-title" style="margin:18px 0 10px">Top <span class="accent">performers</span></h3>
    ${all.slice().sort((a, b) => b.pts * 2 + b.reb * 1.2 + b.ast * 1.5 - (a.pts * 2 + a.reb * 1.2 + a.ast * 1.5)).slice(0, 6).map(r => `
      <div class="reco-item"><span class="rk">${r.pts}</span>
        <div class="who"><div class="nm"><a href="#/player/${pbIdFor(r)}" style="text-decoration:none;color:inherit">${esc(r.name)}</a></div>
        <div class="why">${esc(sides.find(x => x.rows.includes(r))?.abbr || "")} · ${r.reb} REB · ${r.ast} AST · ${esc(r.raw.fg || "")} FG</div></div>
        <span class="score-badge ${SCORE_TIER(r.pts / 3)}">${r.pts} pts</span></div>`).join("")}`;
  }

  if (tab === "cmp") {
    if (!sides.length) return empty("No team stats yet", "Team comparison fills in when the game starts.");
    const rows = [
      ["Points", "points", "high"], ["Field goals", "fieldGoalsMade-fieldGoalsAttempted", "high"],
      ["Field goal %", "fieldGoalPct", "high"], ["3-pointers", "threePointFieldGoalsMade-threePointFieldGoalsAttempted", "high"],
      ["3-point %", "threePointFieldGoalPct", "high"], ["Free throws", "freeThrowsMade-freeThrowsAttempted", "high"],
      ["Rebounds", "rebounds", "high"], ["Offensive rebounds", "offensiveRebounds", "high"],
      ["Assists", "assists", "high"], ["Turnovers (lower better)", "turnovers", "low"],
      ["Steals", "steals", "high"], ["Blocks", "blocks", "high"], ["Fouls (lower better)", "teamFouls", "low"],
    ];
    const th = teams.find(x => x.abbr === hd.home.abbr) || {}, ta = teams.find(x => x.abbr === hd.away.abbr) || {};
    const num = (v) => { if (v == null) return "—"; const x = parseFloat(v); return isNaN(x) ? v : x; };
    const body = rows.map(([label, key, dir]) => {
      const av = num(away?.totals[key]), hv = num(home?.totals[key]);
      let w = 0;
      if (typeof av === "number" && typeof hv === "number" && av !== hv) w = dir === "high" ? (av > hv ? 1 : 2) : (av < hv ? 1 : 2);
      const cell = (v, win) => `<td class="num ${win ? "best" : ""}" style="${win ? "color:var(--orange-2);font-weight:800" : ""}">${v ?? "—"}${win ? " ▲" : ""}</td>`;
      return `<tr><td class="label-cell">${label}</td>${cell(av, w === 1)}${cell(hv, w === 2)}</tr>`;
    }).join("");
    const seasonRows = [["Season ORtg", th.ortg, ta.ortg, "high"], ["Season DRtg", th.drtg, ta.drtg, "low"]]
      .map(([k, h, a2, dir]) => {
        let w = 0;
        if (h != null && a2 != null && h !== a2) w = dir === "high" ? (h > a2 ? 1 : 2) : (h < a2 ? 1 : 2);
        const cell = (v, win) => `<td class="num ${win ? "best" : ""}" style="${win ? "color:var(--orange-2);font-weight:800" : ""}">${v == null ? "—" : nf(v, 1)}${win ? " ▲" : ""}</td>`;
        return `<tr><td class="label-cell">${k}</td>${cell(h, w === 1)}${cell(a2, w === 2)}</tr>`;
      }).join("");
    return `<div class="table-scroll" style="min-width:0">
      <table style="min-width:480px" aria-label="Team comparison">
        <thead><tr><th scope="col">Metric</th><th scope="col">${esc(hd.away.abbr)}</th><th scope="col">${esc(hd.home.abbr)}</th></tr></thead>
        <tbody>${body}${seasonRows}</tbody>
      </table>
    </div>
    <div class="mini-note" style="padding:0 2px;margin-top:8px">Game totals are the official running stats; season ORtg/DRtg rows are PB context, not game data.</div>`;
  }

  if (tab === "shots") {
    const shots = shotLogEntries(s.plays || []);
    if (!shots.length) return empty("No shots logged yet", hd.state === "pre" ? "The shot log fills in from tip-off." : "Field-goal attempts appear here as they happen.");
    const f = GameView.shotFilter || "all";
    const filtered = shots.filter(sh => f === "all" ? true : f === "made" ? sh.made : f === "missed" ? !sh.made : f === "three" ? sh.three : sh.dunk);
    return `<div class="chip-filter" id="shotFilters" role="group" aria-label="Shot filter">
      ${[["all", "All"], ["made", "Made"], ["missed", "Missed"], ["three", "3PT"], ["dunk", "Dunks"]].map(([k, label]) =>
        `<button class="chip ${f === k ? "active" : ""}" data-shotf="${k}">${label}</button>`).join("")}
    </div>
    <div class="mini-note" style="margin:6px 2px">${filtered.length} attempts shown · newest first</div>
    ${filtered.map(sh => `
      <div class="pbp-item ${sh.made ? "score" : "miss"}">
        <span class="pbp-time">${esc(sh.period)} ${esc(sh.clock)}${sh.dist ? ` · ${sh.dist} ft` : ""}</span>
        <span class="pbp-txt">${esc(sh.text)}</span>
        <span class="${sh.made ? "shot-make" : "shot-miss"}">${sh.made ? "✓ +" + (sh.pts || (sh.three ? 3 : 2)) : "✗"}</span>
      </div>`).join("")}`;
  }

  if (tab === "lineups") {
    if (!sides.length) return empty("No lineup data yet", "Starters and minutes appear at tip-off.");
    const panel = (side, label) => {
      const withLine = side.rows.filter(r => r.hasLine).sort((a, b) => (b.starter - a.starter) || (parseFloat(b.min) || 0) - (parseFloat(a.min) || 0));
      const dnp = side.rows.filter(r => !r.hasLine);
      return `
      <div class="lineup-panel">
        <div class="lp-head"><span class="nm">${esc(label)}</span><span class="count-pill">${withLine.length} active</span></div>
        <div class="lineup-sec">
          <div class="sec-label">Starters</div>
          ${withLine.filter(r => r.starter).map(r => lineupLine(r)).join("") || `<div class="roster-line"><div class="who"><div class="meta">Not announced yet.</div></div></div>`}
        </div>
        <div class="lineup-sec">
          <div class="sec-label">Bench</div>
          ${withLine.filter(r => !r.starter).map(r => lineupLine(r)).join("") || `<div class="roster-line"><div class="who"><div class="meta">No bench minutes yet.</div></div></div>`}
        </div>
        ${dnp.length ? `<div class="rot-note"><b>Did not play:</b> ${dnp.map(r => esc(r.name)).join(", ")}${dnp.some(r => r.reason) ? ` — ${dnp.filter(r => r.reason).map(r => `${esc(r.name)} (${esc(r.reason)})`).join(", ")}` : ""}</div>` : ""}
      </div>`;
    };
    return `<div class="lineup-cols">${panel(away, "Away — " + hd.away.abbr)}${panel(home, "Home — " + hd.home.abbr)}
    <div class="mini-note" style="padding:0 2px">Starters and minutes are the real rotation as recorded — not projections.</div></div>`;
  }

  if (tab === "plays") {
    const plays = s.plays || [];
    if (!plays.length) return empty("No plays yet", hd.state === "pre" ? "The game feed starts flowing at tip-off." : "Play-by-play is unavailable for this game.");
    let period = null;
    const feed = plays.slice().reverse().map(p => {
      const pd = p.period?.displayValue || "";
      const head = pd && pd !== period ? `<div class="pbp-period">${esc(pd)}</div>` : "";
      period = pd;
      return `${head}<div class="pbp-item ${playKind(p)}">
        <span class="pbp-time">${esc(p.clock?.displayValue || "")}${p.awayScore != null ? ` · ${p.awayScore}–${p.homeScore}` : ""}</span>
        <span class="pbp-txt">${esc(p.text || p.shortDescription || "")}</span>
        ${p.scoringPlay ? `<span class="shot-make">+${p.scoreValue || 0}</span>` : ""}</div>`;
    }).join("");
    return `<div class="pbp-feed" aria-live="polite">${feed}</div>`;
  }

  return empty("Select a section");
}

function pbIdFor(row) {
  const norm = (n) => String(n || "").toLowerCase().replace(/[.'’-]/g, "").replace(/\s+(jr|sr|ii|iii|iv)$/, "").trim();
  const target = norm(row.name);
  const hit = players.find(p => norm(p.name) === target) ||
    players.find(p => norm(p.name).split(" ").slice(-1)[0] === target.split(" ").slice(-1)[0] && norm(p.name).split(" ")[0][0] === target.split(" ")[0][0]);
  return hit ? hit.id : "";
}

function teamTotal(side, key) {
  return side.totals?.[key] ?? "—";
}

function lineupLine(r) {
  return `
  <div class="roster-line">
    <div class="pos-chip">${esc(r.min || "—")}</div>
    <div class="who">
      <div class="nm"><a href="#/player/${pbIdFor(r)}" style="text-decoration:none;color:inherit">${esc(r.name)}</a></div>
      <div class="meta">${r.pts} PTS · ${r.reb} REB · ${r.ast} AST · ${esc(r.raw.fg || "—")} FG${esc(r.raw.tp && r.raw.tp !== "0-0" ? ` · ${r.raw.tp} 3PT` : "")}</div>
    </div>
    <span class="avail-chip ${r.starter ? "avail-ok" : "avail-dtd"}">${r.starter ? "starter" : "bench"}</span>
  </div>`;
}

function playKind(play) {
  const t = play.type?.text || "";
  if (play.scoringPlay && play.scoreValue >= 3) return "score3";
  if (play.scoringPlay && play.scoreValue === 2) return "score2";
  if (play.scoringPlay && play.scoreValue === 1) return "score1";
  if (/Block/i.test(t)) return "block";
  if (/Steal|Turnover/i.test(t)) return "turnover";
  if (/Rebound/i.test(t)) return "reb";
  if (/miss/i.test(play.text || "")) return "miss";
  return "";
}

function shotLogEntries(plays) {
  return (plays || []).filter(p => p.shootingPlay === true && !/free throw/i.test(p.type?.text || ""))
    .map(p => {
      const dist = (p.text.match(/(\d+)-foot/i) || [])[1] || null;
      const made = /makes/i.test(p.text || "");
      return { clock: p.clock?.displayValue || "", period: p.period?.displayValue?.slice(0, 1) || "", text: p.text || p.shortDescription || "",
        made, three: p.scoreValue === 3, dunk: /dunk/i.test(p.text || ""), dist, pts: p.scoreValue };
    });
}

/* Team overview & compatibility engine — roles, form, trends, synergy,
   and matchup-style compatibility, all derived from the PB meta dataset. */
const ROLE_DEFS = [
    ["Primary scorer", "pts"],
    ["Floor general", "ast"],
    ["Rim protector", "blk"],
    ["Floor spacer", "tpm"],
    ["Glass cleaner", "trb"],
    ["Perimeter stopper", "stl"],
  ];
function teamRoles(roster) {
  const roleDefs = ROLE_DEFS.map(([label, key]) => [label, key, p => p[key]]);
  const roles = {};
  const taken = new Set();
  roleDefs.forEach(([label, key]) => {
    const p = roster.slice().filter(x => !taken.has(x.id)).sort((a, b) => b[key] - a[key])[0];
    if (p) { roles[label] = p; taken.add(p.id); }
  });
  return roles;
}

function playerRoleOf(p, roles) {
  for (const [label, player] of Object.entries(roles)) if (player && player.id === p.id) return label;
  return "Rotation piece";
}

function teamProfile(abbr, roster, formList) {
  const top6 = roster.slice(0, 6);
  const zavg = {};
  ["pts", "trb", "ast", "stl", "blk", "tpm", "fg", "ft"].forEach(k => {
    zavg[k] = top6.reduce((s, p) => s + ((p.z && p.z[k]) || 0), 0) / Math.max(1, top6.length);
  });
  const CATL = { pts: "Scoring", trb: "Rebounding", ast: "Playmaking", stl: "Steals", blk: "Rim protection", tpm: "Three-point shooting", fg: "FG efficiency", ft: "FT reliability" };
  const strengths = Object.entries(zavg).sort((a, b) => b[1] - a[1]).slice(0, 2);
  const weaknesses = Object.entries(zavg).sort((a, b) => a[1] - b[1]).slice(0, 2);
  const wins = (formList || []).filter(g => g.win).length;
  const formTxt = formList && formList.length
    ? `${wins} of ${formList.length} recently — ${wins >= 3 ? "entering in strong form" : wins <= 1 ? "entering on a skid" : "steady form"}.`
    : "no recent completed games available — form is unknown.";
  // playstyle from composition
  const share3 = zavg.tpm + 0.5, sharePaint = (zavg.trb + zavg.blk) / 2, shareGuard = (zavg.ast + zavg.stl) / 2;
  const playstyle = share3 > sharePaint && share3 > shareGuard
    ? ["Perimeter-oriented", "They generate their edge from the arc and spacing — expect drive-and-kick looks and heavy three-point volume."]
    : sharePaint > shareGuard
    ? ["Interior-first", "Their edge comes from the paint: boards, blocks and second chances — expect post touches and crash-out rebounds."]
    : ["Balanced / guard-led", "Their edge flows through creation and pressure on the ball — expect pick-and-roll volume and live-dribble decisions."];
  const strategies = strengths.map(([k]) => ({
    tpm: "Space the floor — run drive-and-kick sets and hunt catch-and-shoot threes early.",
    trb: "Crash the glass — turn misses into second-chance points and limit the opponent's running.",
    blk: "Protect the paint — funnel drives into the shot-blocker and stay home on shooters.",
    ast: "Move the ball — early-season film shows assists correlate with their wins; keep everyone involved.",
    stl: "Pressure the ball — extend defenses and gamble in passing lanes to create transition chances.",
    pts: "Lean on the primary option — early and often; the offense flows best through their top scorer.",
    fg: "Take efficient looks — generate high-quality attempts rather than volume.",
    ft: "Attack the rim — draw fouls and cash in from the line.",
  }[k]) || "");
  // synergy: distinct role coverage among the top-6
  const roles = teamRoles(roster);
  const filled = Object.values(roles).filter(Boolean).length;
  const synergyScore = Math.round(filled / 6 * 100);
  const synergyTxt = synergyScore >= 80 ? "well-rounded — distinct specialists cover every job" :
    synergyScore >= 55 ? "solid — most roles covered, one or two shared by the same player" :
    "top-heavy — a few stars cover multiple roles, so depth matters if anyone sits";
  // role balance
  const gaps = ROLE_DEFS.filter(([label]) => !roles[label]).map(([label]) => label);
  // compatibility vs archetypes
  const compat = [
    ["vs pace-and-space teams", (zavg.tpm + zavg.stl) / 2 - 0.15, "Three-point volume and perimeter steals decide these games"],
    ["vs interior-heavy teams", (zavg.trb + zavg.blk) / 2 + 0.1, "Boards and rim protection decide these games"],
    ["vs defensive, slow-tempo teams", zavg.fg + zavg.ft - 0.2, "Half-court execution and free throws decide these games"],
    ["vs fast-break teams", (zavg.stl + zavg.tov) / 2, "Ball security vs takeaways decides these games"],
  ].map(([label, score, why]) => ({
    label,
    level: score >= 0.25 ? "Favorable" : score >= -0.1 ? "Even" : "Difficult",
    why,
  }));
  return { zavg, strengths, weaknesses, formTxt, playstyle, strategies, synergyScore, synergyTxt, gaps, compat, CATL, roles };
}

async function renderTeamInfo(_r, abbr) {
  abbr = (abbr || "").toUpperCase();
  const t = teams.find(x => x.abbr === abbr);
  const roster = players.filter(p => p.team === abbr).sort((a, b) => b.score - a.score);
  if (!t || !roster.length) {
    $("#main").innerHTML = `<div class="page"><div class="card card-pad"><div class="empty-state"><div class="big">🏀</div><h3>Team not found</h3><p><a href="#/schedule">Back to matchups</a></p></div></div></div>`;
    return;
  }
  $("#main").innerHTML = `<div class="page"><div class="card card-pad skeleton-loading"><div><div class="ring"></div><div>Loading team overview…</div></div></div></div>`;
  let formList = null, formErr = false;
  try { formList = (await recentForm(new Date().toISOString()))[abbr] || []; } catch { formErr = true; }

  const { starters, bench } = projectedLineup(roster, {});
  const net = t.ortg != null && t.drtg != null ? t.ortg - t.drtg : null;
  const prof = teamProfile(abbr, roster, formList);
  const roles = prof.roles;
  const line = (entry) => {
    const { p, slot } = entry;
    const star = isTeamStar(p);
    const avail = p.inj ? { cls: "avail-dtd", label: `Limited — ${p.g} GP` } : { cls: "avail-ok", label: "Available" };
    return `
    <div class="roster-line${star ? " star-line" : ""}">
      <div class="pos-chip">${esc(slot)}</div>
      ${avatarMarkup(p, { star })}
      <div class="who">
        <div class="nm"><a href="#/player/${p.id}" style="text-decoration:none;color:inherit">${esc(p.name)}</a>${star ? `<span class="star-icon" title="Team star — highest PB Score on the roster">${ICONS.star}</span>` : ""} ${injBadge(p)}</div>
        <div class="meta">${esc(playerRoleOf(p, roles))} · ${esc(p.pos)} · ${nf(p.pts)} PTS · ${nf(p.trb)} REB · ${nf(p.ast)} AST · score ${nf(p.score)}</div>
      </div>
      <span class="avail-chip ${avail.cls}">${esc(avail.label)}</span>
    </div>`;
  };
  $("#main").innerHTML = `
  <div class="page">
    <a class="back-link" href="#/schedule">← Back to matchups</a>
    <section class="preview-hero" style="grid-template-columns:1fr auto 1fr">
      <div class="side"><div class="abb">${esc(abbr)}</div><div class="nm">${esc(t.name)}</div><div class="rec">${t.w ?? "?"}-${t.l ?? "?"} · ${nf(t.ortg)} ORtg / ${nf(t.drtg)} DRtg ${net != null ? `(${net > 0 ? "+" : ""}${nf(net)} net)` : ""}</div></div>
      <div class="mid"><div class="time" style="font-size:.95rem">PB meta rank</div><div style="color:var(--orange-2);font-weight:900;font-family:var(--mono)">#${teams.slice().sort((a, b) => (b.w || 0) - (a.w || 0)).findIndex(x => x.abbr === abbr) + 1}</div>
      <div style="margin-top:8px">${formList && formList.length ? formDots(formList) : `<span class="avail-chip ${formErr ? "avail-out" : "avail-dtd"}">${formErr ? "form failed" : "no form data"}</span>`}</div></div>
      <div class="side"><div class="abb" style="border-color:rgba(255,122,26,.5);color:var(--orange-2)">${nf(roster.reduce((s, p) => s + p.score, 0) / roster.length)}</div><div class="nm" style="font-size:.85rem;color:var(--text-dim)">avg PB score</div></div>
    </section>

    <h2 class="page-title" style="font-size:1.2rem;margin:8px 0 12px">Team <span class="accent">overview &amp; compatibility</span></h2>
    <div class="factor-grid">
      <div class="factor-card"><div class="f-head"><span class="f-name">Recent form</span><span class="f-verdict ${winsTxt(formList).cls}">${winsTxt(formList).label}</span></div><p>${prof.formTxt}</p></div>
      <div class="factor-card"><div class="f-head"><span class="f-name">Playstyle</span><span class="f-verdict tie">${esc(prof.playstyle[0])}</span></div><p>${prof.playstyle[1]}</p></div>
      <div class="factor-card"><div class="f-head"><span class="f-name">Team synergy</span><span class="f-verdict ${prof.synergyScore >= 80 ? "a" : prof.synergyScore >= 55 ? "tie" : "b"}">${prof.synergyScore}%</span></div><p>${prof.synergyTxt.charAt(0).toUpperCase() + prof.synergyTxt.slice(1)}. ${prof.gaps.length ? `No distinct specialist for: <b>${prof.gaps.map(esc).join(", ")}</b>.` : "Every key role has a dedicated specialist."}</p></div>
      ${prof.strengths.map(([k]) => `<div class="factor-card"><div class="f-head"><span class="f-name">Strength — ${prof.CATL[k]}</span><span class="f-verdict a">+${nf(prof.zavg[k], 2)} z avg</span></div><p>${prof.strategies[k] || ""}</p></div>`).join("")}
      ${prof.weaknesses.map(([k]) => `<div class="factor-card"><div class="f-head"><span class="f-name">Weakness — ${prof.CATL[k]}</span><span class="f-verdict b">${nf(prof.zavg[k], 2)} z avg</span></div><p>Opponents will target this area — game plans should compensate before this becomes a weekly hole.</p></div>`).join("")}
      ${prof.compat.map(c => `<div class="factor-card"><div class="f-head"><span class="f-name">${esc(c.label)}</span><span class="f-verdict ${c.level === "Favorable" ? "a" : c.level === "Difficult" ? "b" : "tie"}">${esc(c.level)}</span></div><p>${esc(c.why)} — driven by this roster's category averages.</p></div>`).join("")}
    </div>
    <div class="reco-note" style="margin-top:12px"><b>How to read this:</b> strengths/weaknesses come from the average 9-cat z-scores of the top-6 ranked players; compatibility grades weigh those same averages against the archetype each style favors. Form covers the last completed games${formErr ? " — form failed to load this time, retry by reopening the page" : ""}. Trend context is limited to this season's data.</div>

    <h2 class="page-title" style="font-size:1.2rem;margin:22px 0 12px">Team <span class="accent">leaders</span></h2>
    <div class="factor-grid">
      ${[["Scoring", "pts", "PTS"], ["Rebounding", "trb", "REB"], ["Playmaking", "ast", "AST"], ["Steals", "stl", "STL"], ["Blocks", "blk", "BLK"], ["3PT", "tpm", "3PM"]].map(([label, k, unit]) => {
        const lg = roster.slice().sort((a, b) => b[k] - a[k])[0];
        return `<div class="factor-card"><div class="f-head"><span class="f-name">${label}</span><span class="f-verdict tie">${unit} ${nf(lg[k])}</span></div><p><b><a href="#/player/${lg.id}" style="color:inherit;text-decoration:underline">${esc(lg.name)}</a></b> leads the club.</p></div>`;
      }).join("")}
    </div>

    <h2 class="page-title" style="font-size:1.2rem;margin:24px 0 12px">Lineup &amp; <span class="accent">depth chart</span></h2>
    <div class="lineup-cols" style="grid-template-columns:1fr">
      <div class="lineup-panel">
        <div class="lp-head"><span class="nm">Roster, roles, rotation &amp; availability</span><span class="count-pill">${roster.length} players tracked</span></div>
        <div class="lineup-sec">
          <div class="sec-label">Projected starters <span style="text-transform:none;letter-spacing:0">· PB meta projection</span></div>
          ${starters.map(line).join("")}
        </div>
        <div class="lineup-sec">
          <div class="sec-label">Bench &amp; substitutes</div>
          ${bench.map(line).join("") || `<div class="roster-line"><div class="who"><div class="meta">No additional rostered players in the season data.</div></div></div>`}
        </div>
        <div class="rot-note">
          <b>Likely rotation changes:</b> the starters above are the top available players fitted to PG/SG/SF/PF/C. Players flagged <span class="avail-chip avail-dtd">Limited</span> carry small samples — expect their minutes to swing. Bench order follows PB score, which proxies coach trust: the first two names usually absorb the first rotation minutes.
        </div>
      </div>
    </div>
    <p class="count-pill" style="display:block;margin-top:12px">Projected lineups are statistical (PB meta), not official announcements. Roles are assigned from each player's leading category. Stats refresh with the live data pipeline.</p>
  </div>`;
}

function winsTxt(formList) {
  if (!formList || !formList.length) return { cls: "tie", label: "no data" };
  const w = formList.filter(g => g.win).length;
  return w >= 3 ? { cls: "a", label: `W${w}-L${formList.length - w} streak` } : w <= 1 ? { cls: "b", label: `W${w}-L${formList.length - w} slump` } : { cls: "tie", label: `W${w}-L${formList.length - w}` };
}

/* ================================================================
   LEGAL — terms, attribution, privacy, content protection
   ================================================================ */
function renderLegal() {
  $("#main").innerHTML = `
  <div class="page" style="max-width:860px">
    <div class="page-head"><div><h1 class="page-title">Legal &amp; <span class="accent">Attribution</span></h1>
    <p class="page-sub">Terms of use, copyright and privacy for Project Basketball.</p></div></div>
    <div class="card card-pad legal">
      <h3>Copyright</h3>
      <p>© 2026 Project Basketball. The interface, original written analysis, prediction models ("PB meta"), PB Score methodology, and code are original work. You may share the public link freely; you may not republish the site's code or content as your own product.</p>
      <h3>Content &amp; attribution</h3>
      <ul>
        <li><b>Game information:</b> scores, statistics, schedules and play descriptions shown here are standard game facts, displayed for personal, non-commercial informational use. This site is not affiliated with or endorsed by the NBA or any team.</li>
        <li><b>Player photographs:</b> loaded from publicly available encyclopedia pages where credited to their respective rights holders; used for identification purposes only. Some browsers/profiles may block them — the interface always falls back to generated monograms.</li>
        <li><b>Team names and abbreviations:</b> displayed as plain text for identification. No team logos, wordmarks, or proprietary imagery are reproduced.</li>
        <li><b>Player avatar glyphs:</b> the small symbols on some player avatars (e.g., an alien outline, a crown) are <b>original Project Basketball artwork</b> inspired only by each player's public nickname — they are <b>not</b> official player logos, brands, or licensed marks, and they never replace a player's photograph.</li>
      </ul>
      <h3>Terms of use</h3>
      <ul>
        <li>The site is provided "as is", without warranty of any kind. Statistical predictions are estimates for entertainment and analysis — <b>not</b> betting, financial, or medical advice.</li>
        <li>No scraping, bulk downloading, or automated harvesting of this site's pages or APIs. Rate-limit-friendly personal use only.</li>
        <li>Accounts are stored only in your browser's local storage; there is no server-side account database. Do not enter passwords you use elsewhere — this demo does not (and cannot) protect credentials.</li>
        <li>We may update these terms as the data pipeline evolves; the current page always reflects the latest version.</li>
      </ul>
      <h3>Privacy</h3>
      <p>Project Basketball stores your display name, saved players, drafts and time-zone preference <b>only in your browser's localStorage</b>. Nothing is transmitted to or stored on our side. Live game features make read-only requests to refresh scores; no third-party analytics or trackers are embedded.</p>
      <h3>Content protection</h3>
      <p>Player photographs and any third-party content remain the property of their respective owners and are used under identification/attribution conventions. Rights holders may request removal of any specific asset and it will be replaced with a generated monogram immediately.</p>
    </div>
  </div>`;
}

/* ================================================================
   LEGENDS — the all-time hall: 99 greatest primes, grouped by the
   team of each player's defining peak. Premium, celebratory layout.
   ================================================================ */
const LegendView = { group: "all", q: "" };

function legendsData() {
  return window.PB_LEGENDS || { groups: {}, players: [] };
}

function legendPhotoCard(l, size) {
  const ph = (l.action && (l.action.thumb || l.action.full)) ? l.action : (l.photo || {});
  const src = size === "full" ? (ph.full || ph.thumb) : (ph.thumb || ph.full);
  const fallback = avatarArt({ name: l.name, team: l.group });
  return `<div class="lg-photo ${size === "full" ? "lg-photo-full" : ""}">
    <div class="avatar lg-avatar" aria-hidden="true">${fallback}</div>
    ${src ? `<img src="${esc(src)}" alt="${esc(l.name)}" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">` : ""}
  </div>`;
}

function legendCredit(l) {
  const ph = (l.action && l.action.credit) ? l.action : (l.photo || {});
  if (!ph.credit || !ph.credit.title) return "";
  const url = ph.credit.url ? ` href="${esc(ph.credit.url)}" target="_blank" rel="noopener"` : "";
  return `<div class="lgm-credit">Prime-era in-game photo: <a${url}>${esc(ph.credit.title)}</a> (Wikimedia Commons)</div>`;
}

function renderLegends(_r, arg) {
  if (arg) { renderLegendProfile(_r, arg); return; }   // #/legends/<name> → profile page
  const L = legendsData();
  if (!L.players.length) {
    $("#main").innerHTML = `<div class="page"><div class="card card-pad"><div class="empty-state"><div class="big">⭐</div><h3>Legends dataset not loaded</h3><p>Reload the page — the legends file should load automatically.</p></div></div></div>`;
    return;
  }

  const paint = () => {
    const query = (LegendView.q || "").trim().toLowerCase();
    const matchQ = (l) => !query || `${l.name} ${l.nick} ${l.group}`.toLowerCase().includes(query);
    const players = L.players.filter(matchQ);
    const inGroup = LegendView.group === "all" ? players : players.filter(p => p.group === LegendView.group);
    // franchise groups sorted by their best (lowest) rank — no numeric tiers
    const groupOrder = [...new Set(players.map(p => p.group))]
      .sort((a, b) => Math.min(...players.filter(p => p.group === a).map(p => Number(p.num))) -
                      Math.min(...players.filter(p => p.group === b).map(p => Number(p.num))));
    const ranked = [...players].sort((a, b) => Number(a.num) - Number(b.num));

    let html = `
    <div class="page legends-page">
      <section class="legends-hero">
        <div class="lh-crown">${ICONS.star}</div>
        <h1>THE <span class="lg-gold">LEGENDS</span></h1>
        <p class="lead">The 99 greatest primes ever played, ranked No. 1 through No. 99 — each legend grouped under the franchise of his defining peak, from the sport's founding giants to today's ongoing careers.</p>
        <div class="lh-chips">
          <span class="lg-chip">99 ranked primes</span><span class="lg-chip">${groupOrder.length} franchises</span><span class="lg-chip">1948 – today</span>
        </div>
      </section>
      <div class="card card-pad lg-rank-card">
        <h3 class="card-title">${ICONS.chart} The Top 99 — <span class="accent">official prime-era ranking</span></h3>
        <p class="lg-rank-sub">No. 1 is the greatest prime ever; the bars taper to No. 99. Every row opens the full legend profile.</p>
        <div class="lg-rank-list" role="list" aria-label="Legends ranked 1 to 99">
          ${ranked.map(l => {
            const w = Math.max(6, Math.round((100 - Number(l.num)) / 99 * 100));
            return `<a class="lg-rank-row" role="listitem" href="#/legends/${encodeURIComponent(l.name)}" title="Open the full ${esc(l.name)} profile">
              <span class="lg-rank-num num">${esc("#" + l.num)}</span>
              <span class="lg-rank-name">${esc(l.name)}<small>${esc(L.groups[l.group] || "")}</small></span>
              <span class="ztrack lg-rank-track"><span class="lg-rank-fill" style="width:${w}%"></span></span>
            </a>`;
          }).join("")}
        </div>
      </div>
      <div class="lg-nav" role="tablist" aria-label="Legends franchises">
        <input class="input lg-search" id="lgQ" type="search" placeholder="Search a legend — name, nickname or team…" value="${esc(LegendView.q)}" aria-label="Search legends">
        <button class="lg-tab ${LegendView.group === "all" ? "active" : ""}" data-group="all">All franchises</button>
        ${groupOrder.map(g => {
          const best = Math.min(...players.filter(p => p.group === g).map(p => Number(p.num)));
          return `<button class="lg-tab ${LegendView.group === g ? "active" : ""}" data-group="${g}">${esc(L.groups[g] || g)} <small>#${best}</small></button>`;
        }).join("")}
      </div>
      <div id="lgBody">`;

    if (LegendView.group !== "all" && !inGroup.length) {
      html += `<div class="card card-pad" style="margin-top:14px"><div class="empty-state"><div class="big">🔍</div><h3>No legends match</h3><p>Try a different search or franchise.</p></div></div>`;
    }
    for (const g of groupOrder) {
      const gp = inGroup.filter(p => p.group === g);
      if (!gp.length) continue;
      html += `
        <div class="lg-group">
          <div class="lg-group-head"><span class="lg-group-name">${esc(L.groups[g] || g)}</span><span class="count-pill">${gp.length} legend${gp.length > 1 ? "s" : ""} · best #${Math.min(...gp.map(p => Number(p.num)))}</span></div>
          <div class="lg-grid">${gp.map(legendCard).join("")}</div>
        </div>`;
    }
    html += `
      <p class="count-pill" style="display:block;margin:18px 2px 0">Ranking shown exactly as curated; Jeremy Lin holds two entries for his two distinct primes (Linsanity and the 2012–16 run). Photographs are sourced reference images; ongoing careers use current photos, and injury-shortened primes say so in their story. Not affiliated with or endorsed by the NBA or any team.</p>
      </div>
    </div>`;

    $("#main").innerHTML = html;
    $$(".lg-tab").forEach(b => {
      b.onclick = () => { LegendView.group = b.dataset.group; paint(); };
    });
    const q = $("#lgQ");
    if (q) {
      q.oninput = () => { LegendView.q = q.value; paint(); const q2 = $("#lgQ"); q2.focus(); q2.setSelectionRange(q2.value.length, q2.value.length); };
    }
  };
  paint();
}

function renderLegendProfile(_r, arg) {
  const L = legendsData();
  if (!arg) { location.hash = "#/legends"; return; }
  const target = decodeURIComponent(arg).trim().toLowerCase();
  let l = L.players.find(p => p.name.toLowerCase() === target);
  if (!l) {
    // nickname fallback: one nick match opens that profile,
    // several matches filter the list by the nickname query
    const byNick = L.players.filter(p => (p.nick || "").toLowerCase().includes(target));
    if (byNick.length === 1) l = byNick[0];
    if (byNick.length > 1) {
      LegendView.group = "all"; LegendView.q = target;
      location.hash = "#/legends";
      return;
    }
  }
  if (!l) {
    $("#main").innerHTML = `<div class="page"><a class="back-link" href="#/legends">← Back to Legends</a><div class="card card-pad"><div class="empty-state"><div class="big">⭐</div><h3>Legend not found</h3><p>No legend profile matches that name.</p></div></div></div>`;
    return;
  }
  const ranked = [...L.players].sort((a, b) => Number(a.num) - Number(b.num));
  const idx = ranked.findIndex(p => p.num === l.num);
  const prev = ranked[idx - 1], next = ranked[idx + 1];
  const [c1, c2] = l.theme || ["#ffb547", "#1b1b1b"];
  const groupName = L.groups[l.group] || "";
  const surname = (l.name.split(" ").pop() || l.name).toUpperCase();
  const era = (() => {
    const ys = (l.prime.match(/\d{4}/g) || []).map(Number);
    if (!ys.length) return "";
    const decade = Math.floor(ys[0] / 10) * 10;
    return `the '${String(decade).slice(2)}s era`;
  })();
  const monogram = initials(l.name);

  $("#main").innerHTML = `
  <div class="page lg-profile" style="--lgc1:${esc(c1)};--lgc2:${esc(c2)}">
    <a class="back-link" href="#/legends">← Back to Legends</a>

    <section class="lgp-hero">
      <span class="lgp-watermark" aria-hidden="true">${esc(surname)}</span>
      <span class="lgp-edge" aria-hidden="true"></span>
      <div class="lgp-hero-grid">
        <div class="lgp-id">
          <div class="lgp-kicker"><span class="lgp-monogram">${esc(monogram)}</span><span class="lgp-franchise">${esc(groupName)}</span>${era ? `<span class="lgp-era">${esc(era)}</span>` : ""}</div>
          <h1>${esc(l.name)}</h1>
          <div class="lgm-nick">“${esc(l.nick)}”</div>
          <div class="lgp-facts">
            <span>${esc(l.pos)}</span><i></i><span>${esc(l.ht)}</span><i></i><span>${esc(l.teams)}</span>
          </div>
          <div class="lgp-prime">Prime window <b>${esc(l.prime)}</b>${l.ongoing ? " — current image reflects his active career" : ""}</div>
        </div>
        <div class="lgp-visual">
          <div class="lgp-seal" title="Ranked No. ${esc(l.num)} of the Top 99"><span>${esc("#" + l.num)}</span><small>RANK</small></div>
          ${legendPhotoCard(l, "full")}
          ${(l.gallery || []).length ? `
          <div class="lgp-gallery" aria-label="Extra era photos">
            ${l.gallery.map(g => `<a class="lgp-gitem" href="${esc(g.full)}" target="_blank" rel="noopener" title="${esc((g.credit || {}).title || "")}"><img src="${esc(g.thumb || g.full)}" alt="${esc(l.name)} — era photo" loading="lazy" referrerpolicy="no-referrer" onerror="this.parentElement.remove()"></a>`).join("")}
          </div>` : ""}
        </div>
      </div>
    </section>

    <div class="lgp-body">
      <section class="lgp-sec lgp-highlights">
        <h2><span class="lgp-secno">01</span> The prime, in moments</h2>
        <ol>${l.highlights.map(h2 => `<li>${esc(h2)}</li>`).join("")}</ol>
      </section>

      <section class="lgp-sec lgp-signature">
        <h2><span class="lgp-secno">02</span> Signature moments &amp; memorabilia</h2>
        <div class="lgp-siggrid">${l.signature.map((item, i2) =>
          `<div class="lgp-sig"><span class="lgp-sig-no">${String(i2 + 1).padStart(2, "0")}</span><p>${esc(item)}</p></div>`).join("")}</div>
      </section>

      <section class="lgp-sec lgp-stats">
        <h2><span class="lgp-secno">03</span> By the numbers</h2>
        ${(l.avg || []).some(v => v != null) ? `
        <div class="lgp-career" role="group" aria-label="Career averages">
          ${[["PPG", l.avg[0]], ["RPG", l.avg[1]], ["APG", l.avg[2]], [l.avg[3] || "—", null]].map(([lab, v]) =>
            `<div class="lgp-career-cell"><span class="k">${esc(String(lab))}</span><span class="v">${v == null ? "—" : nf(v, 1)}</span></div>`).join("")}
        </div>` : ""}
        ${l.peak ? `<div class="lgp-peak">${esc(l.peak)}</div>` : ""}
        <ul>${l.stats.map(st => `<li>${esc(st)}</li>`).join("")}</ul>
      </section>

      ${(l.rivalries || []).length ? `
      <section class="lgp-sec lgp-rivalries">
        <h2><span class="lgp-secno">04</span> Iconic rivalries &amp; battles</h2>
        <ul>${l.rivalries.map(rv => `<li>${esc(rv)}</li>`).join("")}</ul>
      </section>` : ""}
      <section class="lgp-sec lgp-awards">
        <h2><span class="lgp-secno">05</span> Honors shelf</h2>
        <div class="lgm-chips">${l.awards.map(a2 => `<span class="lg-award">${esc(a2)}</span>`).join("")}</div>
      </section>

      <section class="lgp-sec lgp-style">
        <h2><span class="lgp-secno">06</span> Playing style</h2>
        <blockquote class="lgp-quote"><p>${esc(l.style)}</p></blockquote>
      </section>

      <section class="lgp-sec lgp-legacy">
        <h2><span class="lgp-secno">07</span> Legacy &amp; impact</h2>
        <p class="analysis-text">${esc(l.legacy)}</p>
      </section>

      <section class="lgp-why">
        <span class="lgp-quote-mark" aria-hidden="true">”</span>
        <div>
          <h3>Why he belongs at No. ${esc(l.num)}</h3>
          <p>${esc(l.why)}</p>
        </div>
      </section>

      <div class="lgp-nav">
        ${prev ? `<a class="lgp-navlink" href="#/legends/${encodeURIComponent(prev.name)}"><small>No. ${prev.num}</small>${esc(prev.name)}</a>` : "<span></span>"}
        <a class="lgp-navlink all" href="#/legends"><small>All</small>Legends</a>
        ${next ? `<a class="lgp-navlink" href="#/legends/${encodeURIComponent(next.name)}"><small>No. ${next.num}</small>${esc(next.name)}</a>` : "<span></span>"}
      </div>
      ${(l.quote && l.quote.length === 2) ? `
      <figure class="lgp-quote2">
        <blockquote>“${esc(l.quote[0])}”</blockquote>
        <figcaption>— ${esc(l.quote[1])}</figcaption>
      </figure>` : ""}
      ${legendCredit(l)}
    </div>
  </div>`;
}

function legendNumBadge(l) {
  return `<span class="lg-num" title="All-time rank">${esc("#" + l.num)}</span>`;
}

function legendCard(l) {
  return `
  <a class="lg-card" href="#/legends/${encodeURIComponent(l.name)}" title="Open the full ${esc(l.name)} legend profile">
    <div class="lg-card-top">${legendNumBadge(l)}${l.ongoing ? '<span class="lg-live">● ongoing</span>' : ""}</div>
    ${legendPhotoCard(l)}
    <div class="lg-card-name">${esc(l.name)}</div>
    <div class="lg-card-nick">“${esc((l.nick || "").split(" / ")[0])}”</div>
    <div class="lg-card-meta">${esc(l.pos)} · ${esc(l.ht)} · ${esc(l.prime)}</div>
    <div class="lg-card-why">${esc(l.why)}</div>
    <div class="lg-card-team">${esc(legendsData().groups[l.group] || "")}</div>
  </button>`;
}


/* ================================================================
   LEAGUE (teams)
   ================================================================ */
function renderTeams() {
  const sorted = teams.slice().sort((a, b) => (b.w || 0) - (a.w || 0));
  $("#main").innerHTML = `
  <div class="page">
    <div class="page-head">
      <div><h1 class="page-title">League <span class="accent">Standings</span></h1>
      <p class="page-sub">Season ${SEASON_LABEL(season)} team records with offensive / defensive ratings — useful context for team-anchored picks.</p></div>
    </div>
    <div class="table-scroll" style="min-height:0">
      <table style="min-width:560px">
        <thead><tr><th>#</th><th>Team</th><th>W</th><th>L</th><th>ORtg</th><th>DRtg</th><th>Net</th></tr></thead>
        <tbody>${sorted.map((t, i) => `
          <tr><td class="num rk ${i < 3 ? "rk-" + (i + 1) : ""}">${i + 1}</td>
          <td class="tnm"><a href="#/teaminfo/${t.abbr}" style="text-decoration:none;color:inherit">${esc(t.name)}</a></td>
          <td class="num win">${t.w ?? "—"}</td><td class="num loss">${t.l ?? "—"}</td>
          <td class="num">${nf(t.ortg)}</td><td class="num">${nf(t.drtg)}</td>
          <td class="num">${t.ortg != null && t.drtg != null ? nf(t.ortg - t.drtg) : "—"}</td></tr>`).join("")}</tbody>
      </table>
    </div>
  </div>`;
}

/* ================================================================
   NAV + boot
   ================================================================ */
/* ---------------- settings (appearance) ---------------- */
const SET_KEY = "settings";
const SETTINGS_DEFAULTS = { theme: "auto", accent: "gold", font: "sans", density: "spacious", textsize: "normal", cardinfo: "detailed", shortcuts: true };
let SETTINGS = Object.assign({}, SETTINGS_DEFAULTS, store.get(SET_KEY, {}));

function applySettings(s) {
  const el = document.documentElement;
  const dark = s.theme === "dark" || (s.theme === "auto" && matchMedia("(prefers-color-scheme: dark)").matches);
  el.dataset.theme = dark ? "dark" : "light";
  el.dataset.accent = s.accent;
  el.dataset.font = s.font;
  el.dataset.density = s.density;
  el.dataset.textsize = s.textsize;
  el.dataset.cardinfo = s.cardinfo;
}
function saveSettings() { store.set(SET_KEY, SETTINGS); applySettings(SETTINGS); }
applySettings(SETTINGS);
matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", () => { if (SETTINGS.theme === "auto") applySettings(SETTINGS); });

function openSettings() {
  $("#settingsLayer").hidden = false;
  requestAnimationFrame(() => $("#settingsLayer").classList.add("open"));
  syncSettingsUI();
  $("#settingsClose").focus();
}
function closeSettings() {
  const layer = $("#settingsLayer");
  if (!layer || layer.hidden) return;
  layer.classList.remove("open");
  setTimeout(() => { layer.hidden = true; }, 180);
}
$("#settingsBtn").addEventListener("click", openSettings);
$("#settingsClose").addEventListener("click", closeSettings);
$("#settingsBackdrop").addEventListener("click", closeSettings);

function syncSettingsUI() {
  $$(".sp-seg").forEach(seg => {
    const key = seg.dataset.set;
    $$("button", seg).forEach(b => b.classList.toggle("active", b.dataset.v === String(SETTINGS[key])));
  });
  $$(".sp-swatches button").forEach(b => b.classList.toggle("active", b.dataset.v === String(SETTINGS.accent)));
  $("#spShortcuts").checked = !!SETTINGS.shortcuts;
}
$$(".sp-seg").forEach(seg => seg.addEventListener("click", (e) => {
  const b = e.target.closest("button[data-v]");
  if (!b) return;
  SETTINGS[seg.dataset.set] = b.dataset.v;
  saveSettings(); syncSettingsUI();
}));
$$(".sp-swatches").forEach(sw => sw.addEventListener("click", (e) => {
  const b = e.target.closest("button[data-v]");
  if (!b) return;
  SETTINGS.accent = b.dataset.v;
  saveSettings(); syncSettingsUI();
}));
$("#spShortcuts").addEventListener("change", (e) => { SETTINGS.shortcuts = e.target.checked; saveSettings(); });
$("#settingsReset").addEventListener("click", () => {
  SETTINGS = Object.assign({}, SETTINGS_DEFAULTS);
  saveSettings(); syncSettingsUI();
  toast("Settings restored to defaults", "ok");
});
/* keyboard shortcuts: ← / → move between legends, "/" focuses search,
   Esc closes the settings panel or returns from a legend profile */
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("#settingsLayer")?.hidden) { closeSettings(); return; }
  if (!SETTINGS.shortcuts) return;
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || "");
  if (location.hash.startsWith("#/legends/") && !$("#lgModal")) {
    const ranked = (window.PB_LEGENDS?.players || []).slice().sort((a, b) => Number(a.num) - Number(b.num));
    const name = decodeURIComponent(location.hash.split("/").pop() || "").trim().toLowerCase();
    let idx = ranked.findIndex(p => p.name.toLowerCase() === name);
    if (idx < 0) idx = ranked.findIndex(p => (p.nick || "").toLowerCase().includes(name));
    if (e.key === "ArrowRight" && idx > -1 && ranked[idx + 1]) location.hash = "#/legends/" + encodeURIComponent(ranked[idx + 1].name);
    if (e.key === "ArrowLeft" && idx > 0) location.hash = "#/legends/" + encodeURIComponent(ranked[idx - 1].name);
    if (e.key === "Escape") { location.hash = "#/legends"; closePicker(); }
  }
  if (e.key === "/" && !typing) {
    const q = $("#lgQ") || $("#pQ");
    if (q) { e.preventDefault(); q.focus(); q.select(); }
  }
});

setupAutoRefresh();
API.probe().then(ok => { if (ok) Auth.restore(); });   // cloud session, if any
DataSync.init();
renderUserZone();
navigate();
