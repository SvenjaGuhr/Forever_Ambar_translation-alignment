#!/usr/bin/env python3
"""Merge the COMUTE results of all chapter pairs into one table for the whole book and list divergences.

Every sentence is traced back, through the <id_prefix>.sentences_map.tsv files of the OCR-to-TEI
pipeline, to its segment ID, printed page and photo, so each divergence can be checked against the scan.

    python3 scripts/merge_results.py "$EDITION_A/$STEM_A.sentences_map.tsv" "$EDITION_B/$STEM_B.sentences_map.tsv"

Writes to results/ (or --out):
  <A>_<B>_alignment.tsv     every aligned row of the book, both editions side by side
  <A>_<B>_divergences.tsv   rows worth checking (see below), same columns plus "reason"
  <A>_<B>_divergences.html  the same rows for reading, with words found in only one edition highlighted

A row counts as a divergence if
  only_A / only_B   one edition has text the other lacks (a sentence or more),
  longer_A/longer_B one side has at least --min-words (default 3) more words than the other: an
                    omission or addition inside a sentence (rephrasings cancel out; column
                    extra_words gives the net difference, positive = more words in A),
  low_similarity    the two sides share little wording (similarity below --min-sim); this often means
                    an alignment error or a heavy OCR error.
Runs of consecutive one-sided rows are compared with each other first: COMUTE often gives a sentence it
cannot match confidently as a "1945 only" row next to a "1962 only" row with the same text. Such a run
counts as one aligned group (column note: "realigned rows x-y"), and only a real difference is reported.
Spelling differences that do not count: accents (Ambar/Ámbar), case, punctuation, quotation marks,
and words broken by a line-end hyphen in the OCR (de- lante).
"""
import argparse
import csv
import html
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

ROW = re.compile(r"<tr>(.*?)</tr>", re.S)
CELL = re.compile(r"<td>(.*?)</td>", re.S)
SENT = re.compile(r"<span>([^<]*)</span>")
HEAD = re.compile(r"<th>(/[^<]+)</th>")


# ----------------------------------------------------------------------------------------------
def read_map(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    if not rows:
        sys.exit(f"Empty map: {path}")
    return rows


def locate(input_file, book_map):
    """Global index (into the book map) of the first line of an input file (chapter or combined file)."""
    lines = [l for l in Path(input_file).read_text(encoding="utf-8").splitlines()]
    while lines and not lines[-1].strip():
        lines.pop()
    n = len(lines)
    for g, r in enumerate(book_map):
        if r["text"] == lines[0] and str(r.get("chapter_line")) == "1" and \
                all(book_map[g + k]["text"] == lines[k] for k in range(min(n, len(book_map) - g))):
            if g + n <= len(book_map):
                return g, n
    sys.exit(f"Could not find {input_file} in the sentence map. Was the map rebuilt after the alignment?")


def parse_result(path):
    text = path.read_text(encoding="utf-8")
    files = HEAD.findall(text)
    if len(files) != 2:
        sys.exit(f"{path.name}: expected two input files in the table header, found {len(files)}")
    rows = []
    for tr in ROW.findall(text.split("</thead>", 1)[-1]):
        cells = CELL.findall(tr)
        if len(cells) != 5:
            continue
        ids = [[int(x) for x in re.findall(r"\d+", c)] for c in (cells[2], cells[4])]
        sents = [[html.unescape(s).strip() for s in SENT.findall(c)] for c in (cells[1], cells[3])]
        rows.append({"no": cells[0].strip(), "ids": ids, "sents": sents})
    return files, rows


# ----------------------------------------------------------------------------------------------
def norm_words(text):
    t = re.sub(r"(\w)-\s?(\w)", r"\1\2", text)                    # de- lante, almido-nadas -> one word
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
    return re.findall(r"\w+", t)


def compare(a, b):
    wa, wb = norm_words(a), norm_words(b)
    sm = SequenceMatcher(None, wa, wb, autojunk=False)
    matched = sum(bl.size for bl in sm.get_matching_blocks())
    sim = 2 * matched / (len(wa) + len(wb)) if (wa or wb) else 1.0
    # letter-level similarity as well, so that short sentences with small changes ("las escaleras" /
    # "la escalera") are not mistaken for misalignments
    sim = max(sim, SequenceMatcher(None, " ".join(wa), " ".join(wb), autojunk=False).ratio())
    return sim, len(wa) - matched, len(wb) - matched


def highlight(a, b):
    """HTML of both sides with words that have no counterpart on the other side marked."""
    ta, tb = a.split(), b.split()
    na = [" ".join(norm_words(w)) for w in ta]
    nb = [" ".join(norm_words(w)) for w in tb]
    oa, ob = [], []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, na, nb, autojunk=False).get_opcodes():
        mark = op != "equal"
        for words, norms, o in ((ta[i1:i2], na[i1:i2], oa), (tb[j1:j2], nb[j1:j2], ob)):
            for w, n in zip(words, norms):        # punctuation on its own is never highlighted
                o.append(f"<mark>{html.escape(w)}</mark>" if mark and n else html.escape(w))
    return (" ".join(oa).replace("</mark> <mark>", " "),
            " ".join(ob).replace("</mark> <mark>", " "))


