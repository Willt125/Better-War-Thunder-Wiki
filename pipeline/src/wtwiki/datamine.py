"""Read files from a checkout of the War Thunder datamine (gszabi99/War-Thunder-Datamine).

The datamine stores game files as JSON (``.blkx``) and localization as
semicolon-separated CSV. This module only locates and loads files; it does not
interpret them.
"""

from __future__ import annotations

import json
import subprocess
from functools import cached_property
from pathlib import Path
from typing import Any

from .lang import LangTable

WPCOST = "char.vromfs.bin_u/config/wpcost.blkx"
SHOP = "char.vromfs.bin_u/config/shop.blkx"
UNITTAGS = "char.vromfs.bin_u/config/unittags.blkx"
UNITS_LANG = "lang.vromfs.bin_u/lang/units.csv"


class DatamineError(Exception):
    """The datamine checkout is missing or doesn't look like the expected layout."""


class Datamine:
    """A datamine checkout, read from the working tree or, with ``ref``, from a git commit."""

    def __init__(self, root: str | Path, ref: str | None = None):
        self.root = Path(root)
        self.ref = ref
        if ref is None and not (self.root / "version").is_file():
            raise DatamineError(
                f"{self.root} doesn't look like a datamine checkout (no 'version' file)"
            )
        self.read_text("version")  # fails early on a bad ref

    @cached_property
    def version(self) -> str:
        return self.read_text("version").strip()

    def read_bytes(self, rel: str) -> bytes:
        if self.ref is None:
            p = self.root / rel
            if not p.is_file():
                raise DatamineError(f"missing datamine file: {rel}")
            return p.read_bytes()
        try:
            return subprocess.run(["git", "-C", str(self.root), "show", f"{self.ref}:{rel}"],
                                  capture_output=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError) as e:
            raise DatamineError(f"can't read {rel} at {self.ref} in {self.root}") from e

    def read_text(self, rel: str) -> str:
        return self.read_bytes(rel).decode("utf-8-sig")

    def blkx(self, rel: str) -> Any:
        return json.loads(self.read_text(rel))

    def lang(self, rel: str) -> LangTable:
        return LangTable.from_text(self.read_text(rel))
