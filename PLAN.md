# Better War Thunder Wiki — Project Plan

_Draft 3 · 2026-12-03 · datamine baseline: gszabi99 `2.61.0.59` (fork `Willt125/War-Thunder-Datamine`, in sync)_

## 1. Goal

One reference that gives a player everything they need to **learn a vehicle, choose what to research, and grind efficiently**, built from:

- **The old wiki's strengths:** community-written guidance ("Usage in battles", pros/cons, what each modification is worth, how to fight specific enemies), history, media, an editing culture.
- **The new wiki's strengths:** stats generated from game files instead of typed by hand, consistent layout, ammo and penetration tables, current data each patch.
- **Things neither does well:** stat and BR history across patches, economy maths (SL/RP per battle, grind time), side-by-side comparison, matchmaking context ("what will I actually fight at this BR?").

Main rule: **numbers come only from the pipeline, and prose comes only from people.** Data is never typed into an article. Articles never repeat a number; they pull it from the data with a placeholder (e.g. `{{stat:reload}}`) that the build fills in.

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

**Decided: unreleased vehicles are hidden until they're officially released** on the live game (not when they're announced or reach the dev server). The pipeline has a release gate (§4): a vehicle in the datamine is published only once it's confirmed live. Until then, the build creates no page or data entry for it, and leaves it out of tree, compare and matchmaking data. A CI check rejects any contribution that names an unreleased vehicle (its ID or its localized name).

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

Example: `germ_leopard_2a6` gives `economicRank*` 36 → BR 13.0; repair cost AB/RB/SB 4712/4567/5780; reward multipliers 1.57/1.96/2.08; RP multiplier 2.56; `reqAir` (the previous vehicle in the tree); modification tiers and costs. That already covers most of an economy panel.

**Prerequisites:** `wpcost.blkx` `reqAir` gives the prerequisite for most researchable vehicles. About 260 have none, some because `shop.blkx` marks them as having none (`reqAir: ""`) and others apparently because it's implied by their position in the tree. Working out the rule is Phase 1 tech-tree work, to be checked against the game.

**Not reliably in the files** (must be measured, sourced, or left out): flight performance curves (top speed and climb at altitude as the game shows them have to be computed from the FM; doable but hard), some matchmaking rules (partly server-side), and the actual time to research something (depends on player skill, so we model it and label it as an estimate).

## 4. Architecture

**Decided: a static site on GitHub Pages**, built from this repo. Edits are reviewed before they go live: contributors propose changes (with a visual editor or on GitHub), and changes go live when they're merged. We chose this over MediaWiki because the project is mostly generated data and interactive tools, and because review before publishing enforces the fairness and no-leaks rules before anything is public. The cost: contributors need a GitHub account, and there's no anonymous or instant editing.

```
 datamine fork ─► pipeline (Python) ─► data/*.json ─┐
 (full clone)     ingest → normalize                │
                  → derive → diff                   ├─► Astro build (GitHub Actions) ─► GitHub Pages
                  → release gate                    │        fills {{stat:…}} placeholders,
 contributors ─► visual editor (git CMS) / GitHub ─►│        builds tools, search index
                 = pull request ─► CI checks ─► merge
                                                    content/*.md
```

