#!/usr/bin/env bash
# Run COMUTE on the two editions named in config.sh.
#   bash scripts/run_alignment.sh book            whole book in one run
#   bash scripts/run_alignment.sh pairs [N ...]   chapter pairs from pairs.tsv (all, or the pair numbers given)
# Pairs that already have a result are skipped, so an interrupted run can simply be restarted.
# FORCE=1 bash scripts/run_alignment.sh pairs 3   recomputes pair 3. A failed pair does not stop the run;
# Ctrl-c stops the whole run.
set -uo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
source "$HERE/config.sh"
MODE="${1:-pairs}"; shift || true
OUT="$HERE/$RESULTS"; mkdir -p "$OUT"
FAILED=()
trap 'echo; echo "Interrupted: run stopped. Finished pairs are kept; restart to continue."; exit 130' INT TERM
run() {  # run <file A> <file B> <output html>
  if [ -e "$3" ] && [ "${FORCE:-0}" != 1 ]; then echo "skip $(basename "$3") (already done)"; return 0; fi
  rm -f "$3"
  echo ">> $(basename "$1")  +  $(basename "$2")  ->  $(basename "$3")"
  local a b; a=$(realpath "$1"); b=$(realpath "$2")
  # COMUTE caches embeddings in its tmp/ folder by file name; a changed file with the same name
  # would silently reuse the old ones, so remove them before every run
  rm -f "$COMUTE_DIR/tmp/$(basename "$a")".* "$COMUTE_DIR/tmp/$(basename "$b")".*
  ( cd "$COMUTE_DIR" && CUDA_VISIBLE_DEVICES="$GPU" uv run main.py "$a" "$b" --lang "$LANG_A" "$LANG_B" -o "$3" < /dev/null )
}

if [ "$MODE" = book ]; then
  run "$EDITION_A/$STEM_A.sentences.txt" "$EDITION_B/$STEM_B.sentences.txt" "$OUT/${STEM_A}_${STEM_B}_book.html"
  exit
fi

[ -f "$HERE/pairs.tsv" ] || { echo "pairs.tsv missing: run scripts/pair_chapters.py first"; exit 1; }
while IFS= read -r row; do
  pair=$(printf '%s' "$row" | cut -f1); fa=$(printf '%s' "$row" | cut -f2); fb=$(printf '%s' "$row" | cut -f3)
  if [ "$#" -gt 0 ] && ! printf '%s\n' "$@" | grep -qx "$((10#$pair))"; then continue; fi
  if [ -z "$fa" ] || [ -z "$fb" ]; then echo "skip pair $pair (one side empty)"; continue; fi
  html="$OUT/${STEM_A}_${STEM_B}_ch${pair}.html"
  if [ -e "$html" ] && [ "${FORCE:-0}" != 1 ]; then echo "skip pair $pair (already done)"; continue; fi
  run "$fa" "$fb" "$html" 2>&1 | tee "$OUT/${STEM_A}_${STEM_B}_ch${pair}.log"
  [ -e "$html" ] || FAILED+=("$pair")
done < <(tail -n +2 "$HERE/pairs.tsv")
if [ ${#FAILED[@]} -gt 0 ]; then echo "FAILED pairs: ${FAILED[*]} (see results/*.log)"; else echo "All selected pairs done."; fi
