#!/usr/bin/env bash
# Re-render screenshot.png and screenshot-dark.png for the README (fake data, so no real VPN needed).
#   bash tests/render_screenshots.sh [output dir]      default: the repo root
set -eu
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
$PYTHON "$_HERE/render_screenshots.py" "${1:-$REPO}" 2>&1 | grep -v 'propagateSizeHints'
