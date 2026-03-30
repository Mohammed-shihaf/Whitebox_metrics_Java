#!/usr/bin/env python3
"""Append one row to tool_metrics_matrix.csv (UTF-8 BOM). Use after running a new tool against a repo."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = ROOT / "tool_metrics_matrix.csv"


def main() -> None:
    p = argparse.ArgumentParser(description="Append a tool row to tool_metrics_matrix.csv")
    p.add_argument("--tool", required=True, help="Tool name column")
    p.add_argument("--metrics", required=True, help="What metric it supports (long text OK)")
    p.add_argument("--raw", required=True, help="Raw metrics sample (long text OK)")
    p.add_argument("--csv", type=Path, default=DEFAULT_CSV, help="Path to CSV")
    args = p.parse_args()

    path: Path = args.csv
    if not path.is_file():
        raise SystemExit(f"Missing {path}; run generate_tool_metrics_matrix.py first.")

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    if not rows or rows[0] != ["Tools", "What metric it supports", "Raw metrics"]:
        raise SystemExit("CSV header missing or wrong; regenerate with generate_tool_metrics_matrix.py")

    rows.append([args.tool, args.metrics, args.raw])

    with path.open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)

    print(f"Appended 1 row; {len(rows) - 1} data rows in {path}")


if __name__ == "__main__":
    main()
