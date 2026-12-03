# Better War Thunder Wiki — Project Plan

_Draft 1 · 2026-12-02 · datamine baseline: gszabi99 `2.61.0.59` (fork `Willt125/War-Thunder-Datamine`, in sync)_

## 1. Goal

One reference that gives a player everything they need to **learn a vehicle, choose what to research, and grind efficiently**, built from:

- **The old wiki's strengths:** community-written guidance ("Usage in battles", pros/cons, what each modification is worth, how to fight specific enemies), history, media, an editing culture.
- **The new wiki's strengths:** stats generated from game files instead of typed by hand, consistent layout, ammo and penetration tables, current data each patch.
- **Things neither does well:** stat and BR history across patches, economy maths (SL/RP per battle, grind time), side-by-side comparison, matchmaking context ("what will I actually fight at this BR?").

Main rule: **numbers come only from the pipeline, and prose comes only from people.** Data is never typed into an article. Articles never repeat a number; they pull it from the data with a placeholder.

## 2. The fairness line

We publish what a player could learn from the game client UI, from playing, or from honest testing, just in a more convenient form. We don't publish anything that gives an edge the game's rules don't intend.

| ✅ In scope (fair) | ❌ Out of scope |
|---|---|
| Armour thickness, armour layout, module positions (the game already shows these in X-ray and Protection Analysis) | Map exploits: out-of-bounds spots, spots under the terrain, glitched positions, spawn-camping spots that rely on bugs |
| Shell data: penetration and ranges, velocity, fuse, explosive mass, angle behaviour | Bugs that give an unfair advantage (damage bugs, invulnerability, economy duplication), until they're fixed |
| Flight model, engine, mobility, reload, crew and repair data | Anything about anti-cheat, client tampering, or sound/visual files that reveal hidden information |
| Radar, missile, IRCCM and countermeasure parameters (these are documented game mechanics) | Restricted or classified real-world documents, in any form (we link to public sources only) |
| Economy: repair costs, reward and RP multipliers, research and purchase costs, crew training | Ways to farm events or bots that break event rules |
| BR per mode, matchmaking spread, which maps appear in which BR range, game-mode rules | Server-side information the player was never meant to have (other players' data, etc.) |
| BR and stat **history** from past datamine versions | |

**Open decision:** unreleased and dev-server vehicles that appear in the datamine. Recommendation: **hide them by default.** Show them only after they're announced (dev-blog or dev server), and mark them "subject to change". Never show vehicles that are only in the files and haven't been announced.

A bug report can mention a known exploit only to say "this is broken, don't rely on it". Never with steps to reproduce it.

## 3. What the datamine gives us (checked)

| Need | Source in datamine |
|---|---|
| Economy per vehicle (SL price, RP, repair per mode, reward/RP multipliers, crew training, BR = `economicRank*`, modification costs/tiers) | `char.vromfs.bin_u/config/wpcost.blkx` (33 MB, one key per unit) |
| Tech tree layout, folders, premiums/packs/squadron | `char.vromfs.bin_u/config/shop.blkx` |
| Role tags (light tank, interceptor, etc.) | `char.vromfs.bin_u/config/unittags.blkx` |
| Global reward rules, rank tables, crew skills | `warpoints.blkx`, `rank.blkx`, `crew_skills.blkx`, `modifications.blkx` |
| Ground vehicle physics, armour, crew, sights | `aces.vromfs.bin_u/gamedata/units/tankmodels/*.blkx` |
| Aircraft and helicopter flight models | `aces.vromfs.bin_u/gamedata/flightmodels/` |
| Ships | `aces.vromfs.bin_u/gamedata/units/ships/` |
| Guns, shells, belts, missiles, bombs | `aces.vromfs.bin_u/gamedata/weapons/` (+ subfolders) |
| Radars and sensors | `aces.vromfs.bin_u/gamedata/sensors/`, `units/radars/` |
| Countermeasures | `aces.vromfs.bin_u/gamedata/countermeasures/` |
| Names and descriptions (all languages) | `lang.vromfs.bin_u/lang/units.csv`, `units_weaponry.csv`, `units_modifications.csv`, `encyclopedia.csv` |
| Icons, tech tree images | `atlases.vromfs.bin_u/units`, `images.vromfs.bin_u` |
| Missions, maps, mode rules | `mis.vromfs.bin_u/gamedata`, `char…/mislist.blkx`, `game_settings.blkx` (**needs research**) |

Example: `germ_leopard_2a6` gives `economicRank*` 36 → BR 12.3; repair cost AB/RB/SB 4712/4567/5780; reward multipliers 1.57/1.96/2.08; RP multiplier 2.56; `reqAir` (the previous vehicle in the tree); modification tiers and costs. That already covers most of an economy panel.

**Not reliably in the files** (must be measured, sourced, or left out): flight performance curves (top speed and climb at altitude as the game shows them have to be computed from the FM; doable but hard), some matchmaking rules (partly server-side), and the actual time to research something (depends on player skill, so we model it and label it as an estimate).

## 4. Architecture

```
 datamine fork ──► ingest ──► normalize ──► derive ──► SQLite/JSON per version ──► site build ──► static site
 (sparse clone)   (blkx/csv)  (typed schema) (pen, econ,   + diff vs previous                  ▲
                                             grind, MM)      version                           │
                                                                        community prose (Markdown in git, PR review)
```

**Ingest.** Shallow, sparse clone of the fork that checks out only the paths in §3. The full repo is about 13.8 GB packed, and `/mnt/data` has 40 GB free (96% full), so a full clone is out. To build history, walk tagged versions with `git log -- <path>`, or use the GitHub API for specific files, instead of cloning everything.

**Normalize.** Python (dataclasses or pydantic), one schema per unit type: `Vehicle`, `Weapon`, `Shell`, `Modification`, `Economy`, `Sensor`. The datamine has quirks (repeated keys turned into lists, `_u` naming, `!#ui/...` image refs). Each one is handled in one place, with tests built from real files.

**Derive.** All computed numbers go here, each with a link to the formula it uses:
- Penetration over distance and angle (game armour-power tables first, de Marre / long-rod formulas only where the game uses them).
- BR = `economicRank / 3 + 1`, per mode.
- Effective repair cost (stock vs. spaded), SL and RP per minute estimates, research time model, crew training totals, "cost to spade".
- Matchmaking window (±1.0 BR) → which vehicles you meet and how often, given the tree.

**Versioning.** Every build is tied to a datamine version. Store compact per-version snapshots and generate **diffs**: BR changes, repair changes, shell changes, armour changes. This is the feature neither wiki has: *"what changed for my tank and when"*.

**Content.** One Markdown file per vehicle (and per mechanic or mode), in git. Pages use placeholders such as `{{stat:reload}}` and `{{table:ammo}}` that the build fills in, so prose never goes stale. Contributions come as PRs with a light review template. Sections follow the old wiki's best structure (§6).

**Site.** Static site generator (recommended: **Astro**: fast static output, islands for the interactive tools, good with Markdown). About 2,500+ unit pages, client-side search (Pagefind), no backend needed at first. Interactive tools (comparison, grind planner, pen calculator) run in the browser on the JSON.

**Updates.** A GitHub Action on the fork runs when the upstream datamine version changes: sync, rebuild data, publish a diff report, and flag articles whose numbers moved enough that the guidance might be out of date ("reload changed 7.1 → 6.5 s; review the Usage section").

## 5. Features, by player job

**Learn a vehicle**
- Stat panel per mode (AB/RB/SB), stock vs. spaded values side by side.
- Ammunition table: pen at 10/500/1000/2000 m and at 0/30/60°, velocity, explosive filler, fuse, and a short "what this round is for" note.
- Armour view: generated thickness diagrams for key angles (from the datamine models; the same thing the game shows in X-ray).
- Weak spots and "how to kill it" (community prose, checked against the data).
- Modification guide: what each module does in numbers, recommended order (community), cost.
- Crew, reload with Ace/Expert crews.

**Pick and grind a tree**
- Interactive tech tree with folders, premiums, and "required to unlock next rank" counts (`needBuyToOpenNextInTier*`).
- Grind planner: choose a target vehicle, get RP/SL needed, an estimated number of battles at your typical score, and which vehicle to use for research.
- Economy rankings: SL/min and RP/min estimates per vehicle and mode, plus repair-cost traps.
- Premium/squadron value: where a premium vehicle fits as a "grinder" for which part of the tree (BR and role match).

**Understand the game**
- Matchmaking: BR spread, uptier/downtier, how many enemy nations and vehicles share your window.
- Mode pages: AB/RB/SB rules, spawn points, ammo/repair rules, reward formulas (from `warpoints.blkx`).
- Mechanics pages: penetration types, spalling, fuse logic, radar modes, IRCCM. Explained once and linked from every vehicle.
- Patch history: per-vehicle and global "what changed" feed.

**Compare**
- Up to four vehicles side by side, with any stat, at a chosen mode and modification state.

## 6. Vehicle page template

1. Header: name, nation, rank, BR per mode, role tags, type (tree, premium, squadron, event), unlock path.
2. Summary (community): 2–3 sentences on how to play it.
3. Stats (generated): mobility, protection, firepower, crew, economy.
4. Armaments and ammo (generated tables + community "use X for Y").
5. Modifications (generated costs + community priority).
6. Usage in battles (community): playstyle, positioning, matchups at its BR.
7. Pros and cons (community, each tied to a data point when possible).
8. Matchmaking (generated): typical opponents at this BR.
9. History of changes (generated from datamine diffs).
10. Real history and media (community, public sources only).

## 7. Phases

| Phase | Output | Notes |
|---|---|---|
| **0. Spike** (1–2 wks) | Sparse clone; parser for `wpcost` + `shop` + `units.csv`; JSON for every unit with name, nation, rank, BR, economy | Shows the pipeline works and finds data quirks early |
| **1. Ground MVP** | Ground vehicles: stats, ammo/pen tables, tech tree, economy panel, compare tool, static site | Ground first: the data is the simplest and in highest demand |
| **2. History** | Back-fill version snapshots, per-vehicle change log, BR-change feed, update bot | The feature that sets it apart |
| **3. Community content** | Article template, contribution guide, review process, seed articles for about 20 popular vehicles, import of old-wiki sections where the licence allows | Check the old wiki's licence before importing anything |
| **4. Air + helis** | FMs, loadouts, missiles, radars, countermeasures; flight performance tables (computed from the FM, checked against in-game stat cards) | Hardest data work |
| **5. Naval + modes/MM** | Ships; mode pages; map/BR data; matchmaking explorer | Needs the research flagged in §3 |
| **6. Planner tools** | Grind planner, SL/RP rankings, premium-value guide | |

## 8. Risks and things to check

- **Licensing and IP.** Gaijin owns the game files and images. Read Gaijin's fan-content/EULA terms on datamined data and assets before publishing. Recommendation: use derived numbers freely (that's standard for fan sites), and limit image re-hosting to what the terms allow. The old wiki's text licence decides whether we can import any of it.
- **Name confusion.** Don't call it the "official" wiki, and don't use Gaijin branding in a way that looks official.
- **Data correctness.** Some datamine values aren't what the game applies (server-side overrides, mode multipliers). Every derived number gets a test against an in-game value we've checked by hand.
- **Disk.** `/mnt/data` is 96% full. Sparse clone plus compact snapshots; don't store full datamine copies per version.
- **Community.** A wiki only works if people write for it. Phase 3 needs a plan for recruiting writers (Reddit/Discord, crediting contributors).

## 9. Open decisions

1. Unreleased vehicles: hide until announced? (recommended: yes)
2. Stack: Python pipeline + Astro static site? (recommended)
3. Hosting: GitHub Pages / Cloudflare Pages (free, static) vs. our own server
4. Contribution model: git PRs only, or also an in-browser editor (e.g. Decap CMS) for non-technical writers?
5. First phase: ground first (recommended), or the vehicles you play most?