def span(map_rows, key):
    vals = [r[key] for r in map_rows if r.get(key)]
    if key == "photos":
        out = []
        for v in vals:
            for p in re.split(r"[;, ]+", v):
                if p and p not in out:
                    out.append(p)
        return " ".join(out)
    if not vals:
        return ""                                   # e.g. the empty side of an only_A / only_B row
    return vals[0] if key == "page_start" else vals[-1]


def fill(rec, label, mrows):
    rec[f"ids_{label}"] = " ".join(r["seg_id"] for r in mrows)
    first, last = span(mrows, "page_start"), span(mrows, "page_end")
    rec[f"page_{label}"] = first if first == last or not last else (last if not first else f"{first}-{last}")
    rec[f"photos_{label}"] = span(mrows, "photos")
    rec[f"text_{label}"] = " ".join(r["text"] for r in mrows)


def judge(rec, args):
    """Similarity, net extra words and divergence reason for a row with text on both sides."""
    sim, only_a, only_b = compare(rec["text_A"], rec["text_B"])
    net = only_a - only_b                  # extra words on side A; a rephrasing cancels out
    rec["similarity"], rec["extra_words"] = f"{sim:.2f}", str(net)
    return ("low_similarity" if sim < args.min_sim else
            "longer_A" if net >= args.min_words else
            "longer_B" if -net >= args.min_words else "")


def classify(prows, args):
    """Divergences of one chapter pair.

    Consecutive rows that have text on only one side are first compared with each other: COMUTE often
    gives a sentence it cannot match confidently (OCR error, different sentence boundary) as a "1945
    only" row followed by a "1962 only" row with the same text. Such a run counts as one aligned group,
    and only a real difference inside it is reported (note "realigned rows x-y").
    """
    div, i = [], 0
    one_sided = lambda r: not r["text_A"] or not r["text_B"]
    while i < len(prows):
        r = prows[i]
        if not one_sided(r):
            reason = judge(r, args)
            if reason:
                div.append({**r, "reason": reason})
            i += 1
            continue
        j = i
        while j < len(prows) and one_sided(prows[j]):
            j += 1
        run = prows[i:j]
        i = j
        if any(x["text_A"] for x in run) and any(x["text_B"] for x in run):
            g = {"pair": run[0]["pair"], "row": f"{run[0]['row']}-{run[-1]['row']}"}
            for side, label in ((0, "A"), (1, "B")):
                fill(g, label, [m for x in run for m in x["_mrows"][side]])
            g["type"] = f"{len(g['ids_A'].split())}-{len(g['ids_B'].split())}"
            reason = judge(g, args)
            if reason != "low_similarity":            # the run is the same text, shifted
                note = f"realigned rows {g['row']}"
                for x in run:
                    x["note"] = note
                    x["similarity"], x["extra_words"] = g["similarity"], g["extra_words"]
                if reason:
                    div.append({**g, "reason": reason, "note": note})
                continue
        # Not the same text as a whole (e.g. a real omission next to a shifted sentence): pair single
        # 1945-only and 1962-only rows of the run that match each other, in reading order.
        a_rows = [x for x in run if x["text_A"]]
        b_rows = [x for x in run if x["text_B"]]
        used, paired = set(), set()
        for xa in a_rows:
            best, best_sim = None, args.min_sim
            for k, xb in enumerate(b_rows):
                if k in used:
                    continue
                sim = compare(xa["text_A"], xb["text_B"])[0]
                if sim >= best_sim:
                    best, best_sim = k, sim
            if best is None:
                continue
            xb = b_rows[best]
            used.add(best)
            paired |= {id(xa), id(xb)}
            g = {"pair": xa["pair"], "row": f"{xa['row']}+{xb['row']}"}
            fill(g, "A", xa["_mrows"][0]); fill(g, "B", xb["_mrows"][1])
            g["type"] = f"{len(g['ids_A'].split())}-{len(g['ids_B'].split())}"
            reason = judge(g, args)
            note = f"realigned rows {g['row']}"
            for x in (xa, xb):
                x["note"], x["similarity"], x["extra_words"] = note, g["similarity"], g["extra_words"]
            if reason:
                div.append({**g, "reason": reason, "note": note})
        for x in run:                                 # a real one-sided passage
            if id(x) in paired:
                continue
            x["similarity"] = "0.00"
            x["extra_words"] = str(len(norm_words(x["text_A"])) - len(norm_words(x["text_B"])))
            div.append({**x, "reason": "only_A" if x["text_A"] else "only_B"})
    return div


