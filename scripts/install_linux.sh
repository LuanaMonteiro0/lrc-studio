#!/usr/bin/env bash
# Instalador do LRC Studio para Linux (Zorin OS, Ubuntu, Debian, Fedora, Arch...).
# Verifica/instala dependências do sistema, garante Python 3.10+, cria o .venv,
# instala PySide6/PyInstaller, gera o executável e cria os atalhos.
# Uso: ./instalar.sh (ou clique duas vezes e escolha "Executar como programa").
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

OPENED_TERMINAL="${LRC_INSTALLER_OPENED_TERMINAL:-0}"
pause_on_exit() {
  local status=$?
  if [ "$OPENED_TERMINAL" = "1" ] && [ -t 0 ]; then
    echo
    read -r -p "Pressione Enter para fechar esta janela..." _ || true
  fi
  exit "$status"
}
trap pause_on_exit EXIT

fail() {
  echo
  echo "ERRO: $*" >&2
  exit 1
}

step() { echo; echo "==> $*"; }
ok() { echo "    ok: $*"; }
warn() { echo "    aviso: $*"; }

# Se foi clicado no gerenciador de arquivos (sem terminal), reabre em um terminal
# para mostrar o progresso e permitir a senha do sudo.
if [ ! -t 1 ] && [ "$OPENED_TERMINAL" != "1" ]; then
  for term in x-terminal-emulator gnome-terminal konsole xfce4-terminal mate-terminal xterm; do
    if command -v "$term" >/dev/null 2>&1; then
      export LRC_INSTALLER_OPENED_TERMINAL=1
      case "$term" in
        gnome-terminal)
          exec "$term" -- bash "$0" "$@"
          ;;
        *)
          exec "$term" -e bash "$0" "$@"
          ;;
      esac
    fi
  done
fi

echo "============================================================"
echo "  LRC Studio - instalador para Linux"
echo "============================================================"

if [ "$(uname -s)" != "Linux" ]; then
  fail "Este instalador é para Linux. No macOS, use o Python do sistema e os comandos manuais do README."
fi

OS_NAME="Linux"
if [ -r /etc/os-release ]; then
  # shellcheck disable=SC1091
  . /etc/os-release
  OS_NAME="${PRETTY_NAME:-${NAME:-Linux}}"
fi
echo "Sistema detectado: $OS_NAME"

PKG_MANAGER=""
if command -v apt-get >/dev/null 2>&1; then
  PKG_MANAGER="apt"
elif command -v dnf >/dev/null 2>&1; then
  PKG_MANAGER="dnf"
elif command -v pacman >/dev/null 2>&1; then
  PKG_MANAGER="pacman"
elif command -v zypper >/dev/null 2>&1; then
  PKG_MANAGER="zypper"
fi
[ -n "$PKG_MANAGER" ] && echo "Gerenciador de pacotes: $PKG_MANAGER"

PRIV=()
if [ "$(id -u)" -ne 0 ]; then
  if command -v sudo >/dev/null 2>&1; then
    PRIV=(sudo)
  else
    warn "sudo não encontrado; se faltar algum pacote, ele precisará ser instalado manualmente."
  fi
fi

run_priv() {
  if [ "${#PRIV[@]}" -gt 0 ]; then
    "${PRIV[@]}" "$@"
  elif [ "$(id -u)" -eq 0 ]; then
    "$@"
  else
    fail "É necessário sudo (ou root) para instalar: $*"
  fi
}

APT_UPDATED=0
apt_installed() {
  dpkg-query -W -f='${Status}' "$1" 2>/dev/null | grep -q "install ok installed"
}
apt_available() {
  apt-cache show "$1" >/dev/null 2>&1
}
apt_install_packages() {
  local packages=("$@")
  local missing=()
  local available=()
  local unavailable=()
  local pkg
  for pkg in "${packages[@]}"; do
    if ! apt_installed "$pkg"; then
      missing+=("$pkg")
    fi
  done
  if [ "${#missing[@]}" -eq 0 ]; then
    return 0
  fi
  if [ "$APT_UPDATED" != "1" ]; then
    echo "    Atualizando a lista de pacotes (pode pedir sua senha)..."
    run_priv apt-get update -y || warn "Não foi possível atualizar o apt; tentando com a lista atual."
    APT_UPDATED=1
  fi
  for pkg in "${missing[@]}"; do
    if apt_available "$pkg"; then
      available+=("$pkg")
    else
      unavailable+=("$pkg")
    fi
  done
  if [ "${#unavailable[@]}" -gt 0 ]; then
    warn "Pacotes não encontrados no repositório: ${unavailable[*]}"
  fi
  if [ "${#available[@]}" -gt 0 ]; then
    echo "    Instalando: ${available[*]}"
    run_priv env DEBIAN_FRONTEND=noninteractive apt-get install -y "${available[@]}" || return 1
  fi
}

