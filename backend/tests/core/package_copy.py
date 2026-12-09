"""Helpers that copy the data package into a scratch folder and alter the copy."""

import csv
import hashlib
import io
import json
import shutil
from collections.abc import Callable
from pathlib import Path

MANIFEST = "data/_manifest.json"
PRACTICE = "practice_set/practice_t2_payouts.csv"


def copy_package(root: Path, dest: Path) -> Path:
    """Copy the manifest, every file it lists and the practice set; never the original."""
    manifest = json.loads(root.joinpath(MANIFEST).read_text(encoding="utf-8"))
    for name in [*manifest["files"], MANIFEST, PRACTICE]:
        target = dest.joinpath(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root.joinpath(name), target)
    return dest


def refresh_manifest(pkg: Path, name: str) -> None:
    """Record the current MD5 and row count of `name` in the copy's manifest."""
    raw = pkg.joinpath(name).read_bytes()
    text = raw.decode("utf-8", errors="replace").lstrip("﻿")
    rows = sum(1 for _ in csv.reader(io.StringIO(text, newline=""))) - 1
    path = pkg.joinpath(MANIFEST)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["files"][name] = {"rows": rows, "md5": hashlib.md5(raw).hexdigest()}
    path.write_text(json.dumps(manifest), encoding="utf-8")


def edit_bytes(pkg: Path, name: str, edit: Callable[[bytes], bytes]) -> None:
    path = pkg.joinpath(name)
    path.write_bytes(edit(path.read_bytes()))
    refresh_manifest(pkg, name)


def edit_rows(pkg: Path, name: str, edit: Callable[[list[list[str]]], list[list[str]]]) -> None:
    """Edit the rows (header first) of a CSV file of the copy and keep the manifest true."""
    path = pkg.joinpath(name)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = edit(list(csv.reader(handle)))
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        csv.writer(handle).writerows(rows)
    refresh_manifest(pkg, name)