**Pipeline (Python, MIT licence).**
- **Ingest:** reads the full clone of the fork, with history (about 13.8 GB packed; disk space is fine). Only the paths in §3 are read. History comes from local `git log` / `git show`.
- **Normalize:** typed schemas (`Vehicle`, `Weapon`, `Shell`, `Modification`, `Economy`, `Sensor`). Datamine quirks are handled in one place, with tests built from real files.
- **Derive:** penetration over distance and angle, per-mode BR (`economicRank / 3 + 1`), stock vs. spaded repair cost, SL/RP-per-minute estimates, research costs, crew totals, matchmaking windows. Each computed value links to the formula it uses.
- **Diff:** what changed between each datamine version and the previous one.
- **Release gate:** decides which units are public. Findings from replaying the datamine history (2023 – 2026-12):
  - **The datamine includes dev-server builds.** Since 2023, even minor versions (2.44, 2.56, 2.60…) are dev-server builds. Some early builds of the following odd version are dev or release-candidate builds too, e.g. 2.49.0.4. Dev and live builds can interleave (2.27.2 / 2.28, Sep 2023).
  - **`releaseDate` (in `unittags.blkx`) isn't the live release date at first.** When a dev server opens, new vehicles carry the dev-server opening date. The date is moved to the real live date only at release. A gate of "in a tech tree and `releaseDate` has passed" would have published upcoming vehicles early during every dev period (293 times since Jan 2025).
  - **Rule (adopted, implemented in `pipeline/src/wtwiki/gate.py`):** a unit is public if it's in a tech tree in a **live build (odd minor version)**, and its `releaseDate` is **on or after the day it first appeared in a live build** and has passed. Vehicles in the tree before the history window, which may have no date, are public. New vehicles with no date stay hidden.
  - **Replay result:** no early publications since Oct 2024. The early cases were all in 2023 (when dev and live builds interleaved) or one day early in Mar 2024. Trade-offs: 84 units never become public under the rule. Most are event-mode, April Fools or killstreak units, which should be hidden anyway, but a few real vehicles need a `force_show` override. 74 vehicles appear more than 3 days after release.
  - **Needs state:** the date each unit first appeared in a live build. The build works it out from git history each time (about 8 s on the full clone) and never saves it, because a saved list would name unreleased vehicles. CI will use a blobless clone (`--filter=blob:none`) back to the start of the window, which fetches only the old `shop.blkx` versions it reads. The build always reads files from the latest live build, even when the newest datamine commit is a dev build.
  - Overrides go in `pipeline/config/release_overrides.toml`. The build fails if public data mentions a held-back unit. Unreadable release dates (e.g. year 40022 placeholders) count as the far future.

**Where data lives.**
- **Current data:** JSON generated at build time. It's never edited by hand.
- **Per-version snapshots** (for history and diffs): compact JSON, committed to a separate `data` branch, or a separate repo if it gets large, so `main` stays small for contributors.
- **Backfilling old versions:** run once, locally (needs the full clone). After that, CI only needs a blobless clone (history, but only the file versions it reads) to add one snapshot per update. GitHub runners don't have room for the full datamine.

**Site.** Astro, possibly with its Starlight docs theme:
- **Pages:** one page for every released vehicle, even when nobody has written a guide yet. Those pages show the data and a "write a guide for this vehicle" button.
- **Search:** Pagefind.
- **Interactive tools:** the compare tool, grind planner, pen calculator and tech tree are client-side components that read the same JSON.

