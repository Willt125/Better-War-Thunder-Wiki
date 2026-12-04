"""Synthetic datamine fixtures.

These mirror the real file layouts with made-up units, so the tests don't copy
game files into the repo. Tests against a real checkout live in
test_real_datamine.py and run only when WT_DATAMINE is set.
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
from datetime import date
from pathlib import Path

import pytest

from wtwiki import datamine as files
from wtwiki.history import LiveHistory
from wtwiki.shop import parse_shop

SHOP = {
    "country_testland": {
        "army": {
            "range": [
                {
                    "tl_light_1": {"rank": 1},
                    "tl_light_2": {"rank": 2},
                    "tl_light_3": {"rank": 3},
                },
                {
                    "tl_medium_1": {"rank": 1},
                    "tl_medium_group": {
                        "image": "#ui/unitskin#tl_medium_group",
                        "tl_medium_2a": {"rank": 2},
                        "tl_medium_2b": {"rank": 2},
                    },
                    "tl_squadron_tank": {"rank": 2, "isClanVehicle": True, "reqFeature": "ClanVehicles"},
                    "tl_premium_tank": {"rank": 2, "gift": "pack", "showOnlyWhenBought": True},
                    "tl_event_tank": {"rank": 2, "gift": "pack", "event": "winter", "marketplaceItemdefId": 1},
                    "tl_old_tank": {"rank": 2, "showOnlyWhenBought": True},
                },
            ]
        },
        "aviation": {"range": {"tl_plane_1": {"rank": 1}}},
    }
}


def _wp(rank, er, prereq=None, **extra):
    entry = {
        "rank": rank,
        "value": 1000 * rank,
        "expMul": 1.2,
        "unitClass": "exp_tank",
        "economicRankArcade": er,
        "economicRankHistorical": er,
        "economicRankSimulation": er + 1,
        "repairCostArcade": 100,
        "repairCostHistorical": 150,
        "repairCostSimulation": 200,
        "repairCostFullUpgradedArcade": 150,
        "repairCostFullUpgradedHistorical": 225,
        "repairCostFullUpgradedSimulation": 300,
        "rewardMulArcade": 1.0,
        "rewardMulHistorical": 1.3,
        "rewardMulSimulation": 1.5,
        "crewTotalCount": 4,
        "trainCost": 500,
        "train2Cost": 1000,
        "train3Cost_gold": 50,
        "train3Cost_exp": 2000,
        "modifications": {
            "tank_new_gun": {"tier": 2, "reqExp": 900, "value": 1100, "costGold": 30},
            "tank_tool_kit": {"tier": 1, "reqExp": 300, "value": 400, "costGold": 10},
        },
        "weapons": {},
        "spare": {"value": 0},
    }
    if prereq:
        entry["reqAir"] = prereq
        entry["reqExp"] = 5000 * rank
    entry.update(extra)
    return entry


WPCOST = {
    "economicRankMax": 42,
    "tl_light_1": _wp(1, 0),
    "tl_light_2": _wp(2, 6, "tl_light_1"),
    "tl_light_3": _wp(3, 9, "tl_light_2"),  # unreleased: future release date
    "tl_medium_1": _wp(1, 1),
    "tl_medium_2a": _wp(2, 7, "tl_medium_1"),
    "tl_medium_2b": _wp(2, 7, "tl_medium_2a"),
    "tl_squadron_tank": _wp(2, 8, None, isClanVehicle=True),
    "tl_premium_tank": _wp(2, 8, None, costGold=900, gift="pack", showOnlyWhenBought=True),
    "tl_event_tank": _wp(2, 8, None, costGold=700, gift="pack", event="winter"),
    "tl_old_tank": _wp(2, 8, "tl_medium_1", showOnlyWhenBought=True),
    "tl_plane_1": _wp(1, 0, None, unitClass="exp_fighter"),
    "tl_ai_target": _wp(1, 0),  # not in any tree
}

UNITTAGS = {
    "tl_light_1": {"type": "tank", "tags": {"type_light_tank": True, "tank": True}},
    "tl_light_2": {"type": "tank", "releaseDate": "2024-05-01 00:00:00", "tags": {"type_light_tank": True}},
    "tl_light_3": {"type": "tank", "releaseDate": "2030-01-01 00:00:00", "tags": {"type_light_tank": True}},
    "tl_medium_1": {"type": "tank", "tags": {"type_medium_tank": True}},
    "tl_medium_2a": {"type": "tank", "releaseDate": "2020-01-01 00:00:00", "tags": {"type_medium_tank": True}},
    "tl_medium_2b": {"type": "tank", "tags": {"type_medium_tank": True}},
    "tl_squadron_tank": {"type": "tank", "tags": {"type_medium_tank": True}},
    "tl_premium_tank": {"type": "tank", "tags": {"type_medium_tank": True, "type_tank_destroyer": False}},
    "tl_event_tank": {"type": "tank", "tags": {"type_medium_tank": True}},
    "tl_old_tank": {"type": "tank", "tags": {"type_medium_tank": True}},
    "tl_plane_1": {"type": "aircraft", "tags": {"type_fighter": True}},
}

UNITS_CSV = "\n".join(
    [
        '"<ID|readonly|noverify>";"<English>";"<French>";"<Comments>";"<max_chars>"',
        '"tl_light_1_shop";"LT-1";"LT-1 fr";"";""',
        '"tl_light_1_0";"Light Tank LT-1";"";"";""',
        '"tl_light_1_1";"LT-1";"";"";""',
        '"tl_light_1_2";"Light tank";"Char léger";"";""',
        '"tl_light_3_shop";"LT-3 Secret";"";"";""',
        '"tl_medium_2b_shop";"\u2417MT-2B";"";"";""',
        '"tl_medium_1_0";"Medium Tank MT-1";"";"";""',
        '"tl_medium_2a_shop";"\u25cbMT-2A";"";"";""',
    ]
)


def symbol_font(chars: str = "\u2417\u25cb\u2582") -> bytes:
    """A tiny made-up font with a square glyph for each of ``chars``."""
    import io

    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    names = [".notdef"] + [f"g{ord(c):04x}" for c in chars]
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({ord(c): f"g{ord(c):04x}" for c in chars})
    glyphs = {}
    for name in names:
        pen = TTGlyphPen(None)
        pen.moveTo((100, 0)); pen.lineTo((100, 700)); pen.lineTo((700, 700)); pen.lineTo((700, 0)); pen.closePath()
        glyphs[name] = pen.glyph()
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({n: (800, 100) for n in names})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "Test Symbols", "styleName": "Regular"})
    fb.setupOS2()
    fb.setupPost()
    out = io.BytesIO()
    fb.save(out)
    return out.getvalue()


def write_datamine(root: Path, version: str, shop=SHOP, wpcost=WPCOST, unittags=UNITTAGS) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "version").write_text(version + "\n")
    for rel, data in [(files.SHOP, shop), (files.WPCOST, wpcost), (files.UNITTAGS, unittags)]:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data))
    lang = root / files.UNITS_LANG
    lang.parent.mkdir(parents=True, exist_ok=True)
    lang.write_text(UNITS_CSV, encoding="utf-8")
    font = root / "webUi.vromfs.bin_u" / "symbols_skyquake.ttf"
    font.parent.mkdir(parents=True, exist_ok=True)
    font.write_bytes(symbol_font())
    return root


@pytest.fixture
def datamine_dir(tmp_path: Path) -> Path:
    return write_datamine(tmp_path / "datamine", "9.99.0.1")


def legacy_history(window_start: date = date(2023, 1, 5)) -> LiveHistory:
    """History in which every unit in SHOP has been in a live tree since the window start."""
    units = parse_shop(SHOP).entries
    return LiveHistory(window_start, {u: window_start for u in units})


def _commit(root: Path, version: str, day: str) -> None:
    env = {**os.environ, "GIT_AUTHOR_DATE": f"{day}T12:00:00Z", "GIT_COMMITTER_DATE": f"{day}T12:00:00Z",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    for args in (["add", "-A"], ["commit", "-q", "-m", version]):
        subprocess.run(["git", "-C", str(root), *args], check=True, env=env)


def _with_units(units: dict[str, dict]) -> tuple[dict, dict, dict]:
    """SHOP/WPCOST/UNITTAGS plus extra rank-2 testland tanks: unit → releaseDate (or None).

    Units whose ID contains "test" are shown only to owners, like a test-event vehicle.
    """
    shop, wpcost, tags = copy.deepcopy(SHOP), dict(WPCOST), dict(UNITTAGS)
    for unit_id, rd in units.items():
        shop["country_testland"]["army"]["range"][0][unit_id] = {"rank": 2}
        if "test" in unit_id:
            shop["country_testland"]["army"]["range"][0][unit_id]["showOnlyWhenBought"] = True
        wpcost[unit_id] = _wp(2, 6, "tl_light_1")
        tags[unit_id] = {"type": "tank", "tags": {"type_light_tank": True}}
        if rd:
            tags[unit_id]["releaseDate"] = f"{rd} 00:00:00"
    return shop, wpcost, tags


@pytest.fixture
def datamine_repo(tmp_path: Path) -> Path:
    """A datamine git history with live (odd minor) and dev (even minor) builds.

    9.97.0.1  2023-01-05  live: the base units (legacy)
    9.98.0.1  2026-06-01  dev:  adds tl_new_ok and tl_new_stale, both dated with the dev date
    9.99.0.1  2026-07-01  live: tl_new_ok gets its real date; tl_new_stale keeps the dev date;
                                adds tl_new_undated and tl_new_test (shown only to owners)
    9.100.0.1 2026-08-01  dev:  adds tl_dev_only
    """
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    write_datamine(root, "9.97.0.1")
    _commit(root, "9.97.0.1", "2023-01-05")
    write_datamine(root, "9.98.0.1", *_with_units({"tl_new_ok": "2026-06-01", "tl_new_stale": "2026-06-01"}))
    _commit(root, "9.98.0.1", "2026-06-01")
    live = {"tl_new_ok": "2026-07-01", "tl_new_stale": "2026-06-01", "tl_new_undated": None,
            "tl_new_test": "2026-07-01"}
    write_datamine(root, "9.99.0.1", *_with_units(live))
    _commit(root, "9.99.0.1", "2026-07-01")
    write_datamine(root, "9.100.0.1", *_with_units({**live, "tl_dev_only": "2026-08-01"}))
    _commit(root, "9.100.0.1", "2026-08-01")
    return root
