#!/usr/bin/env bash
set -euo pipefail

BOLD="\033[1m"
CYAN="\033[36m"
GREEN="\033[32m"
YELLOW="\033[33m"
RED="\033[31m"
RESET="\033[0m"

echo ""
echo -e "${CYAN}${BOLD}╔══════════════════════════════════════════╗${RESET}"
echo -e "${CYAN}${BOLD}║      Claude Code Bootstrap Setup         ║${RESET}"
echo -e "${CYAN}${BOLD}╚══════════════════════════════════════════╝${RESET}"
echo ""

# ── Verificar python3 ─────────────────────────────────────────────────────────
if ! command -v python3 &>/dev/null; then
  echo -e "${RED}✗ python3 não encontrado. Instale Python 3.8+ e tente novamente.${RESET}"
  exit 1
fi

PY_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo -e "${GREEN}✓ Python ${PY_VERSION} detectado${RESET}"

# ── Verificar pip e instalar dependências ─────────────────────────────────────
echo -e "${CYAN}→ Instalando dependências Python...${RESET}"

DEPS=("requests" "jinja2" "rich")
for dep in "${DEPS[@]}"; do
  python3 -c "import ${dep//-/_}" 2>/dev/null || {
    echo -e "  Instalando ${dep}..."
    pip3 install --quiet "$dep"
  }
done

echo -e "${GREEN}✓ Dependências OK${RESET}"
echo ""

# ── Passar todos os args para o Python ───────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$SCRIPT_DIR/setup.py" "$@"
