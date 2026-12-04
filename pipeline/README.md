# wtwiki: data pipeline

Turns a checkout of the [War Thunder datamine](https://github.com/gszabi99/War-Thunder-Datamine) into JSON for the wiki. See [PLAN.md](../PLAN.md) §4 for how it fits into the project.

## Setup

```sh
cd pipeline
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
```

You need a git clone of the datamine **with history** back to the start of the release-gate window (2023-01-01 by default). The release gate reads that history; see below. A blobless clone (`git clone --filter=blob:none`) works and is much smaller, but slower on its first build because git fetches the old `shop.blkx` versions on demand.

## Build

```sh
.venv/bin/wtwiki build --datamine /path/to/War-Thunder-Datamine
```

The build reads files from the **latest live build** at or before `--ref` (default `HEAD`), not from the working tree, so it never publishes from a dev-server build.

| Output | Contents |
|---|---|
| `generated/data/meta.json` | Datamine version and date of the live build used, as-of date, counts by category and nation |
| `generated/data/vehicles.json` | Index of every public vehicle: name, nation, category, rank, BR per mode, roles, availability |
| `generated/data/vehicles/<id>.json` | Full record for one vehicle: names, tree position, economy (per-mode BR, repair, reward multipliers, research/purchase costs, crew training, modifications) |
| `generated/reports/release_gate.json` | **Maintainers only.** Units the release gate held back, and why. It names unreleased vehicles, so never publish or commit it. |

`generated/` is git-ignored.

Options: `--ref` (datamine commit or branch, default `HEAD`), `--as-of YYYY-MM-DD` (date the release gate checks against; default is today), `--since YYYY-MM-DD` (start of the history window), `--category ground` (repeatable), `--out`, `--report`, `--overrides`.

## Release gate

The project rule is that a vehicle appears only once it's officially released (PLAN.md §2). The datamine also records dev-server builds, and new vehicles first get the dev-server opening date as their `releaseDate`, so the date alone isn't safe. The gate works like this:

1. **Live builds only.** Builds with an odd minor version (2.61, 2.63, ...) are live; even ones (2.60, 2.62, ...) are dev-server builds. The wiki is built from the latest live build.
2. **Legacy vehicles** (in a tech tree in the first live build of the window) are public if their `releaseDate` has passed or they have none.
3. **New vehicles** are public only if their `releaseDate` has passed **and** is on or after the day they first appeared in a tech tree in a live build. An earlier date is a leftover dev-server date. A new vehicle with no date stays hidden.

The first-appearance dates come from git history each time and are never saved, because a saved list would name unreleased vehicles. Replaying this rule over every build since 2023 published nothing early since October 2024. It is strict, so a few released vehicles are held back (mostly event and special units) and some appear days late. Corrections go in [`config/release_overrides.toml`](config/release_overrides.toml), which is public, so only ever name released vehicles there. As a final check, the build fails if any public record mentions a held-back unit.

## Datamine files read

| File | Used for |
|---|---|
| `char.vromfs.bin_u/config/shop.blkx` | Tech trees: nation, category, rank, column, folder, availability flags |
| `char.vromfs.bin_u/config/wpcost.blkx` | Economy, BR (`economicRank*`), prerequisites, modifications |
| `char.vromfs.bin_u/config/unittags.blkx` | Release date, role tags |
| `lang.vromfs.bin_u/lang/units.csv` | Names |

BR is `economicRank / 3 + 1`, rounded to one decimal place.

`availability` is one of `research`, `starter`, `premium`, `squadron`, `event` or `limited` (a tree vehicle no longer obtainable, shown only to owners), plus `marketplace` when it can be traded there. `economy.prerequisite` comes only from the datamine's explicit `reqAir`. Prerequisites implied by tree position aren't worked out yet.

## Tests

```sh
.venv/bin/pytest                                     # synthetic fixtures only
WT_DATAMINE=/path/to/datamine .venv/bin/pytest       # also checks against real data
                                                     # (WT_DATAMINE_REF picks the branch, default HEAD)
```

The fixtures in `tests/conftest.py` are made up, so the repo doesn't copy game files. They include a small git history with live and dev builds for the release gate.
