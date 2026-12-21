#!/usr/bin/env bash
# macOS/Linux: installeert de skill voor alle projecten van deze gebruiker.
set -euo pipefail
src="$(cd "$(dirname "$0")" && pwd)"
dest="$HOME/.claude/skills/archikon-verkoopplattegronden"
mkdir -p "$dest"
if [ "$src" != "$dest" ]; then
  (cd "$src" && tar cf - --exclude .venv --exclude __pycache__ --exclude 'Archikon-*' .) | (cd "$dest" && tar xf -)
fi
python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)' \
  || { echo 'Python 3.11 of nieuwer ontbreekt.'; exit 1; }
python3 -m venv "$dest/.venv"
"$dest/.venv/bin/python" -m pip install --quiet --disable-pip-version-check -r "$dest/requirements.txt"
"$dest/.venv/bin/python" "$dest/render.py" "$dest/voorbeeld/voorbeeld.pdf" --out "${TMPDIR:-/tmp}/archikon-proef"
if [ -n "${GEMINI_API_KEY:-}" ]; then
  "$dest/.venv/bin/python" "$dest/render.py" --check
else
  echo 'GEMINI_API_KEY is niet ingesteld. Zet de sleutel via uw secret manager in de omgeving en draai daarna render.py --check.'
fi
echo 'Klaar. Start Claude Code opnieuw.'
