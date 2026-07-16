#!/usr/bin/env bash
# TabScribe launcher for Linux and macOS.
set -e
cd "$(dirname "$0")"

find_python() {
  for p in python3.13 python3.12 python3.11 python3.10 python3 python; do
    if command -v "$p" >/dev/null 2>&1; then
      if "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' 2>/dev/null; then
        echo "$p"; return 0
      fi
    fi
  done
  return 1
}

PY=$(find_python) || {
  echo "[TabScribe] Python 3.10+ not found."
  if [ "$(uname)" = "Darwin" ]; then
    echo "  Install it with:  brew install python3"
    echo "  or download from: https://www.python.org/downloads/macos/"
  else
    echo "  Install it with your package manager, e.g.:"
    echo "    sudo apt install python3 python3-venv    (Debian/Ubuntu)"
    echo "    sudo dnf install python3                 (Fedora)"
  fi
  exit 1
}

# Debian/Ubuntu ships venv separately; check before bootstrap needs it
"$PY" -c 'import venv, ensurepip' 2>/dev/null || {
  echo "[TabScribe] Your Python is missing the venv module."
  echo "  On Debian/Ubuntu run:  sudo apt install python3-venv"
  exit 1
}

exec "$PY" bootstrap.py "$@"
