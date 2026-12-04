"""Content checks for pull requests.

``check_content`` fails when an article mentions a vehicle the release gate
held back, by unit ID or by name (PLAN.md §2). CI logs are public, so findings
give only the file and line, never the vehicle. Maintainers can see which
vehicle it is in the release-gate report.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .markers import clean_name

MIN_NAME_LENGTH = 3


@dataclass(frozen=True)
class Finding:
    file: Path
    line: int

    def __str__(self) -> str:
        return (f"{self.file}:{self.line}: mentions a vehicle that isn't released yet "
                "(a maintainer can see which in the release-gate report)")


def _pattern(terms: set[str]) -> re.Pattern[str] | None:
    if not terms:
        return None
    alternatives = "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True))
    return re.compile(rf"(?<![\w]){'(?:' + alternatives + ')'}(?![\w])")


def forbidden_terms(report: dict, public_names: set[str]) -> tuple[set[str], set[str]]:
    """Unit IDs and names of held-back vehicles.

    Names that a public vehicle also uses (an event copy of a released vehicle,
    say) aren't forbidden.
    """
    ids = set(report.get("excluded", {}))
    public = {clean_name(n) for n in public_names}
    names = {
        n
        for names in report.get("excluded_names", {}).values()
        for n in map(clean_name, names)
        if len(n) >= MIN_NAME_LENGTH and n not in public
    }
    return ids, names


def check_content(content: Path, report: dict, public_names: set[str]) -> list[Finding]:
    ids, names = forbidden_terms(report, public_names)
    id_re, name_re = _pattern(ids), _pattern(names)
    findings = []
    for path in sorted(content.rglob("*.md")):
        rel = path.relative_to(content.parent)
        # A file named after a held-back vehicle is itself a mention.
        if path.stem in ids:
            findings.append(Finding(rel, 1))
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if (id_re and id_re.search(line)) or (name_re and name_re.search(line)):
                findings.append(Finding(rel, n))
    return findings


def load_inputs(data: Path, report: Path) -> tuple[dict, set[str]]:
    rep = json.loads((report / "release_gate.json").read_text(encoding="utf-8"))
    public_names: set[str] = set()
    for p in (data / "vehicles").glob("*.json"):
        v = json.loads(p.read_text(encoding="utf-8"))
        public_names.update({v["name"], v["full_name"], v["short_name"], v["game_name"]})
    return rep, public_names
