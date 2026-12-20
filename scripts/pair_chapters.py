#!/usr/bin/env python3
"""Pair the chapter files of two editions for chapter-by-chapter alignment.

Reads the sentence_chapters/ folders written by the OCR-to-TEI pipeline, pairs the files by position,
and writes pairs.tsv. Translations may number or title their chapters differently, so check the table
it prints (first heading, number of lines, length ratio) and edit pairs.tsv by hand where needed.

    python scripts/pair_chapters.py data/M1945/sentence_chapters data/R1962/sentence_chapters
"""
import argparse
import csv
import sys
from pathlib import Path


def chapters(folder):
    files = sorted(Path(folder).resolve().glob("*_[0-9][0-9][0-9]_*.txt"))
    if not files:
        sys.exit(f"No chapter files found in {folder}")
    out = []
    for f in files:
        lines = [l for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        out.append({"file": f, "first": lines[0] if lines else "", "lines": len(lines),
                    "chars": sum(len(l) for l in lines)})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder_a")
    ap.add_argument("folder_b")
    ap.add_argument("-o", "--out", default="pairs.tsv")
    ap.add_argument("--ratio", type=float, default=1.5,
                    help="flag pairs whose character counts differ by more than this factor (default 1.5)")
    args = ap.parse_args()

    a, b = chapters(args.folder_a), chapters(args.folder_b)
    if len(a) != len(b):
        print(f"WARNING: {len(a)} chapter files in A, {len(b)} in B. Pairs after the first mismatch "
              f"will be off; check the table and edit {args.out}.\n")
    rows, flagged = [], 0
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else None
        y = b[i] if i < len(b) else None
        ratio = (max(x["chars"], y["chars"]) / max(1, min(x["chars"], y["chars"]))) if x and y else None
        flag = "CHECK" if ratio is None or ratio > args.ratio else ""
        flagged += bool(flag)
        rows.append({"pair": f"{i + 1:03d}",
                     "file_a": str(x["file"]) if x else "", "file_b": str(y["file"]) if y else "",
                     "lines_a": x["lines"] if x else "", "lines_b": y["lines"] if y else "",
                     "ratio": f"{ratio:.2f}" if ratio else "", "flag": flag})
        print(f"{i + 1:03d} {flag:5s} {(x['first'] if x else '-')[:34]:34s} | "
              f"{(y['first'] if y else '-')[:34]:34s} {rows[-1]['lines_a']!s:>5} {rows[-1]['lines_b']!s:>5}")
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t")
        w.writeheader()
        w.writerows(rows)
    print(f"\n{len(rows)} pairs -> {args.out} ({flagged} flagged CHECK)")


if __name__ == "__main__":
    main()
