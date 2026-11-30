#!/usr/bin/env bash
# Shared helpers for Orca playbook scripts (sourced by other bins).
# Ensure this bin dir (python3 shim) is on PATH for Git Bash on Windows.
_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
case ":$PATH:" in
  *":$_LIB_DIR:"*) ;;
  *) export PATH="$_LIB_DIR:$PATH" ;;
esac

resolve_orca() {
  if [[ -n "${ORCA_CLI_COMMAND:-}" ]]; then
    echo "$ORCA_CLI_COMMAND"
    return
  fi
  if [[ -x "${HOME}/.orca/cli/bin/orca" ]]; then
    echo "${HOME}/.orca/cli/bin/orca"
    return
  fi
  # Windows install (Git Bash / MSYS path)
  local win
  win="/c/Users/${USER:-ADMIN}/AppData/Local/Programs/orca/resources/bin/orca.exe"
  if [[ -x "$win" ]]; then
    echo "$win"
    return
  fi
  if [[ -n "${LOCALAPPDATA:-}" ]]; then
    win="${LOCALAPPDATA}/Programs/orca/resources/bin/orca.exe"
    # LOCALAPPDATA may be Windows-style; try via cygpath if present
    if command -v cygpath >/dev/null 2>&1; then
      win="$(cygpath -u "$LOCALAPPDATA")/Programs/orca/resources/bin/orca.exe"
    fi
    if [[ -x "$win" ]]; then
      echo "$win"
      return
    fi
  fi
  if command -v orca-ide >/dev/null 2>&1; then
    command -v orca-ide
    return
  fi
  command -v orca
}

playbook_root_from_bin() {
  local self="${BASH_SOURCE[1]:-$0}"
  self="$(readlink -f "$self" 2>/dev/null || realpath "$self" 2>/dev/null || echo "$self")"
  cd "$(dirname "$self")/.." && pwd
}
