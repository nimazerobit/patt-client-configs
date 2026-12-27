#!/usr/bin/env python3
"""Merge numbered config .txt files into a single Base64 V2Ray subscription."""

from __future__ import annotations

import argparse
import base64
import re
from pathlib import Path

NUMBER_PREFIX_RE = re.compile(r"^(\d+)-")


def find_source_files(input_dir: Path, output_path: Path) -> list[Path]:
    """Return .txt files with a numeric prefix (e.g. '1-name.txt'), sorted numerically."""
    resolved_output = output_path.resolve()
    matched: list[tuple[int, str, Path]] = []

    for path in input_dir.iterdir():
        if not path.is_file() or path.suffix.lower() != ".txt":
            continue
        if path.resolve() == resolved_output:
            continue
        match = NUMBER_PREFIX_RE.match(path.name)
        if not match:
            continue
        matched.append((int(match.group(1)), path.name.lower(), path))

    matched.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in matched]


def read_configs(files: list[Path], deduplicate: bool = True) -> list[str]:
    """Read non-empty, non-comment config lines while preserving file and line order."""
    configs: list[str] = []
    seen: set[str] = set()

    for file_path in files:
        content = file_path.read_text(encoding="utf-8-sig")
        for raw_line in content.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if deduplicate:
                if line in seen:
                    continue
                seen.add(line)
            configs.append(line)

    return configs


def build_subscription(configs: list[str], plain: bool = False) -> str:
    """Format configs as a Base64-encoded V2Ray subscription (or plain text)."""
    payload = "\n".join(configs)
    if plain:
        return payload + ("\n" if payload else "")
    return base64.b64encode(payload.encode("utf-8")).decode("ascii")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Merge numbered .txt config files into a single V2Ray subscription."
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=Path("."),
        help="Directory containing numbered .txt files (default: current directory).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("subscription.txt"),
        help="Output subscription file path (default: subscription.txt).",
    )
    parser.add_argument(
        "--plain",
        action="store_true",
        help="Write plain newline-separated URIs instead of Base64.",
    )
    parser.add_argument(
        "--keep-duplicates",
        action="store_true",
        help="Do not remove duplicate config lines.",
    )
    args = parser.parse_args()

    source_files = find_source_files(args.input_dir, args.output)
    if not source_files:
        print(f"No numbered .txt files found in {args.input_dir.resolve()}")
        return 1

    configs = read_configs(source_files, deduplicate=not args.keep_duplicates)
    subscription = build_subscription(configs, plain=args.plain)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(subscription, encoding="utf-8")

    print(f"Merged {len(source_files)} files ({len(configs)} configs) -> {args.output}")
    for path in source_files:
        print(f"  - {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
