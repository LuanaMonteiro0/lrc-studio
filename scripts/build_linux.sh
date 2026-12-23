#!/usr/bin/env bash
# Gera o executável do LRC Studio no Linux usando o .venv do projeto.
# Uso (na pasta lrc-studio):  ./scripts/build_linux.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="$ROOT/.venv/bin/python"
if [ ! -x "$PYTHON" ]; then
  echo "Ambiente virtual não encontrado em .venv."
  echo "Execute ./instalar.sh (ou bash instalar.sh) primeiro."
  exit 1
fi

"$PYTHON" "$ROOT/scripts/make_icon.py"

"$PYTHON" -m PyInstaller \
  --noconfirm \
  --clean \
  --onefile \
  --name "LRC Studio" \
  --distpath "$ROOT/dist" \
  --workpath "$ROOT/build" \
  --specpath "$ROOT/build" \
  "$ROOT/lrc_studio.py"

echo
echo "Executável gerado em: $ROOT/dist/LRC Studio"
