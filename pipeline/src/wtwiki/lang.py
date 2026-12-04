"""Localization tables (``lang.vromfs.bin_u/lang/*.csv``).

Format: semicolon-separated, every field quoted. The header names the columns
as ``<ID|readonly|noverify>``, ``<English>``, ``<French>``, and so on.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path


def _clean(text: str) -> str:
    # The game uses non-breaking spaces in names and classes ("Medium\xa0tank").
    return text.replace("\xa0", " ").strip()


class LangTable:
    def __init__(self, rows: dict[str, dict[str, str]]):
        self._rows = rows

    @classmethod
    def from_csv(cls, path: Path) -> "LangTable":
        return cls.from_text(path.read_text(encoding="utf-8-sig"))

    @classmethod
    def from_text(cls, text: str) -> "LangTable":
        reader = csv.reader(io.StringIO(text), delimiter=";")
        header = next(reader)
        langs = [h.strip("<>").split("|")[0] for h in header]
        rows: dict[str, dict[str, str]] = {}
        for record in reader:
            if not record or not record[0]:
                continue
            rows[record[0]] = {
                lang: value for lang, value in zip(langs[1:], record[1:]) if value
            }
        return cls(rows)

    def get(self, key: str, lang: str = "English") -> str | None:
        value = self._rows.get(key, {}).get(lang)
        return _clean(value) if value else None

    def __contains__(self, key: str) -> bool:
        return key in self._rows


def unit_names(table: LangTable, unit_id: str, lang: str = "English") -> dict[str, str]:
    """Names the game shows for a unit.

    ``<id>_shop`` is the tech-tree name, ``<id>_0`` the full name, ``<id>_1`` the
    short name and ``<id>_2`` the class ("Medium tank"). Missing ones fall back to
    the next best name, and finally to the unit ID.
    """
    full = table.get(f"{unit_id}_0", lang)
    short = table.get(f"{unit_id}_1", lang)
    shop = table.get(f"{unit_id}_shop", lang)
    name = shop or short or full or unit_id
    names = {"name": name, "full_name": full or name, "short_name": short or name}
    if cls := table.get(f"{unit_id}_2", lang):
        names["class_name"] = cls
    return names
