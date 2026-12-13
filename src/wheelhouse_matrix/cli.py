"""Check filename-level wheel coverage without installing candidate wheels."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from packaging.tags import parse_tag, sys_tags
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

PIN = re.compile(r"([a-zA-Z0-9][a-zA-Z0-9._-]*)\s*==\s*([a-zA-Z0-9.!+_-]+)")
LABEL = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,62}")
TAG = re.compile(r"[a-z0-9_]+-[a-z0-9_]+-[a-z0-9_]+")
MAX_INPUT = 1024 * 1024


def read_text(path: Path) -> str:
    with path.open("rb") as file:
        data = file.read(MAX_INPUT + 1)
    if len(data) > MAX_INPUT:
        raise ValueError(f"{path.name}: input exceeds 1 MiB")
    return data.decode("utf-8-sig")


def read_pins(path: Path) -> dict[str, Version]:
    pins = {}
    for number, line in enumerate(read_text(path).splitlines(), 1):
        token = line.partition("#")[0].strip()
        if not token:
            continue
        match = PIN.fullmatch(token)
        if not match:
            raise ValueError(f"{path.name}:{number}: expected NAME==VERSION only")
        package, version = match.groups()
        name = canonicalize_name(package)
        parsed = Version(version)
        if name in pins and pins[name] != parsed:
            raise ValueError(f"{path.name}:{number}: conflicting pin for {name}")
        pins[name] = parsed
    if not pins:
        raise ValueError("pin file is empty")
    return pins


def load_target(path: Path):
    data = json.loads(read_text(path))
    if not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] != 1:
        raise ValueError(f"{path.name}: expected target schema 1")
    label = data.get("label")
    values = data.get("tags")
    if not isinstance(label, str) or not LABEL.fullmatch(label):
        raise ValueError(f"{path.name}: invalid target label")
    if not isinstance(values, list) or not values:
        raise ValueError(f"{path.name}: expected an ordered non-empty list of tags")
    tags = {}
    for value in values:
        if not isinstance(value, str) or not TAG.fullmatch(value):
            raise ValueError(f"{path.name}: invalid uncompressed compatibility tag")
        (tag,) = parse_tag(value)
        if tag in tags:
            raise ValueError(f"{path.name}: duplicate compatibility tag")
        tags[tag] = len(tags)
    return label, tags


def scan_wheels(directory: Path):
    wheels = {}
    for entry in sorted(directory.iterdir(), key=lambda p: p.name):
        if not entry.name.lower().endswith(".whl") or entry.is_symlink() or not entry.is_file():
            continue
        try:
            name, version, _, tags = parse_wheel_filename(entry.name)
        except ValueError as exc:
            raise ValueError(f"invalid wheel filename: {entry.name!r}") from exc
        wheels.setdefault((name, version), []).append((entry.name, tags))
    return wheels


def coverage(directory: Path, pins_path: Path, target_paths: list[Path]) -> dict:
    pins = read_pins(pins_path)
    targets = dict()
    for path in target_paths:
        label, tags = load_target(path)
        if label in targets:
            raise ValueError(f"duplicate target label: {label}")
        targets[label] = tags
    wheels = scan_wheels(directory)
    rows = []
    for name, version in sorted(pins.items()):
        candidates = wheels.get((name, version), [])
        for label, accepted in targets.items():
            matches = [
                (accepted[tag], filename, str(tag))
                for filename, tags in candidates
                for tag in tags
                if tag in accepted
            ]
            best = min(matches) if matches else None
            rows.append(
                {
                    "package": name,
                    "version": str(version),
                    "target": label,
                    "status": (
                        "covered"
                        if best
                        else "incompatible_tags"
                        if candidates
                        else "missing_version"
                    ),
                    "wheel": best[1] if best else None,
                    "matched_tag": best[2] if best else None,
                }
            )
    return {"schema": 1, "covered": all(r["status"] == "covered" for r in rows), "rows": rows}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="wheelhouse-matrix", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("capture", help="print this interpreter's supported tags")
    capture.add_argument("label")
    check = commands.add_parser("check", help="compare pinned local wheels with target snapshots")
    check.add_argument("wheelhouse", type=Path)
    check.add_argument("--pins", type=Path, required=True)
    check.add_argument("--target", type=Path, action="append", required=True)
    check.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)
    try:
        if args.command == "capture":
            if not LABEL.fullmatch(args.label):
                raise ValueError("label must be 1–63 letters, digits, dots, underscores or dashes")
            print(
                json.dumps({"schema": 1, "label": args.label, "tags": list(map(str, sys_tags()))})
            )
            return 0
        result = coverage(args.wheelhouse, args.pins, args.target)
        if args.as_json:
            print(json.dumps(result, indent=2))
        else:
            for row in result["rows"]:
                print(
                    f"{row['target']}  {row['package']}=={row['version']}  "
                    f"{row['status']}  {row['wheel'] or '-'}"
                )
        return 0 if result["covered"] else 1
    except (OSError, ValueError, RecursionError) as exc:
        # Keep terminal control characters in malformed input escaped.
        print("wheelhouse-matrix: " + ascii(str(exc)), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
