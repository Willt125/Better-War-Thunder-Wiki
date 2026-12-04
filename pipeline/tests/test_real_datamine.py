"""Checks against a real datamine checkout. Skipped unless WT_DATAMINE is set.

WT_DATAMINE must be a git clone with history (see history.py). Values here were
checked against the datamine at version 2.61.0.64. When the
game changes them, update the expected values (and confirm the new ones in game).
"""

import os
from datetime import date
from pathlib import Path

import pytest

from wtwiki.build import build
from wtwiki.datamine import Datamine
from wtwiki.history import scan
from wtwiki.markers import MarkerTable

MARKERS = Path(__file__).resolve().parents[1] / "config" / "name_markers.toml"

ROOT = os.environ.get("WT_DATAMINE")
pytestmark = pytest.mark.skipif(not ROOT, reason="WT_DATAMINE not set")


@pytest.fixture(scope="module")
def result():
    history = scan(Path(ROOT), os.environ.get("WT_DATAMINE_REF", "HEAD"))
    return build(Datamine(Path(ROOT), ref=history.latest.sha), history, date.today(),
                 markers=MarkerTable.load(MARKERS))


def test_counts_are_plausible(result):
    by_cat = result.meta["by_category"]
    assert set(by_cat) == {"ground", "aviation", "helicopters", "bluewater", "coastal"}
    assert by_cat["ground"] > 1000
    assert result.warnings == []  # includes: every name symbol is described, and the font builds
    assert result.symbol_font


def test_known_vehicle(result):
    leo = result.vehicles["germ_leopard_2a6"]
    assert leo["name"] == "Leopard 2A6"
    assert leo["nation"] == "germany" and leo["category"] == "ground" and leo["rank"] == 8
    assert leo["availability"] == ["research"]
    assert leo["economy"]["prerequisite"] == "germ_leopard_2a5"
    assert leo["economy"]["modes"]["realistic"]["battle_rating"] == 13.0


def test_starter_vehicle(result):
    assert result.vehicles["us_m2a4"]["availability"] == ["starter"]


def test_availability_labels(result):
    v = result.vehicles
    assert v["us_m8a1"]["availability"] == ["event", "marketplace"]
    assert v["cn_bt_5"]["availability"] == ["limited"]


def test_release_gate(result):
    # Units added without a release date (event-mode copies, special-mode units) stay hidden.
    # Don't name held-back units here: this file is public.
    assert result.excluded
    assert all(not u.startswith("nt_") for u in result.vehicles)
    new_undated = [u for u, why in result.excluded.items() if "no release date" in why]
    assert new_undated