# ----------------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("map_a")
    ap.add_argument("map_b")
    ap.add_argument("--results", default="results")
    ap.add_argument("--out", default=None)
    ap.add_argument("--min-words", type=int, default=3,
                    help="flag a row if one side has at least this many more words (default 3)")
    ap.add_argument("--min-sim", type=float, default=0.5)
    args = ap.parse_args()

    maps = [read_map(args.map_a), read_map(args.map_b)]
    stems = [Path(p).name.split(".")[0] for p in (args.map_a, args.map_b)]
    res = Path(args.results)
    out = Path(args.out or res)
    out.mkdir(parents=True, exist_ok=True)
    htmls = sorted(res.glob("*_ch[0-9][0-9][0-9].html"))
    if not htmls:
        sys.exit(f"No chapter results (*_chNNN.html) in {res}")

    fields = ["pair", "row", "type", "similarity", "extra_words", "note",
              "ids_A", "page_A", "photos_A", "text_A", "ids_B", "page_B", "photos_B", "text_B"]
    rows, div = [], []
    for h in htmls:
        pair = re.search(r"_ch(\d{3})\.html$", h.name).group(1)
        files, table = parse_result(h)
        offsets = [locate(f, m) for f, m in zip(files, maps)]
        prows = []
        for t in table:
            rec = {"pair": pair, "row": t["no"], "note": "", "_mrows": []}
            for side, label in ((0, "A"), (1, "B")):
                g0, n = offsets[side]
                bad = [i for i in t["ids"][side] if i >= n]
                if bad:
                    sys.exit(f"{h.name} row {t['no']}: line {bad[0]} beyond the {n} lines of {files[side]}")
                mrows = [maps[side][g0 + i] for i in t["ids"][side]]
                rec["_mrows"].append(mrows)
                fill(rec, label, mrows)
            rec["type"] = f"{len(t['ids'][0])}-{len(t['ids'][1])}"
            prows.append(rec)
        rows += prows
        div += classify(prows, args)

    stem = f"{stems[0]}_{stems[1]}"
    with open(out / f"{stem}_alignment.tsv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter="\t", extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    with open(out / f"{stem}_divergences.tsv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["reason"] + fields, delimiter="\t", extrasaction="ignore")
        w.writeheader(); w.writerows(div)

    body = []
    for d in div:
        ha, hb = highlight(d["text_A"], d["text_B"])
        body.append(f"<tr><td>{d['pair']}/{d['row']}</td><td>{d['reason']}"
                    + (f"<br><small>realigned</small>" if d.get("note") else "") + "</td>"
                    f"<td>p. {html.escape(d['page_A'])}<br><small>{html.escape(d['photos_A'])}</small></td><td>{ha}</td>"
                    f"<td>p. {html.escape(d['page_B'])}<br><small>{html.escape(d['photos_B'])}</small></td><td>{hb}</td></tr>")
    (out / f"{stem}_divergences.html").write_text(f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>{stems[0]} / {stems[1]}: divergences</title>
<style>
body {{ font-family: Georgia, serif; margin: 2rem; color: #222; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border-bottom: 1px solid #ccc; padding: .4rem .5rem; vertical-align: top; text-align: left; }}
th {{ font-weight: normal; color: #666; }}
td:nth-child(4), td:nth-child(6) {{ width: 38%; }}
small {{ color: #777; }}
mark {{ background: #f3e3a0; }}
</style></head><body>
<h1 style="font-weight:normal">{stems[0]} / {stems[1]}: {len(div)} divergences in {len(rows)} aligned rows</h1>
<p>Highlighted words have no counterpart in the other edition. Pair/row refer to the COMUTE result files.</p>
<table><tr><th>pair/row</th><th>reason</th><th>{stems[0]}</th><th></th><th>{stems[1]}</th><th></th></tr>
{chr(10).join(body)}
</table></body></html>
""", encoding="utf-8")

    from collections import Counter
    counts = Counter(d["reason"] for d in div)
    print(f"{len(htmls)} chapter results, {len(rows)} aligned rows -> {stem}_alignment.tsv")
    print(f"{len(div)} divergences -> {stem}_divergences.tsv / .html: "
          + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))


if __name__ == "__main__":
    main()
