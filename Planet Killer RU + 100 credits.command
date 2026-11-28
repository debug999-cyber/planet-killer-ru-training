#!/bin/bash
set -eu
export PYTHONDONTWRITEBYTECODE=1
cd -- "$(dirname -- "$0")"

temp_dir="$(mktemp -d "${TMPDIR:-/tmp}/planet-killer-ru.XXXXXX")"
trap 'rm -f -- "$temp_dir/PlanetKillerPixel.pck"; rmdir -- "$temp_dir"' EXIT

python3 planet_killer_russian.py --export-pack "$temp_dir/PlanetKillerPixel.pck"
python3 planet_killer_offline.py --pack "$temp_dir/PlanetKillerPixel.pck" "$@"