install_system_packages() {
  case "$PKG_MANAGER" in
    apt)
      step "[1/5] Verificando dependências do sistema (apt)..."
      local deps=(
        python3 python3-venv python3-pip
        libxcb-cursor0 libxcb-xinerama0 libxcb-icccm4 libxcb-image0
        libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 libxcb-shape0
        libxcb-xkb1 libxkbcommon-x11-0 libegl1 libgl1 libfontconfig1
        libdbus-1-3 curl
      )
      apt_install_packages "${deps[@]}" || warn "Alguns pacotes do sistema não puderam ser instalados pelo apt."
      ;;
    dnf)
      step "[1/5] Verificando/instalando dependências do sistema (dnf)..."
      local deps=(
        python3 python3-pip xcb-util-cursor xcb-util-image xcb-util-keysyms
        xcb-util-renderutil xcb-util-wm libxkbcommon-x11 mesa-libEGL
        mesa-libGL fontconfig dbus-libs curl
      )
      run_priv dnf install -y --skip-broken "${deps[@]}" || warn "Alguns pacotes do sistema não puderam ser instalados pelo dnf."
      ;;
    pacman)
      step "[1/5] Verificando/instalando dependências do sistema (pacman)..."
      local deps=(
        python python-pip libxcb xcb-util-cursor xcb-util-image
        xcb-util-keysyms xcb-util-renderutil xcb-util-wm libxkbcommon-x11
        mesa fontconfig dbus curl
      )
      run_priv pacman -S --needed --noconfirm "${deps[@]}" || warn "Alguns pacotes do sistema não puderam ser instalados pelo pacman."
      ;;
    zypper)
      step "[1/5] Verificando/instalando dependências do sistema (zypper)..."
      local deps=(
        python3 python3-pip libxcb-cursor0 libxkbcommon-x11-0 libegl1
        libgl1 fontconfig libdbus-1-3 curl
      )
      run_priv zypper --non-interactive install "${deps[@]}" || warn "Alguns pacotes do sistema não puderam ser instalados pelo zypper."
      ;;
    *)
      step "[1/5] Verificando dependências do sistema..."
      warn "Gerenciador de pacotes não reconhecido. Se o app não abrir, instale Python 3.10+, python3-venv e as bibliotecas do Qt (libxcb-cursor0, libxkbcommon-x11-0, libegl1, libgl1)."
      ;;
  esac
}

python_ok() {
  local exe="$1"
  [ -n "$exe" ] || return 1
  command -v "$exe" >/dev/null 2>&1 || return 1
  "$exe" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1
}

find_python() {
  local candidate
  for candidate in python3.12 python3.11 python3.10 python3.13 python3.14 python3 python; do
    if python_ok "$candidate"; then
      command -v "$candidate"
      return 0
    fi
  done
  return 1
}

ensure_uv() {
  if command -v uv >/dev/null 2>&1; then
    return 0
  fi
  if [ -x "$HOME/.local/bin/uv" ]; then
    export PATH="$HOME/.local/bin:$PATH"
    return 0
  fi
  if ! command -v curl >/dev/null 2>&1 && ! command -v wget >/dev/null 2>&1; then
    fail "curl ou wget não encontrado para baixar o Python moderno."
  fi
  echo "    Baixando o gerenciador uv para instalar o Python 3.12..."
  local script
  script="$(mktemp)" || return 1
  if command -v curl >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh -o "$script" || { rm -f "$script"; return 1; }
  else
    wget -qO "$script" https://astral.sh/uv/install.sh || { rm -f "$script"; return 1; }
  fi
  env UV_INSTALL_DIR="$HOME/.local/bin" sh "$script" || { rm -f "$script"; return 1; }
  rm -f "$script"
  export PATH="$HOME/.local/bin:$PATH"
  command -v uv >/dev/null 2>&1
}

install_system_packages

step "[2/5] Verificando o Python 3.10+..."
USE_UV=0
PYTHON="$(find_python || true)"
if [ -z "$PYTHON" ]; then
  warn "Python 3.10+ não encontrado no sistema."
  ensure_uv || fail "Não foi possível baixar o uv para instalar o Python 3.12. Verifique sua conexão com a internet."
  echo "    Instalando o Python 3.12 na pasta do usuário (via uv)..."
  uv python install 3.12 || fail "Não foi possível instalar o Python 3.12 com o uv."
  USE_UV=1
  ok "Python 3.12 instalado pelo uv."
else
  ok "Python encontrado: $PYTHON ($("$PYTHON" -c 'import sys; print("%d.%d" % sys.version_info[:2])'))"
fi

step "[3/5] Preparando o ambiente virtual e instalando as dependências..."
VENV_PY="$ROOT/.venv/bin/python"
venv_valid() {
  [ -x "$VENV_PY" ] && "$VENV_PY" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1
}

if venv_valid; then
  ok "Ambiente virtual .venv já existe."
