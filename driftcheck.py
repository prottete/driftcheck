"""Take and compare local file inventories. Python 3.12+, standard library only."""

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from collections import defaultdict
from pathlib import Path

FORMAT = "driftcheck-v1-sha256"


def inventory(root: Path) -> dict[str, str]:
    """Hash regular files, skipping links and rejecting incomplete reads."""
    result = {}

    def fail(error):
        raise error

    for directory, folders, names in os.walk(root, onerror=fail, followlinks=False):
        parent = Path(directory)
        folders[:] = [f for f in folders if not (parent / f).is_junction()]
        for name in names:
            path = parent / name
            before = path.lstat()
            if not stat.S_ISREG(before.st_mode):
                continue
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
                after = os.fstat(stream.fileno())
            if (not os.path.samestat(before, after)
                    or before.st_size != after.st_size
                    or before.st_mtime_ns != after.st_mtime_ns):
                raise OSError(f"File changed while reading {path}")
            result[path.relative_to(root).as_posix()] = digest
    return dict(sorted(result.items()))


def compare(old: dict[str, str], new: dict[str, str]) -> dict:
    """Pair a move only when exactly one removed and one added file match."""
    removed = old.keys() - new.keys()
    added = new.keys() - old.keys()
    changed = sorted(p for p in old.keys() & new.keys() if old[p] != new[p])

    def group(paths, digests):
        buckets = defaultdict(list)
        for path in paths:
            buckets[digests[path]].append(path)
        return buckets

    left, right = group(removed, old), group(added, new)
    moves = []
    for digest in left.keys() & right.keys():
        if len(left[digest]) == len(right[digest]) == 1:
            src, dest = left[digest][0], right[digest][0]
            moves.append({"from": src, "to": dest})
            removed.remove(src)
            added.remove(dest)
    return {
        "changed": changed,
        "added": sorted(added),
        "removed": sorted(removed),
        "possible_moves": sorted(moves, key=lambda pair: pair["from"]),
    }


def unique_keys(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate key in snapshot")
    return data


def load_snapshot(path: Path) -> dict[str, str]:
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("Unrecognized snapshot format")
    files = data.get("files")
    if not isinstance(files, dict) or any(
        not name or not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value)
        for name, value in files.items()
    ):
        raise ValueError("Invalid file list or digest")
    return files


def report(diff):
    for category, paths in diff.items():
        for item in paths:
            if category == "possible_moves":
                label = f'{ascii(item["from"])} -> {ascii(item["to"])}'
            else:
                label = ascii(item)
            print(f"{category:>15}  {label}")
    count = sum(map(len, diff.values()))
    print(f"{count} differences" if count else "No changes detected")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["snapshot", "check"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("baseline", type=Path, help="JSON path outside the folder")
    parser.add_argument("--json", action="store_true", help="print a JSON summary")
    args = parser.parse_args(argv)
    try:
        root = args.folder.resolve(strict=True)
        baseline = args.baseline.resolve()
        if not root.is_dir() or baseline.is_relative_to(root) or args.baseline.is_symlink():
            raise ValueError("Choose a directory and a non-link snapshot outside it")
        if args.command == "snapshot":
            files = inventory(root)
            with baseline.open("x", encoding="utf-8") as stream:
                json.dump({"format": FORMAT, "files": files}, stream, indent=2)
                stream.write("\n")
            print(json.dumps({"files": len(files)}) if args.json else f"Recorded {len(files)} files")
            return 0
        diff = compare(load_snapshot(baseline), inventory(root))
        if args.json:
            print(json.dumps(diff, indent=2))
        else:
            report(diff)
        return int(any(diff.values()))
    except (OSError, ValueError, RuntimeError) as error:
        print(f"driftcheck: {ascii(str(error))}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
