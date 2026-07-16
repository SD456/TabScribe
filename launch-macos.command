#!/usr/bin/env bash
# Double-clickable macOS launcher: opens Terminal and runs launch.sh
cd "$(dirname "$0")"
exec bash ./launch.sh "$@"
