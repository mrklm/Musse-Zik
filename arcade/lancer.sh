#!/bin/bash
# Lance Musse-Zik Arcade (sur l'Inspiron : pygame est dans un environnement Python à part).
ICI="$(cd "$(dirname "$0")" && pwd)"
PY="$HOME/.local/share/musse-zik-arcade-venv/bin/python"
[ -x "$PY" ] || PY=python3
exec "$PY" "$ICI/arcade.py" "$@"
