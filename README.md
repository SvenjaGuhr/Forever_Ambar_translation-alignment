# Forever Amber translation alignment

Sentence alignment of two Spanish translations of Kathleen Winsor's *Forever Amber* (1944) with [COMUTE](https://www.comute-project.de/), in collaboration with the COMUTE team at FU Berlin:

| ID | Edition |
|---|---|
| `M1945` | *Por siempre Ambar*, trans. Morales, Buenos Aires: Ediciones Peuser, 1945 |
| `R1962` | trans. Ramírez, Barcelona: Editorial Planeta, 1962 |

The texts are digitized with the [iPhone photo OCR to TEI pipeline](https://github.com/SvenjaGuhr/Iphone-photo-OCR-to-TEI-pipeline), which writes one sentence per line (`<id_prefix>.sentences.txt`), the same text split into chapter files (`sentence_chapters/`), and a table that maps every line back to its paragraph ID, printed page and photo (`<id_prefix>.sentences_map.tsv`). This mapping makes it possible to check each divergence in the alignment against the scan and decide whether it is an OCR error or a difference between the translations.

The novel and its translations are in copyright. Texts and alignment results stay out of this repository (see `.gitignore`); it holds only scripts and documentation.

## Setup

COMUTE is installed with [uv](https://docs.astral.sh/uv/). The setup script installs uv if needed, clones COMUTE into the given folder, and keeps all caches there:

```bash
bash scripts/setup_comute.sh /nfs/nfs1/data/svenja
cp config.example.sh config.sh     # then adjust paths, languages and GPU
```

Test the installation with the example shipped with COMUTE:

```bash
source config.sh && cd "$COMUTE_DIR"
CUDA_VISIBLE_DEVICES=$GPU uv run main.py examples/mini/doc1.txt examples/mini/doc2.txt examples/mini/doc3.txt -o test.html
```

## Running the alignment

Chapter by chapter is the safer start, since it shows run time and memory use before a whole-book run. First pair the chapter files of the two editions:

```bash
python scripts/pair_chapters.py "$EDITION_A/sentence_chapters" "$EDITION_B/sentence_chapters"
```

The script pairs files by position and prints the first heading and line count on both sides. Pairs whose length differs by more than a factor of 1.5 are marked `CHECK`, and differing chapter counts are reported. Translations can divide chapters differently, so correct `pairs.tsv` by hand where needed.

Then align all pairs, selected pairs, or the whole book:

```bash
bash scripts/run_alignment.sh pairs          # all pairs in pairs.tsv
bash scripts/run_alignment.sh pairs 1 2 3    # pairs 1 to 3
bash scripts/run_alignment.sh book           # both complete sentence files in one run
```

Results (`.html` plus a `.log` per pair) are written to `results/`. For long runs, start them inside `tmux`.

## Tracing a result back to the scan

A line number in a COMUTE input file corresponds to the column `line` (whole book) or `chapter_file` plus `chapter_line` (chapter files) in `<id_prefix>.sentences_map.tsv`. That row gives the paragraph ID in the TEI file, the printed page and the photo file name.

## License

Scripts: MIT. COMUTE has its own license; see its repository.
