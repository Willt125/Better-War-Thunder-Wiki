from datetime import date

import pytest

from wtwiki.economy import battle_rating, parse_economy
from wtwiki.gate import Decision, Overrides, decide, parse_release_date
from wtwiki.lang import LangTable, unit_names
from wtwiki.shop import parse_shop

from conftest import SHOP, UNITS_CSV, WPCOST


@pytest.mark.parametrize(
    "er, br", [(0, 1.0), (1, 1.3), (2, 1.7), (3, 2.0), (28, 10.3), (36, 13.0), (37, 13.3), (42, 15.0)]
)
def test_battle_rating(er, br):
    assert battle_rating(er) == br


def test_lang_names_and_fallbacks():
    table = LangTable.from_text(UNITS_CSV)
    assert unit_names(table, "tl_light_1") == {
        "name": "LT-1",
        "full_name": "Light Tank LT-1",
        "short_name": "LT-1",
        "class_name": "Light tank",  # non-breaking space normalized
    }
    assert table.get("tl_light_1_2", "French") == "Char léger"
    # Only a full name: every name falls back to it.
    assert unit_names(table, "tl_medium_1")["name"] == "Medium Tank MT-1"
    # Nothing at all: the unit ID.
    assert unit_names(table, "tl_unknown") == {
        "name": "tl_unknown", "full_name": "tl_unknown", "short_name": "tl_unknown"}


def test_shop_columns_folders_and_order():
    tree = parse_shop(SHOP)
    assert tree.warnings == []
    e = tree.entries
    assert set(e) == {
        "tl_light_1", "tl_light_2", "tl_light_3", "tl_medium_1", "tl_medium_2a",
        "tl_medium_2b", "tl_squadron_tank", "tl_premium_tank", "tl_event_tank", "tl_old_tank",
        "tl_plane_1",
    }
    assert (e["tl_light_3"].column, e["tl_light_3"].order) == (0, 2)
    assert e["tl_medium_2b"].folder == "tl_medium_group"
    assert (e["tl_medium_2b"].column, e["tl_medium_2b"].order) == (1, 2)
    assert e["tl_squadron_tank"].order == 3
    assert e["tl_light_1"].category == "ground" and e["tl_light_1"].nation == "testland"
    # A tree whose range is a single column (dict, not list).
    assert e["tl_plane_1"].category == "aviation"


def test_shop_duplicate_unit_warns():
    shop = {"country_a": {"army": {"range": [{"u1": {"rank": 1}}, {"u1": {"rank": 2}}]}}}
    tree = parse_shop(shop)
    assert tree.entries["u1"].rank == 1
    assert len(tree.warnings) == 1


def test_economy():
    eco = parse_economy(WPCOST["tl_light_2"])
    assert eco.research_cost == 10000 and eco.purchase_cost == 2000
    assert eco.prerequisite == "tl_light_1"
    assert eco.modes["arcade"].battle_rating == 3.0
    assert eco.modes["simulator"].battle_rating == 3.3
    assert eco.modes["realistic"].repair_cost == 150
    assert eco.modes["realistic"].repair_cost_spaded == 225
    assert eco.modes["simulator"].reward_multiplier == 1.5
    assert eco.crew.size == 4 and eco.crew.ace_cost_gold == 50
    assert [m.id for m in eco.modifications] == ["tank_tool_kit", "tank_new_gun"]  # by tier


def test_economy_tolerates_missing_fields():
    eco = parse_economy({"rank": 1})
    assert eco.modes["arcade"].battle_rating is None
    assert eco.modifications == [] and eco.prerequisite is None


AS_OF = date(2026, 12, 3)


FIRST_LIVE = date(2026, 11, 12)


@pytest.mark.parametrize(
    "in_tree, release, first_live, legacy, public",
    [
        (True, None, date(2023, 1, 5), True, True),  # legacy vehicle, no date
        (True, date(2020, 1, 1), date(2023, 1, 5), True, True),  # legacy vehicle, dated
        (True, date(2026, 12, 3), FIRST_LIVE, False, True),  # releases today
        (True, FIRST_LIVE, FIRST_LIVE, False, True),  # released the day it went live
        (True, date(2026, 12, 4), FIRST_LIVE, False, False),  # releases tomorrow
        (True, date(2026, 11, 1), FIRST_LIVE, False, False),  # leftover dev-server date
        (True, None, FIRST_LIVE, False, False),  # new and undated
        (True, date(2020, 1, 1), None, False, False),  # never in a live tree
        (False, date(2020, 1, 1), date(2023, 1, 5), True, False),  # not in a tree
    ],
)
def test_gate_rules(in_tree, release, first_live, legacy, public):
    assert decide("u", in_tree, release, first_live, legacy, AS_OF, Overrides()).public is public


def test_gate_holds_back_new_unobtainable_units():
    legacy = decide("u", True, None, date(2023, 1, 5), True, AS_OF, Overrides(), obtainable=False)
    new = decide("u", True, FIRST_LIVE, FIRST_LIVE, False, AS_OF, Overrides(), obtainable=False)
    shown = decide("u", True, FIRST_LIVE, FIRST_LIVE, False, AS_OF,
                   Overrides(force_show={"u": "event mode"}), obtainable=False)
    assert legacy.public and not new.public and shown.public
    assert "test-event" in new.reason


def test_gate_overrides_win():
    ov = Overrides(force_hide={"a": "delayed"}, force_show={"b": "live, see patch notes"})
    assert decide("a", True, None, FIRST_LIVE, True, AS_OF, ov) == Decision(False, "override: delayed")
    assert decide("b", True, date(2030, 1, 1), None, False, AS_OF, ov).public


def test_overrides_file(tmp_path):
    p = tmp_path / "o.toml"
    p.write_text('[force_hide]\na = "x"\n[force_show]\na = "y"\n')
    with pytest.raises(ValueError):
        Overrides.load(p)
    assert Overrides.load(tmp_path / "missing.toml") == Overrides()


def test_parse_release_date():
    assert parse_release_date("2026-11-11 00:00:00") == date(2026, 11, 11)
    assert parse_release_date(None) is None
    # Placeholder dates used to hide units count as the far future.
    assert parse_release_date("40022-04-01 00:00:00") == date.max
    assert parse_release_date("garbage") == date.max
