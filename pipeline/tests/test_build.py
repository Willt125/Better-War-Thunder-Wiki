import json
from datetime import date

import pytest

from wtwiki.build import LeakError, build, check_no_leaks, write
from wtwiki.cli import main
from wtwiki.datamine import Datamine, DatamineError
from wtwiki.gate import Overrides
from wtwiki.history import HistoryError, is_live, parse_version, scan

from conftest import legacy_history

AS_OF = date(2026, 12, 3)


def test_build_gate_and_records(datamine_dir):
    result = build(Datamine(datamine_dir), legacy_history(), AS_OF)
    v = result.vehicles

    # Unreleased and non-tree units are held back.
    assert "tl_light_3" not in v and "tl_ai_target" not in v
    assert result.excluded["tl_light_3"].startswith("release date 2030-01-01")
    # tl_ai_target isn't in the shop, so it was never a candidate at all.
    assert "tl_ai_target" not in result.excluded

    lt = v["tl_light_1"]
    assert lt["name"] == "LT-1" and lt["class_name"] == "Light tank"
    assert lt["roles"] == ["light_tank"]
    assert lt["availability"] == ["starter"]
    assert v["tl_light_2"]["availability"] == ["research"]
    assert v["tl_squadron_tank"]["availability"] == ["squadron"]
    assert v["tl_premium_tank"]["availability"] == ["premium"]
    assert v["tl_premium_tank"]["hidden_unless_owned"] is True
    assert v["tl_event_tank"]["availability"] == ["event", "marketplace"]  # not "premium"
    assert v["tl_old_tank"]["availability"] == ["limited"]
    assert v["tl_premium_tank"]["roles"] == ["medium_tank"]  # false tags dropped
    assert v["tl_medium_2b"]["tree"] == {"column": 1, "order": 2, "folder": "tl_medium_group"}
    assert v["tl_light_2"]["economy"]["modes"]["realistic"]["battle_rating"] == 3.0

    assert result.meta["datamine_version"] == "9.99.0.1"
    assert result.meta["by_category"] == {"aviation": 1, "ground": 9}


def test_unreleased_name_never_leaks(datamine_dir):
    result = build(Datamine(datamine_dir), legacy_history(), AS_OF)
    text = json.dumps(result.vehicles)
    assert "tl_light_3" not in text and "LT-3 Secret" not in text


def test_prerequisite_on_held_back_unit_is_dropped(datamine_dir):
    ov = Overrides(force_hide={"tl_medium_1": "test"})
    result = build(Datamine(datamine_dir), legacy_history(), AS_OF, ov)
    assert result.vehicles["tl_medium_2a"]["economy"]["prerequisite"] is None


def test_leak_check():
    with pytest.raises(LeakError):
        check_no_leaks({"a": {"economy": {"prerequisite": "secret"}}}, {"secret": "unreleased"})
    check_no_leaks({"a": {"note": "secret_not_exact"}}, {"secret": "unreleased"})


def test_as_of_date_releases_vehicle(datamine_dir):
    result = build(Datamine(datamine_dir), legacy_history(), date(2030, 1, 1))
    assert "tl_light_3" in result.vehicles


def test_category_filter(datamine_dir):
    result = build(Datamine(datamine_dir), legacy_history(), AS_OF, categories={"aviation"})
    assert list(result.vehicles) == ["tl_plane_1"]


def test_write_outputs(datamine_dir, tmp_path):
    out, report = tmp_path / "out", tmp_path / "report"
    (out / "vehicles").mkdir(parents=True)
    (out / "vehicles" / "stale.json").write_text("{}")
    write(build(Datamine(datamine_dir), legacy_history(), AS_OF), out, report)

    assert not (out / "vehicles" / "stale.json").exists()
    index = json.loads((out / "vehicles.json").read_text())
    assert {e["id"] for e in index} >= {"tl_light_1", "tl_plane_1"}
    assert json.loads((out / "vehicles" / "tl_light_1.json").read_text())["id"] == "tl_light_1"
    # The held-back list goes only to the report directory.
    assert "tl_light_3" in (report / "release_gate.json").read_text()
    assert not any("tl_light_3" in p.read_text() for p in out.rglob("*.json"))


def test_versions():
    assert parse_version("2.33.0.60_new_format") == "2.33.0.60"
    assert parse_version("readme fix") is None
    assert is_live("2.61.0.59") and is_live("9.99.0.1")
    assert not is_live("2.60.0.12") and not is_live("9.100.0.1")


def test_history_scan(datamine_repo):
    h = scan(datamine_repo)
    assert h.latest.version == "9.99.0.1"  # the newest commit is a dev build
    assert h.window_start == date(2023, 1, 5)
    assert h.is_legacy("tl_light_1") and not h.is_legacy("tl_new_ok")
    assert h.first_seen["tl_new_ok"] == date(2026, 7, 1)  # not the dev build's date
    assert "tl_dev_only" not in h.first_seen


def test_history_errors(datamine_repo, tmp_path):
    with pytest.raises(HistoryError):
        scan(datamine_repo, since=date(2026, 7, 2))  # only a dev build in the window
    with pytest.raises(HistoryError):
        scan(tmp_path)  # not a git repo


def test_build_from_history(datamine_repo):
    h = scan(datamine_repo)
    dm = Datamine(datamine_repo, ref=h.latest.sha)
    assert dm.version == "9.99.0.1"
    result = build(dm, h, AS_OF)
    v, ex = result.vehicles, result.excluded
    assert "tl_new_ok" in v and "tl_light_1" in v
    assert "dev-server date" in ex["tl_new_stale"]
    assert "no release date" in ex["tl_new_undated"]
    assert "test-event" in ex["tl_new_test"]
    assert "tl_dev_only" not in v and "tl_dev_only" not in ex  # not in the live build at all
    assert result.meta["datamine_date"] == "2026-07-01"


def test_cli(datamine_repo, tmp_path, capsys):
    rc = main(["build", "--datamine", str(datamine_repo), "--out", str(tmp_path / "o"),
               "--report", str(tmp_path / "r"), "--as-of", "2026-12-03",
               "--overrides", str(tmp_path / "none.toml")])
    assert rc == 0
    out = capsys.readouterr().out
    assert "latest live build: 9.99.0.1 (2026-07-01)" in out
    assert "11 vehicles" in out  # 10 base + tl_new_ok


def test_not_a_datamine(tmp_path, datamine_repo):
    with pytest.raises(DatamineError):
        Datamine(tmp_path)
    with pytest.raises(DatamineError):
        Datamine(datamine_repo, ref="no-such-ref")
