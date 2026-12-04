"""Vehicle economy (``char.vromfs.bin_u/config/wpcost.blkx``).

Field names in the datamine use the game's internal mode names:
Arcade, Historical (= Realistic) and Simulation (= Simulator).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

MODES = {"arcade": "Arcade", "realistic": "Historical", "simulator": "Simulation"}


def battle_rating(economic_rank: int) -> float:
    """BR shown in game: economic rank 0 → 1.0, each step adds 1/3 (1.0, 1.3, 1.7, 2.0, ...)."""
    return round(economic_rank / 3 + 1, 1)


@dataclass
class ModeEconomy:
    battle_rating: float | None
    repair_cost: int | None  # stock, SL
    repair_cost_spaded: int | None  # all modifications researched, SL
    reward_multiplier: float | None  # SL reward multiplier


@dataclass
class Modification:
    id: str
    tier: int | None
    research_cost: int | None  # RP
    purchase_cost: int | None  # SL
    gold_cost: int | None  # GE to buy outright


@dataclass
class Crew:
    size: int | None
    training_cost: int | None  # SL
    expert_cost: int | None  # SL
    ace_cost_gold: int | None  # GE
    ace_cost_rp: int | None  # RP


@dataclass
class Economy:
    rank: int | None
    research_cost: int | None  # RP to research
    purchase_cost: int | None  # SL to buy
    gold_cost: int | None  # GE price (premiums)
    rp_multiplier: float | None
    prerequisite: str | None  # unit researched before this one
    unit_class: str | None
    modes: dict[str, ModeEconomy]
    crew: Crew
    modifications: list[Modification]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _int(v: Any) -> int | None:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _num(v: Any) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def parse_economy(entry: dict[str, Any]) -> Economy:
    modes = {}
    for mode, suffix in MODES.items():
        er = _int(entry.get(f"economicRank{suffix}"))
        modes[mode] = ModeEconomy(
            battle_rating=battle_rating(er) if er is not None else None,
            repair_cost=_int(entry.get(f"repairCost{suffix}")),
            repair_cost_spaded=_int(entry.get(f"repairCostFullUpgraded{suffix}")),
            reward_multiplier=_num(entry.get(f"rewardMul{suffix}")),
        )

    mods = []
    for mod_id, mod in (entry.get("modifications") or {}).items():
        if not isinstance(mod, dict):
            continue
        mods.append(
            Modification(
                id=mod_id,
                tier=_int(mod.get("tier")),
                research_cost=_int(mod.get("reqExp")),
                purchase_cost=_int(mod.get("value")),
                gold_cost=_int(mod.get("costGold")),
            )
        )
    mods.sort(key=lambda m: (m.tier if m.tier is not None else 99, m.id))

    return Economy(
        rank=_int(entry.get("rank")),
        research_cost=_int(entry.get("reqExp")),
        purchase_cost=_int(entry.get("value")),
        gold_cost=_int(entry.get("costGold")),
        rp_multiplier=_num(entry.get("expMul")),
        prerequisite=entry.get("reqAir") or None,
        unit_class=entry.get("unitClass"),
        modes=modes,
        crew=Crew(
            size=_int(entry.get("crewTotalCount")),
            training_cost=_int(entry.get("trainCost")),
            expert_cost=_int(entry.get("train2Cost")),
            ace_cost_gold=_int(entry.get("train3Cost_gold")),
            ace_cost_rp=_int(entry.get("train3Cost_exp")),
        ),
        modifications=mods,
    )
