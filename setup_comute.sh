#!/usr/bin/env bash
# Install uv and COMUTE (https://gitlab.informatik.uni-halle.de/hesse/comute-public) into a folder of
# your choice. Caches go next to it, so a small home disk does not fill up.
#   bash scripts/setup_comute.sh /nfs/nfs1/data/svenja
set -euo pipefail
BASE="${1:?Usage: setup_comute.sh <install folder>}"
mkdir -p "$BASE"
export UV_CACHE_DIR="$BASE/cache/uv"
export UV_PYTHON_INSTALL_DIR="$BASE/uv-python"
export HF_HOME="$BASE/hf_cache"

if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

if [ -d "$BASE/comute-public/.git" ]; then
  git -C "$BASE/comute-public" pull
else
  git clone https://gitlab.informatik.uni-halle.de/hesse/comute-public.git "$BASE/comute-public"
fi
cd "$BASE/comute-public"
uv python pin 3.11   # fairseq (used by the LASER encoders) fails on newer Python versions
uv sync

cat <<EOF

COMUTE installed in $BASE/comute-public.
Add these lines to your shell (or to config.sh) before running the alignment:
  export UV_CACHE_DIR=$UV_CACHE_DIR
  export UV_PYTHON_INSTALL_DIR=$UV_PYTHON_INSTALL_DIR
  export HF_HOME=$HF_HOME
  export PATH="\$HOME/.local/bin:\$PATH"
EOF
