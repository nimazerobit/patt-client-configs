#!/usr/bin/env python3
"""Merge numbered config .txt files into a single Base64 V2Ray subscription."""

from __future__ import annotations

import argparse
import base64
import re
from pathlib import Path
from urllib.parse import quote, unquote

NUMBER_PREFIX_RE = re.compile(r"^(\d+)-")
DEFAULT_TAG = "@ZeroBitTeam"


def get_file_order(path: Path) -> int | None:
    """Extract the leading numeric prefix from a filename, or None if missing."""
    match = NUMBER_PREFIX_RE.match(path.name)
    return int(match.group(1)) if match else None


def find_source_files(input_dir: Path, output_path: Path) -> list[tuple[int, Path]]:
    """Return (order, path) pairs for numeric-prefix .txt files, sorted numerically."""
    resolved_output = output_path.resolve()
    matched: list[tuple[int, str, Path]] = []

    for path in input_dir.iterdir():
        if not path.is_file() or path.suffix.lower() != ".txt":
            continue
        if path.resolve() == resolved_output:
            continue
        order = get_file_order(path)
        if order is None:
            continue
        matched.append((order, path.name.lower(), path))

    matched.sort(key=lambda item: (item[0], item[1]))
    return [(item[0], item[2]) for item in matched]


def append_tag(uri: str, tag: str) -> str:
    """Append ' - <tag>' to the URI fragment unless the tag is already present."""
    if not tag:
        return uri

    if "#" in uri:
        base, fragment = uri.split("#", 1)
        if tag.lower() in unquote(fragment).lower():
            return uri
        encoded_suffix = quote(f" - {tag}", safe="")
        return f"{base}#{fragment}{encoded_suffix}"

    return f"{uri}#{quote(tag, safe='')}"


def read_configs(
    files: list[tuple[int, Path]],
    tag: str = DEFAULT_TAG,
    deduplicate: bool = True,
) -> list[str]:
    """Read non-empty, non-comment config lines while preserving file and line order."""
    configs: list[str] = []
    seen: set[str] = set()

    for order, file_path in files:
        content = file_path.read_text(encoding="utf-8-sig")
        for raw_line in content.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            # Skip appending tag to 00-* info/banner files.
            if tag and order > 0:
                line = append_tag(line, tag)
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
        default=Path("configs"),
        help="Directory containing numbered .txt files (default: configs).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("subscription.txt"),
        help="Output subscription file path (default: subscription.txt).",
    )
    parser.add_argument(
        "--tag",
        default=DEFAULT_TAG,
        help=f"Tag appended to config remarks except 00-* files (default: {DEFAULT_TAG}). Use empty string to disable.",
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

    if not args.input_dir.is_dir():
        print(f"Input directory not found: {args.input_dir.resolve()}")
        return 1

    source_files = find_source_files(args.input_dir, args.output)
    if not source_files:
        print(f"No numbered .txt files found in {args.input_dir.resolve()}")
        return 1

    configs = read_configs(
        source_files,
        tag=args.tag,
        deduplicate=not args.keep_duplicates,
    )
    subscription = build_subscription(configs, plain=args.plain)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(subscription, encoding="utf-8")

    print(f"Merged {len(source_files)} files ({len(configs)} configs) -> {args.output}")
    for _, path in source_files:
        print(f"  - {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
