"""Build the wiki's vehicle data from a datamine checkout.

Outputs (in ``out``):
  meta.json               datamine version, as-of date, counts, name symbols
  vehicles.json           index of every public vehicle
  vehicles/<id>.json      one record per public vehicle
  fonts/wt-symbols.woff   the game's symbol font, cut down to the symbols in names

The release-gate report (``report``) lists units that were held back, so it
names unreleased vehicles. It is for maintainers only and must never be
published or committed.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from . import datamine as dm_files
from .datamine import Datamine
from .economy import parse_economy
from .gate import Overrides, decide, parse_release_date
from .history import LiveHistory
from .lang import unit_names
from .markers import SYMBOL_FONT, MarkerTable, clean_name, markers_report, subset_font, symbols_in
from .shop import TreeEntry, parse_shop

SCHEMA_VERSION = 1


class LeakError(Exception):
    """Public output mentions a unit that the release gate held back."""


@dataclass
class BuildResult:
    vehicles: dict[str, dict[str, Any]]
    excluded: dict[str, str]  # unit ID → reason
    excluded_names: dict[str, list[str]]  # unit ID → names; for the content check only
    meta: dict[str, Any]
    warnings: list[str]
    symbol_font: bytes | None = None
    markers_report: str = ""


def _hidden_unless_owned(entry: TreeEntry, wp: dict[str, Any]) -> bool:
    return bool(entry.fields.get("showOnlyWhenBought") or wp.get("showOnlyWhenBought"))


def _availability(entry: TreeEntry, wp: dict[str, Any]) -> list[str]:
    """How a player gets the vehicle.

    Event vehicles also carry ``gift`` and often ``costGold``. ``gift`` is a
    generic marker on non-tree vehicles, so event takes priority over premium.
    """
    f = entry.fields
    if f.get("isClanVehicle") or wp.get("isClanVehicle"):
        return ["squadron"]
    tags = []
    if f.get("event") or wp.get("event"):
        tags.append("event")
    elif wp.get("costGold") or f.get("gift") or wp.get("gift"):
        tags.append("premium")
    if f.get("marketplaceItemdefId"):
        tags.append("marketplace")
    if tags:
        return tags
    if _hidden_unless_owned(entry, wp):
        return ["limited"]  # tree vehicle no longer obtainable, shown only to owners
    return ["research" if wp.get("reqExp") else "starter"]


def _roles(tags_entry: dict[str, Any]) -> list[str]:
    tags = tags_entry.get("tags") or {}
    return sorted(t.removeprefix("type_") for t, on in tags.items() if on and t.startswith("type_"))


def build(
    dm: Datamine,
    history: LiveHistory,
    as_of: date,
    overrides: Overrides | None = None,
    categories: set[str] | None = None,
    markers: MarkerTable | None = None,
) -> BuildResult:
    overrides = overrides or Overrides()
    markers = markers or MarkerTable()
    shop = parse_shop(dm.blkx(dm_files.SHOP))
    wpcost = dm.blkx(dm_files.WPCOST)
    unittags = dm.blkx(dm_files.UNITTAGS)
    lang = dm.lang(dm_files.UNITS_LANG)
    warnings = list(shop.warnings)

    candidates = set(shop.entries) | set(overrides.force_show)
    decisions = {}
    for unit_id in sorted(candidates):
        tags = unittags.get(unit_id) or {}
        entry, wp = shop.entries.get(unit_id), wpcost.get(unit_id)
        limited = entry is not None and isinstance(wp, dict) and _availability(entry, wp) == ["limited"]
        decisions[unit_id] = decide(
            unit_id,
            in_tree=unit_id in shop.entries,
            release_date=parse_release_date(tags.get("releaseDate")),
            first_live=history.first_seen.get(unit_id),
            legacy=history.is_legacy(unit_id),
            as_of=as_of,
            overrides=overrides,
            obtainable=not limited,
        )
    public = {u for u, d in decisions.items() if d.public}
    excluded = {u: d.reason for u, d in decisions.items() if not d.public}

    vehicles: dict[str, dict[str, Any]] = {}
    for unit_id in sorted(public):
        entry = shop.entries.get(unit_id)
        wp = wpcost.get(unit_id)
        if entry is None or not isinstance(wp, dict):
            warnings.append(f"{unit_id}: public but missing from shop or wpcost; skipped")
            continue
        if categories and entry.category not in categories:
            continue
        tags = unittags.get(unit_id) or {}
        economy = parse_economy(wp)
        prereq = economy.prerequisite
        if prereq and prereq not in public:
            # Never point at a held-back unit; that would leak it.
            economy.prerequisite = None
        rd = parse_release_date(tags.get("releaseDate"))
        names = unit_names(lang, unit_id)
        vehicles[unit_id] = {
            "id": unit_id,
            "name": clean_name(names["name"]) or unit_id,
            "game_name": names["name"],  # as the game shows it, with insignia symbols
            "full_name": clean_name(names["full_name"]),
            "short_name": clean_name(names["short_name"]),
            **({"class_name": names["class_name"]} if "class_name" in names else {}),
            "nation": entry.nation,
            "category": entry.category,
            "rank": entry.rank,
            "roles": _roles(tags),
            "countries": sorted(t.removeprefix("country_") for t, on in (tags.get("tags") or {}).items()
                                if on and t.startswith("country_")),
            "release_date": rd.isoformat() if rd else None,
            "availability": _availability(entry, wp),
            "hidden_unless_owned": _hidden_unless_owned(entry, wp),
            "tree": {"column": entry.column, "order": entry.order, "folder": entry.folder},
            "economy": economy.to_dict(),
        }

    check_no_leaks(vehicles, excluded)
    excluded_names = {
        u: sorted({n for k, n in unit_names(lang, u).items() if k != "class_name" and n != u})
        for u in excluded
    }

    symbols = sorted({c for v in vehicles.values() for c in symbols_in(v["game_name"])})
    name_symbols = {c: markers.describe(c) for c in symbols}
    for c, d in name_symbols.items():
        if d["shape"] is None:
            warnings.append(f"name symbol {d['code_point']} isn't described in config/name_markers.toml")
    symbol_font = None
    if symbols:
        try:
            symbol_font = subset_font(dm.read_bytes(SYMBOL_FONT), set(symbols))
        except Exception as e:  # a missing or changed font shouldn't stop the data build
            warnings.append(f"couldn't build the symbol font from {SYMBOL_FONT}: {e}")

    meta = {
        "schema_version": SCHEMA_VERSION,
        "datamine_version": dm.version,
        "datamine_date": history.latest.date.isoformat() if history.latest else None,
        "as_of": as_of.isoformat(),
        "vehicle_count": len(vehicles),
        "by_category": dict(sorted(Counter(v["category"] for v in vehicles.values()).items())),
        "by_nation": dict(sorted(Counter(v["nation"] for v in vehicles.values()).items())),
        "name_symbols": name_symbols,
        "symbol_font": "fonts/wt-symbols.woff" if symbol_font else None,
    }
    return BuildResult(vehicles, excluded, excluded_names, meta, warnings, symbol_font,
                       markers_report(vehicles, markers))


def check_no_leaks(vehicles: dict[str, dict[str, Any]], excluded: dict[str, str]) -> None:
    """Fail if any public record mentions a held-back unit ID as a JSON value or key."""
    text = json.dumps(vehicles)
    leaked = sorted(u for u in excluded if f'"{u}"' in text)
    if leaked:
        raise LeakError(f"public data mentions {len(leaked)} held-back unit(s); see the release-gate report")


def _index_entry(v: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": v["id"],
        "name": v["name"],
        "game_name": v["game_name"],
        "nation": v["nation"],
        "category": v["category"],
        "rank": v["rank"],
        "battle_rating": {m: e["battle_rating"] for m, e in v["economy"]["modes"].items()},
        "roles": v["roles"],
        "availability": v["availability"],
    }


def _dump(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def write(result: BuildResult, out: Path, report: Path) -> None:
    vehicles_dir = out / "vehicles"
    if vehicles_dir.is_dir():
        for old in vehicles_dir.glob("*.json"):
            old.unlink()
    for unit_id, record in result.vehicles.items():
        _dump(vehicles_dir / f"{unit_id}.json", record)
    _dump(out / "vehicles.json", [_index_entry(v) for v in result.vehicles.values()])
    _dump(out / "meta.json", result.meta)
    font = out / "fonts" / "wt-symbols.woff"
    if result.symbol_font:
        font.parent.mkdir(parents=True, exist_ok=True)
        font.write_bytes(result.symbol_font)
    elif font.exists():
        font.unlink()
    report.mkdir(parents=True, exist_ok=True)
    (report / "name_markers.md").write_text(result.markers_report, encoding="utf-8")
    _dump(
        report / "release_gate.json",
        {
            "_warning": "Maintainers only. Lists unreleased vehicles: never publish or commit.",
            "datamine_version": result.meta["datamine_version"],
            "as_of": result.meta["as_of"],
            "excluded": result.excluded,
            "excluded_names": result.excluded_names,
            "warnings": result.warnings,
        },
    )