else
  rm -rf "$ROOT/.venv"
  if [ "$USE_UV" = "1" ]; then
    uv venv --python 3.12 "$ROOT/.venv" || fail "Não foi possível criar o ambiente virtual com o uv."
  else
    echo "    Criando o ambiente virtual .venv..."
    if ! "$PYTHON" -m venv "$ROOT/.venv" >/dev/null 2>&1; then
      warn "Não foi possível criar o .venv com o Python do sistema; tentando com o uv..."
      ensure_uv || fail "Não foi possível criar o ambiente virtual .venv."
      USE_UV=1
      uv venv --python 3.12 "$ROOT/.venv" || fail "Não foi possível criar o ambiente virtual com o uv."
    fi
  fi
  venv_valid || fail "O ambiente virtual foi criado, mas o Python 3.10+ não foi encontrado dentro dele."
fi

if [ "$USE_UV" = "1" ] && command -v uv >/dev/null 2>&1; then
  echo "    Instalando PySide6 e PyInstaller (uv)..."
  uv pip install --python "$VENV_PY" -r "$ROOT/requirements-build.txt" || fail "Falha ao instalar as dependências. Verifique sua conexão com a internet."
else
  "$VENV_PY" -m pip install --upgrade pip --disable-pip-version-check --quiet || warn "Não foi possível atualizar o pip."
  echo "    Instalando PySide6 e PyInstaller (pip)..."
  "$VENV_PY" -m pip install -r "$ROOT/requirements-build.txt" --disable-pip-version-check || fail "Falha ao instalar as dependências. Verifique sua conexão com a internet."
fi

step "[4/5] Gerando o executável..."
bash "$ROOT/scripts/build_linux.sh" || fail "Falha ao gerar o executável com o PyInstaller."
BUILT="$ROOT/dist/LRC Studio"
[ -f "$BUILT" ] || fail "Executável não encontrado em $BUILT."

step "[5/5] Instalando e criando os atalhos..."
INSTALL_DIR="$HOME/.local/opt/lrc-studio"
INSTALL_BIN="$INSTALL_DIR/lrc-studio"
INSTALL_ICON="$INSTALL_DIR/icon.png"
mkdir -p "$INSTALL_DIR" || fail "Não foi possível criar $INSTALL_DIR."
cp -f "$BUILT" "$INSTALL_BIN.tmp" && chmod 755 "$INSTALL_BIN.tmp" && mv -f "$INSTALL_BIN.tmp" "$INSTALL_BIN" || fail "Não foi possível instalar o executável em $INSTALL_BIN."
if [ -f "$ROOT/assets/icon.png" ]; then
  cp -f "$ROOT/assets/icon.png" "$INSTALL_ICON" || warn "Não foi possível copiar o ícone."
fi

DESKTOP_DIR=""
if command -v xdg-user-dir >/dev/null 2>&1; then
  DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
fi
if [ -z "$DESKTOP_DIR" ] || [ "$DESKTOP_DIR" = "$HOME" ]; then
  if [ -d "$HOME/Área de Trabalho" ]; then
    DESKTOP_DIR="$HOME/Área de Trabalho"
  else
    DESKTOP_DIR="$HOME/Desktop"
  fi
fi
mkdir -p "$DESKTOP_DIR" 2>/dev/null || warn "Não foi possível criar a pasta da Área de Trabalho."

write_desktop_file() {
  local target="$1"
  cat > "$target" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=LRC Studio
Comment=Criar letras .lrc simples ou sincronizadas
Exec="$INSTALL_BIN"
Icon=$INSTALL_ICON
Terminal=false
Categories=AudioVideo;Audio;Utility;
StartupNotify=true
EOF
  chmod +x "$target" 2>/dev/null || true
}

DESKTOP_FILE=""
if [ -d "$DESKTOP_DIR" ]; then
  DESKTOP_FILE="$DESKTOP_DIR/LRC Studio.desktop"
  write_desktop_file "$DESKTOP_FILE" || warn "Não foi possível criar o atalho na Área de Trabalho."
  if command -v gio >/dev/null 2>&1; then
    gio set "$DESKTOP_FILE" metadata::trusted true >/dev/null 2>&1 || true
  fi
fi

APPS_DIR="$HOME/.local/share/applications"
mkdir -p "$APPS_DIR" 2>/dev/null || true
MENU_FILE="$APPS_DIR/lrc-studio.desktop"
write_desktop_file "$MENU_FILE" || warn "Não foi possível criar o atalho no menu de aplicativos."
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi

echo
echo "============================================================"
echo "  Instalação concluída!"
echo "============================================================"
echo "Executável: $INSTALL_BIN"
if [ -n "$DESKTOP_FILE" ]; then
  echo "Atalho na Área de Trabalho: $DESKTOP_FILE"
fi
echo "Atalho no menu de aplicativos: $MENU_FILE"
echo
echo "Abra o LRC Studio pelo ícone na Área de Trabalho."
echo