**Content.**
- **Files:** one Markdown file per vehicle (`content/vehicles/<unit_id>.md`), plus pages for mechanics, modes and guides. Prose uses plain-text placeholders (`{{stat:reload}}`, `{{table:ammo}}`), which survive any editor and are filled in at build time.
- **Visual editor:** a git-based CMS gives contributors WYSIWYG editing in the browser. Each save becomes a pull request, including from non-members, through forks ("open authoring").
  - **Decided: Sveltia CMS** (which works with Decap's setup). It supports open authoring on GitHub (`open_authoring: true` with `publish_mode: editorial_workflow`), and its Markdown editor has a raw mode, which keeps placeholders intact.
  - GitHub sign-in needs its login helper, `sveltia-cms-auth`, which runs free on Cloudflare Workers. It must use a GitHub **OAuth app**: with a GitHub App, open authoring isn't supported. Ask contributors only for `public_repo` access. Until the helper is set up, editors can sign in with a personal access token.
  - **Still to test:** an edit from a non-member account, end to end; whether the rich-text mode keeps placeholders unchanged.
- **Other ways in:**
  - an "Edit on GitHub" link on every page;
  - issue forms for "report wrong data" and "suggest an edit", for people who'd rather not edit.
- **Discussion:** Giscus attaches a GitHub Discussions thread to each page, in place of wiki talk pages.
- **Licence:** contributions to `content/` are under CC BY-SA 4.0. `CONTRIBUTING.md` says so, and the PR template asks contributors to agree.

**Review and moderation** (checked before publishing, instead of reverted afterwards):
- **CI checks on every PR:**
  - the Markdown follows the page template's structure;
  - numbers that look like stats in prose get a warning ("use a placeholder");
  - names or IDs of unreleased vehicles fail the check (§2);
  - a list of words that suggest exploits gets flagged for a reviewer;
  - broken links, and placeholders that don't exist, fail the check.
- **Branch protection:** CODEOWNERS sets reviewers per area (ground, air, naval, mechanics).
- **Trusted editors:** their PRs to `content/` merge automatically once CI passes. This keeps contributions from waiting on one maintainer.
- **Policies:** written policies: fairness (§2), leaks, sourcing for real-world history, no restricted documents.

**Updates.** A scheduled Action checks the upstream datamine version. When it changes, the Action:
1. rebuilds the data and runs the release gate;
2. commits the snapshot and opens a "data update" PR with a readable diff;
3. labels articles whose numbers moved enough that the guidance might be out of date as **needs review**.

Merging that PR publishes the site.

**Hosting:** see §8a.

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
| **0. Spike** (1–2 wks) · _done_ | Full datamine clone; parser for `wpcost` + `shop` + `units.csv`; JSON for every unit with name, nation, rank, BR, economy; first release gate | Shows the pipeline works and finds data quirks early |
| **0b. Site skeleton** · _in progress_ | Astro site deployed to GitHub Pages through Actions; one generated vehicle page with placeholders filled in; CMS editing tested end to end (an edit from a non-member account becomes a PR, passes CI, is merged, and goes live) | Proves the data → build → edit → publish path |
| **1. Ground MVP** | Ground vehicles: a page for every released one, infobox, ammo/pen tables, tech tree, economy panel, modification tables, compare tool, search | **Decided: ground first** |
| **2. History** | Backfill version snapshots (locally), per-vehicle change log, BR-change feed, scheduled update Action | The feature that sets it apart |
| **3. Community content** | CONTRIBUTING + policies, CI checks, CODEOWNERS/trusted-editor auto-merge, Giscus, style guide, seed articles for about 20 popular vehicles, import of old-wiki sections where the licence allows | Check the old wiki's licence before importing anything |
| **4. Air + helis** | FMs, loadouts, missiles, radars, countermeasures; flight performance tables (computed from the FM, checked against in-game stat cards) | Hardest data work |
| **5. Naval + modes/MM** | Ships; mode pages; map/BR data; matchmaking explorer | Needs the research flagged in §3 |
| **6. Planner tools** | Grind planner, SL/RP rankings, premium-value guide | |

## 8. Risks and things to check

- **Licensing and IP.** Gaijin owns the game files and images. Read Gaijin's fan-content/EULA terms on datamined data and assets before publishing. Recommendation: use derived numbers freely (that's standard for fan sites), and limit image re-hosting to what the terms allow. The old wiki's text licence decides whether we can import any of it.
- **Name confusion.** Don't call it the "official" wiki, and don't use Gaijin branding in a way that looks official.
- **Data correctness.** Some datamine values aren't what the game applies (server-side overrides, mode multipliers). Every derived number gets a test against an in-game value we've checked by hand.
- **Disk.** Not a concern now (about 224 GB free). Still store compact snapshots rather than full datamine copies for each version, so the data stays fast to build and move.
- **Community.** A wiki only works if people write for it. Phase 3 needs a plan for recruiting writers (Reddit/Discord, crediting contributors).
- **Contribution friction.** Needing a GitHub account and waiting for a review will put off some casual editors. Mitigations: the visual editor, issue forms, trusted-editor auto-merge, and fast reviews early on.

## 8a. Hosting

**Decided: GitHub Pages**, deployed by a GitHub Actions workflow. Free for a public repo, no server to maintain.

- **Limits** (soft limits, to check against current GitHub docs): about 1 GB of published site and about 100 GB of traffic a month. Fine at launch. Watch armour-diagram images, and traffic spikes on patch days.
- **Fallback:** the output is a plain static site, so moving to Cloudflare Pages (or any static host) is a hosting change with no code changes. Do this if the limits are reached.
- **The one non-static part:** the CMS login helper (a Cloudflare Worker, free plan).
- **Domain:** optional. Start on `willt125.github.io/Better-War-Thunder-Wiki` and add a custom domain later if wanted.

## 9. Decisions

| # | Decision | Status |
|---|---|---|
| 1 | Unreleased vehicles | **Decided:** hidden until officially released on live |
| 2 | Stack | **Decided:** Python pipeline + Astro static site |
| 3 | Hosting | **Decided:** GitHub Pages (Cloudflare Pages as the fallback) |
| 4 | Contributions | **Decided:** PR-based. Visual editor (git CMS, open authoring) + GitHub editing + issue forms; review before publishing; trusted-editor auto-merge |
| 5 | Starting point | **Decided:** ground vehicles |
| 6 | Which CMS (Decap vs. Sveltia) | Open: test in Phase 0b |
| 7 | Snapshot storage (`data` branch vs. separate repo) | Proposed: `data` branch; move to a separate repo if it grows |
