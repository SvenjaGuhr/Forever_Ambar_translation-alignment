#!/usr/bin/env python3
"""Pair the chapter files of two editions for chapter-by-chapter alignment.

Reads the sentence_chapters/ folders written by the OCR-to-TEI pipeline and pairs chapters by their
number (CAPÍTULO XII, Chapter 12, Kapitel XII ...), read from the first lines of each file:

  * a file without a chapter number (a line misread as a heading, "FIN") is attached to the chapter
    before it; a file before the first chapter (introduction) counts as chapter 0;
  * if one edition lacks a chapter boundary (its heading was not recognized), the neighboring chapters
    are combined on both sides, so each pair covers the same text.

Combined pairs are written to paired/ as new files; pairs.tsv lists the files to align. Check the table:
the numbers in the last column must run without gaps.

    python scripts/pair_chapters.py data/M1945/sentence_chapters data/R1962/sentence_chapters
"""
import argparse
import csv
import re
import sys
import unicodedata
from pathlib import Path

CHAPTER = re.compile(r"^(?:CAP\w{0,3}TULO|CHAPTER|KAPITEL|CHAPITRE|CAPITOLO)\s+([IVXLCDM0-9 .,]+)\s*$", re.I)
ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def number(token):
    t = re.sub(r"[^IVXLCDM0-9]", "", token.upper())
    if not t:
        return None
    if t.isdigit():
        return int(t)
    if not t.isalpha():
        return None
    total = 0
    for i, ch in enumerate(t):
        v = ROMAN[ch]
        total += -v if i + 1 < len(t) and ROMAN[t[i + 1]] > v else v
    return total


def chapter_no(lines, look=4):
    for l in lines[:look]:
        m = CHAPTER.match(fold(l.strip()))
        if m:
            return number(m.group(1))
    return None


def read(folder):
    files = sorted(Path(folder).resolve().glob("*_[0-9][0-9][0-9]_*.txt"))
    if not files:
        sys.exit(f"No chapter files found in {folder}")
    chapters, notes = {}, []        # chapter number -> list of files
    current = 0
    for f in files:
        lines = [l for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        n = chapter_no(lines)
        if n is None or (chapters and n <= current):
            notes.append(f"  {f.name}: no new chapter number ('{lines[0][:40] if lines else ''}') "
                         f"-> attached to chapter {current}")
        else:
            current = n
        chapters.setdefault(current, []).append(f)
    return chapters, notes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder_a")
    ap.add_argument("folder_b")
    ap.add_argument("-o", "--out", default="pairs.tsv")
    ap.add_argument("--paired-dir", default="paired")
    ap.add_argument("--ratio", type=float, default=1.5,
                    help="flag pairs whose character counts differ by more than this factor (default 1.5)")
    args = ap.parse_args()

    (a, notes_a), (b, notes_b) = read(args.folder_a), read(args.folder_b)
    for label, notes in (("A", notes_a), ("B", notes_b)):
        if notes:
            print(f"Edition {label}:\n" + "\n".join(notes))
    only_a, only_b = sorted(set(a) - set(b)), sorted(set(b) - set(a))
    if only_a or only_b:
        print(f"Chapter starts found only in A: {only_a}; only in B: {only_b} -> combined with the chapter before")

    starts = sorted(set(a) & set(b))
    every = sorted(set(a) | set(b))
    groups = [[n for n in every if s <= n < (starts[i + 1] if i + 1 < len(starts) else 10**6)]
              for i, s in enumerate(starts)]
    pdir = Path(args.paired_dir).resolve()
    pdir.mkdir(exist_ok=True)
    for old in pdir.glob("*.txt"):
        old.unlink()

    rows, flagged = [], 0
    print()
    for g in groups:
        sides = []
        for side, chap in (("A", a), ("B", b)):
            files = [f for n in g for f in chap.get(n, [])]
            if len(files) == 1:
                path = files[0]
            else:
                stem = files[0].name.split("_")[0]
                path = pdir / f"{stem}_ch{g[0]:03d}-{g[-1]:03d}.txt"
                path.write_text("".join(f.read_text(encoding="utf-8") for f in files), encoding="utf-8")
            text = [l for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
            sides.append((path, len(text), sum(len(l) for l in text), len(files)))
        (pa, la, ca, na), (pb, lb, cb, nb) = sides
        ratio = max(ca, cb) / max(1, min(ca, cb))
        flag = "CHECK" if ratio > args.ratio else ""
        flagged += bool(flag)
        label = str(g[0]) if len(g) == 1 else f"{g[0]}-{g[-1]}"
        rows.append({"pair": f"{len(rows) + 1:03d}", "file_a": str(pa), "file_b": str(pb), "lines_a": la,
                     "lines_b": lb, "ratio": f"{ratio:.2f}", "flag": flag, "chapters": label})
        print(f"{len(rows):03d} {flag:5s} ch {label:7s} A: {la:5d} lines ({na} file{'s' * (na > 1)})   "
              f"B: {lb:5d} lines ({nb} file{'s' * (nb > 1)})   ratio {ratio:.2f}")
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t")
        w.writeheader()
        w.writerows(rows)
    print(f"\n{len(rows)} pairs -> {args.out} ({flagged} flagged CHECK); combined files in {pdir}")


if __name__ == "__main__":
    main()
