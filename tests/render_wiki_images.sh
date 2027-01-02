#!/usr/bin/env bash
# Re-render the wiki pictures (dark, 2x) from the real app with fake data.
#   bash tests/render_wiki_images.sh [output dir]      default: wiki_images in the test folder (it says where)
set -eu
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
$PYTHON "$_HERE/render_wiki_images.py" "$@" 2>&1 | grep -v 'propagateSizeHints'
