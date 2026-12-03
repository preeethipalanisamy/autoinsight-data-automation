#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/data/raw"
if ! command -v kaggle >/dev/null 2>&1; then
  echo "Kaggle CLI is required. Install with: python -m pip install kaggle" >&2
  exit 1
fi
kaggle datasets download -d olistbr/brazilian-ecommerce -p "$ROOT/data/raw" --unzip
printf '\nDownloaded Olist files to %s/data/raw\n' "$ROOT"
printf 'Run: python scripts/profile_olist_dataset.py\n'
