#!/bin/sh
# Lance le graveur LaserPecker LP1 Pro (Linux / macOS). NON TESTE sur ces systemes a ce jour.
# Premiere fois :  python3 -m venv .venv && .venv/bin/pip install bleak pillow
# Linux : il faut BlueZ et, selon la distribution, le paquet python3-tk pour l'interface.
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  echo "Environnement absent : python3 -m venv .venv && .venv/bin/pip install bleak pillow"
  exit 1
fi
exec .venv/bin/python app.py "$@"
