"""Validate source examples and split by original message to avoid leakage."""

import argparse
import json
import random
from pathlib import Path
from collections import Counter

from common import INTENSITIES, STYLES


def prepare(source, destination, seed, require_all_styles=False):
    records = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("Dataset must be a JSON list")
    groups = {}
    for i, row in enumerate(records, 1):
        if not isinstance(row, dict):
            raise ValueError(f"Row {i}: expected an object")
        for field in ("original", "style", "intensity", "rewrite"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError(f"Row {i}: {field} must be a nonempty string")
        details = row.get("protected_details")
        if not isinstance(details, list) or any(
            not isinstance(d, str) or not d.strip() for d in details
        ):
            raise ValueError(
                f"Row {i}: protected_details must be a list of nonempty strings"
            )
        if row["style"] not in STYLES:
            raise ValueError(f"Row {i}: style must be one of {', '.join(STYLES)}")
        if row["intensity"] not in INTENSITIES:
            raise ValueError(f"Row {i}: invalid intensity")
        for detail in details:
            if detail not in row["original"] or detail not in row["rewrite"]:
                raise ValueError(
                    f"Row {i}: protected detail {detail!r} must appear in original and rewrite"
                )
        groups.setdefault(row["original"].strip(), []).append(row)
    keys = sorted(groups)
    if len(keys) < 3:
        raise ValueError("At least three distinct original messages are required")
    random.Random(seed).shuffle(keys)
    test_count = max(1, round(len(keys) * 0.15))
    validation_count = max(1, round(len(keys) * 0.15))
    splits = {
        "test": keys[:test_count],
        "validation": keys[test_count : test_count + validation_count],
        "train": keys[test_count + validation_count :],
    }
    split_rows = {name: [row for original in originals for row in groups[original]] for name, originals in splits.items()}
    incomplete = []
    for name, rows in split_rows.items():
        counts = Counter((row['style'], row['intensity']) for row in rows)
        print(f"{name}: {len(rows)} rows, {len(splits[name])} original messages")
        for style in STYLES:
            print(f"  {style}: " + ", ".join(f"{level}={counts[style, level]}" for level in INTENSITIES))
            if not any(counts[style, level] for level in INTENSITIES):
                incomplete.append(f"{name}: {style}")
        missing_cells = [f"{style}/{level}" for style in STYLES for level in INTENSITIES if not counts[style, level]]
        if missing_cells:
            print(f"  Missing style/intensity combinations: {', '.join(missing_cells)}")
    if incomplete:
        print(f"WARNING: styles missing from splits: {', '.join(incomplete)}")
        if require_all_styles:
            raise ValueError("All three styles must appear in each split; add data or revise the split before training")
    destination.mkdir(parents=True, exist_ok=True)
    for name, originals in splits.items():
        rows = split_rows[name]
        (destination / f"{name}.json").write_text(
            json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path("data/dataset.json"))
    parser.add_argument("--output", type=Path, default=Path("training/splits"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--require-all-styles", action="store_true", help="Fail unless each split contains every style")
    args = parser.parse_args()
    prepare(args.source, args.output, args.seed, args.require_all_styles)
