"""Live-build history of the datamine, for the release gate.

The datamine records dev-server builds as well as live ones. Since 2023, builds
with an even minor version (2.44, 2.56, ...) are dev-server builds and builds
with an odd minor version are live. New vehicles get the dev-server opening
date as their ``releaseDate``, which is only changed to the real date at
release. So the release gate needs two things from history (PLAN.md §4):

* the latest live build, which is what the wiki is built from, and
* the day each unit first appeared in a tech tree in a live build.

Nothing here is stored. It is worked out from git each time, because any saved
list would name unreleased vehicles.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .datamine import SHOP
from .shop import parse_shop

# Default start of the history window. Units already in the tree in the first
# live build of the window count as legacy vehicles.
WINDOW_START = date(2023, 1, 1)

_VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)\.(\d+)")


class HistoryError(Exception):
    """The datamine history can't be read or has no live build."""


def parse_version(text: str) -> str | None:
    """The version at the start of a datamine commit subject (``2.33.0.60_new_format`` → ``2.33.0.60``)."""
    m = _VERSION.match(text.strip())
    return m.group(0) if m else None


def is_live(version: str) -> bool:
    """Live builds have an odd minor version; dev-server builds an even one."""
    m = _VERSION.match(version)
    return bool(m) and int(m.group(2)) % 2 == 1


@dataclass(frozen=True)
class Build:
    sha: str
    version: str
    date: date


@dataclass
class LiveHistory:
    window_start: date  # date of the first live build in the window
    first_seen: dict[str, date] = field(default_factory=dict)  # unit → first live build date
    latest: Build | None = None

    def is_legacy(self, unit_id: str) -> bool:
        """In the tree since the start of the window (or before)."""
        return self.first_seen.get(unit_id) == self.window_start


def _git(repo: Path, *args: str) -> str:
    try:
        out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True)
    except FileNotFoundError as e:
        raise HistoryError("git is not installed") from e
    except subprocess.CalledProcessError as e:
        raise HistoryError(f"git {' '.join(args)} failed: {e.stderr.decode(errors='replace').strip()}") from e
    return out.stdout.decode("utf-8")


def scan(repo: str | Path, ref: str = "HEAD", since: date = WINDOW_START) -> LiveHistory:
    """Walk the history of ``ref`` from ``since`` and record live-build tree membership."""
    repo = Path(repo)
    since_arg = f"--since={since.isoformat()}"

    commits = []
    for line in _git(repo, "log", "--first-parent", "--reverse", "--date=short",
                     "--format=%H %ad %s", since_arg, ref).splitlines():
        sha, day, subject = line.split(" ", 2)
        commits.append((sha, date.fromisoformat(day), parse_version(subject)))

    # Blob of shop.blkx after each commit that changed it.
    shop_blob: dict[str, str] = {}
    sha = None
    for line in _git(repo, "log", "--first-parent", "--format=%H", "--raw", "--no-abbrev",
                     since_arg, ref, "--", SHOP).splitlines():
        if line.startswith(":"):
            shop_blob[sha] = line.split()[3]
        elif line:
            sha = line

    history: LiveHistory | None = None
    parsed: dict[str, set[str]] = {}
    current = None
    for sha, day, version in commits:
        current = shop_blob.get(sha, current)
        if version is None or not is_live(version):
            continue
        if current is None:
            current = _git(repo, "rev-parse", f"{sha}:{SHOP}").strip()
        if current not in parsed:
            parsed[current] = set(parse_shop(json.loads(_git(repo, "cat-file", "blob", current))).entries)
        if history is None:
            history = LiveHistory(window_start=day)
        for unit_id in parsed[current]:
            history.first_seen.setdefault(unit_id, day)
        history.latest = Build(sha, version, day)

    if history is None:
        raise HistoryError(f"no live build in {repo} at {ref} since {since}")
    return history
