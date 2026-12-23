#!/usr/bin/env bash
# Atalho de um clique para o instalador do LRC Studio no Linux.
# Uso: ./instalar.sh  (ou clique duas vezes e escolha "Executar como programa").
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec bash "$SCRIPT_DIR/scripts/install_linux.sh" "$@"
