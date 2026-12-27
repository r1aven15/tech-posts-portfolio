#!/usr/bin/env bash
# Собирает PNG-обложки из HTML-макетов через локальный Chromium.
set -euo pipefail

cd "$(dirname "$0")/.."

BROWSER="${BROWSER:-}"
if [ -z "$BROWSER" ]; then
  for candidate in chromium chromium-browser google-chrome google-chrome-stable; do
    if command -v "$candidate" >/dev/null 2>&1; then
      BROWSER="$candidate"
      break
    fi
  done
fi

if [ -z "$BROWSER" ]; then
  echo "Не найден Chromium. Установите его или задайте BROWSER=/path/to/browser" >&2
  exit 1
fi

filter="${1:-}"

for dir in posts/*/; do
  dir="${dir%/}"
  [ -f "$dir/cover.html" ] || continue
  if [ -n "$filter" ] && [[ "$dir" != *"$filter"* ]]; then
    continue
  fi

  size="1080,1350"
  [ -f "$dir/cover.size" ] && size="$(tr 'x' ',' < "$dir/cover.size")"

  "$BROWSER" \
    --headless=new \
    --no-sandbox \
    --disable-gpu \
    --hide-scrollbars \
    --force-device-scale-factor=2 \
    --window-size="$size" \
    --screenshot="$dir/cover.png" \
    "file://$PWD/$dir/cover.html" 2>/dev/null

  echo "готово: $dir/cover.png"
done
