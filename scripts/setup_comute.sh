#!/usr/bin/env bash
# Install uv and COMUTE (https://gitlab.informatik.uni-halle.de/hesse/comute-public) into a folder of
# your choice. Caches go next to it, so a small home disk does not fill up.
#   bash scripts/setup_comute.sh /nfs/nfs1/data/svenja
#
# Workarounds for comute-public v0.1.0 (December 2026), tested on Ubuntu:
#   1. Python 3.11: without a pin, uv picks the newest Python, and fairseq fails to import.
#   2. fairseq is built without build isolation: the isolated build downloads a torch wheel
#      whose hash does not match uv.lock.
#   3. torch 2.6 (CPU) instead of the locked 2.16, which no longer has torch.jit.script (used by
#      fairseq). fairseq is rebuilt against it, and runs need UV_NO_SYNC=1 (set in config.sh),
#      so that `uv run` does not restore the locked torch.
set -euo pipefail
BASE="${1:?Usage: setup_comute.sh <install folder>}"
PYTHON_VERSION=3.11
TORCH_VERSION=2.6.0
TORCH_INDEX=https://download.pytorch.org/whl/cpu
FAIRSEQ="fairseq @ git+https://github.com/Tps-F/fairseq@ff08af27e302625a27d3502b0791a9367c8af0c7"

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

uv python pin "$PYTHON_VERSION"
rm -rf .venv
uv sync --no-install-package fairseq                                  # everything except fairseq
uv pip install --index-url "$TORCH_INDEX" "torch==$TORCH_VERSION" "torchaudio==$TORCH_VERSION"
uv pip install --no-build-isolation --no-deps "$FAIRSEQ"               # built against torch 2.6

echo "Checking the installation ..."
UV_NO_SYNC=1 uv run python -c "import torch, laser_encoders; print('torch', torch.__version__, '| laser_encoders OK')"

cat <<MSG

COMUTE installed in $BASE/comute-public.
config.example.sh contains the environment settings it needs (including UV_NO_SYNC=1);
copy it to config.sh and run \`source config.sh\` before each session.
MSG
