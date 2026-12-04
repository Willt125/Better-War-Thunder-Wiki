"""Tech trees (``char.vromfs.bin_u/config/shop.blkx``).

Layout: ``country_<nation>`` → tree (``army``, ``aviation``, ...) → ``range``, a
list of columns. Each column maps unit IDs to entries (an entry always has
``rank``), or folder names to folders. A folder is a dict of unit entries plus
folder fields such as ``image``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# The datamine's tree names → the names we use.
CATEGORIES = {
    "army": "ground",
    "aviation": "aviation",
    "helicopters": "helicopters",
    "ships": "bluewater",
    "boats": "coastal",
}


@dataclass(frozen=True)
class TreeEntry:
    unit_id: str
    nation: str
    category: str
    rank: int
    column: int
    order: int  # position within the column, top to bottom
    folder: str | None
    fields: dict[str, Any] = field(default_factory=dict)  # raw shop fields


@dataclass
class ShopTree:
    entries: dict[str, TreeEntry]
    warnings: list[str]


def _is_unit(value: Any) -> bool:
    return isinstance(value, dict) and "rank" in value


def parse_shop(shop: dict[str, Any]) -> ShopTree:
    entries: dict[str, TreeEntry] = {}
    warnings: list[str] = []

    def add(unit_id: str, raw: dict, nation: str, category: str, column: int, order: int, folder: str | None):
        if unit_id in entries:
            warnings.append(f"{unit_id} appears in the shop more than once; keeping the first")
            return
        entries[unit_id] = TreeEntry(
            unit_id=unit_id,
            nation=nation,
            category=category,
            rank=int(raw["rank"]),
            column=column,
            order=order,
            folder=folder,
            fields={k: v for k, v in raw.items() if k != "rank"},
        )

    for country, trees in shop.items():
        if not country.startswith("country_") or not isinstance(trees, dict):
            continue
        nation = country.removeprefix("country_")
        for tree_name, tree in trees.items():
            if not isinstance(tree, dict) or "range" not in tree:
                continue
            category = CATEGORIES.get(tree_name, tree_name)
            if tree_name not in CATEGORIES:
                warnings.append(f"unknown tree '{tree_name}' in {country}")
            columns = tree["range"] if isinstance(tree["range"], list) else [tree["range"]]
            for col_index, column in enumerate(columns):
                order = 0
                for key, value in column.items():
                    if _is_unit(value):
                        add(key, value, nation, category, col_index, order, None)
                        order += 1
                    elif isinstance(value, dict):
                        for sub_key, sub_value in value.items():
                            if _is_unit(sub_value):
                                add(sub_key, sub_value, nation, category, col_index, order, key)
                                order += 1
    return ShopTree(entries, warnings)
