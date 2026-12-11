#!/bin/zsh
set -eu
cd -- "$(dirname -- "$0")"
for candidate in python3.13 python3.12 python3; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys; raise SystemExit(not ((3,12) <= sys.version_info[:2] < (3,14)))'; then
    exec "$candidate" kurulum.py "$@"
  fi
done
print -u2 'Python 3.12 veya 3.13 gerekiyor: https://www.python.org/downloads/'
exit 2
