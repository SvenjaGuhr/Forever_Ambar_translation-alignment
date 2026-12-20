# Copy to config.sh and adjust. config.sh is not committed.
BASE=/nfs/nfs1/data/svenja
COMUTE_DIR="$BASE/comute-public"

# Sentence files from the OCR-to-TEI pipeline (one sentence per line)
EDITION_A="$BASE/ocr_spanish/ocr_output/Amber_es_1945"   # Morales 1945, id_prefix M1945
EDITION_B="$BASE/ocr_spanish/ocr_output/Amber_es_1962"   # Ramírez 1962, id_prefix R1962
STEM_A=M1945
STEM_B=R1962
LANG_A=es
LANG_B=es

RESULTS=results
GPU=1            # GPU 0 runs the vLLM OCR server

export UV_CACHE_DIR="$BASE/cache/uv"
export UV_PYTHON_INSTALL_DIR="$BASE/uv-python"
export HF_HOME="$BASE/hf_cache"
export PATH="$HOME/.local/bin:$PATH"
