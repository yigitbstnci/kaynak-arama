#!/bin/zsh
set -eu
cd -- "$(dirname -- "$0")"
for candidate in python3.13 python3.12 python3; do
  if command -v "$candidate" >/dev/null 2>&1; then
    exec "$candidate" calistir.py "$@"
  fi
done
print -u2 'Python bulunamadı. Önce Kur.command dosyasını çalıştırın.'
exit 2
