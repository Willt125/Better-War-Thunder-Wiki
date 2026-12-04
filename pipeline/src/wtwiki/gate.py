"""Release gate: decides which units may appear on the wiki.

Project rule (PLAN.md §2): a vehicle is shown only once it is officially released
on the live game. The wiki is built from the latest live build (see history.py),
and a unit is public when it is in a tech tree (``shop.blkx``) and either:

* it is a **legacy** unit (in the tree in the first live build of the history
  window) and its ``releaseDate`` has passed or it has none, or
* it is a **new** unit, its ``releaseDate`` has passed, and that date is on or
  after the day the unit first appeared in a live build. A date before then is
  a leftover dev-server date, so the unit stays hidden until the real date is set.

A new unit without a release date stays hidden, and so does a new unit with no
way to obtain it (shown only to owners, and not researchable, purchasable or an
event reward). Test events put unreleased vehicles on the live servers in that
state. A maintainer override in
``config/release_overrides.toml`` takes priority over all of this.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path


@dataclass(frozen=True)
class Decision:
    public: bool
    reason: str


@dataclass
class Overrides:
    force_hide: dict[str, str] = field(default_factory=dict)  # unit ID → reason
    force_show: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path | None) -> "Overrides":
        if path is None or not path.is_file():
            return cls()
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        hide = dict(data.get("force_hide", {}))
        show = dict(data.get("force_show", {}))
        if both := sorted(hide.keys() & show.keys()):
            raise ValueError(f"units in both force_hide and force_show: {', '.join(both)}")
        return cls(hide, show)


def parse_release_date(value: str | None) -> date | None:
    """Parse ``YYYY-MM-DD hh:mm:ss``.

    The datamine has used placeholder dates such as year 40022 to keep units
    hidden. Anything that isn't a normal date counts as the far future, so the
    unit stays held back.
    """
    if not value:
        return None
    try:
        return datetime.strptime(value[:10], "%Y-%m-%d").date()
    except ValueError:
        return date.max


def decide(
    unit_id: str,
    in_tree: bool,
    release_date: date | None,
    first_live: date | None,
    legacy: bool,
    as_of: date,
    overrides: Overrides,
    obtainable: bool = True,
) -> Decision:
    """Decide one unit.

    ``first_live`` is the date the unit first appeared in a tech tree in a live
    build; ``legacy`` is true if that was the first live build of the window.
    ``obtainable`` is false for a tree vehicle shown only to owners with no way
    to get it (availability ``limited``).
    """
    if unit_id in overrides.force_hide:
        return Decision(False, f"override: {overrides.force_hide[unit_id]}")
    if unit_id in overrides.force_show:
        return Decision(True, f"override: {overrides.force_show[unit_id]}")
    if not in_tree:
        return Decision(False, "not in any tech tree")
    if first_live is None:
        return Decision(False, "never in a tech tree in a live build")
    if release_date is not None and release_date > as_of:
        return Decision(False, f"release date {release_date} is after {as_of}")
    if legacy:
        if release_date is None:
            return Decision(True, "legacy vehicle, no release date")
        return Decision(True, f"legacy vehicle, released {release_date}")
    if release_date is None:
        return Decision(False, f"new since {first_live} and has no release date")
    if release_date < first_live:
        return Decision(False, f"release date {release_date} is before its first live build "
                               f"{first_live} (dev-server date)")
    if not obtainable:
        return Decision(False, "new and can't be obtained (shown only to owners), e.g. a test-event vehicle")
    return Decision(True, f"released {release_date}")
