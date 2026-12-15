# 🏀 Project Basketball — AI Fantasy Draft Assistant

An AI-powered fantasy basketball draft companion. It recommends the best players to draft based on your game mode and current draft position, and lets you browse recent stats and upcoming games for every NBA player.

## What is Fantasy Basketball?

A game where you draft NBA players in a snake draft — 10 teams, 10 rounds — then compare their stats across the week. Your roster is PG, SG, SF, PF, C + 3 UTIL flex slots (8 starters) plus 2 bench spots.

## What is This Game?

My game is where an AI will help you draft the best players, according to your game mode and what position you are in. You can also see the recent stats and upcoming games of each NBA player.

## What Does the AI Do?

The AI will give you the top 5 recommended players for your draft. It looks at this season's stats of an NBA player and compares them to others.

## Project Structure

- `app/` — the web app (HTML, CSS, JS, and data)
- `scripts/` — Python tooling (`serve_app.py` to run the app, `update_live.py` for live data updates, `build_legends.py` for legends data)
- `BASKETBALL STATS/archive/` — historical NBA stats datasets
- `LIVE-DATA-DESIGN.md` — live data design notes
- `basketball-stats.ipynb` — stats analysis notebook

## Getting Started

```bash
python3 scripts/serve_app.py
```

Then open the app in your browser.
