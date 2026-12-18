#!/usr/bin/env bash
set -euo pipefail
if ! command -v python3 >/dev/null 2>&1; then
  echo "Błąd: brakuje programu python3 (wymagany Python 3.9 lub nowszy). Zainstaluj go i uruchom instalator ponownie." >&2
  exit 1
fi
python3 "$(dirname "$0")/tools/install.py" "$@"
