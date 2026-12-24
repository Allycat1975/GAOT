#!/usr/bin/env bash
set -euo pipefail

HERMES_HOME="${HERMES_HOME:-/opt/hermes}"
INSTALL_URL="${INSTALL_URL:-https://hermes-agent.nousresearch.com/install.sh}"

if ! command -v curl >/dev/null 2>&1; then
  echo "curl is required"
  exit 1
fi

if ! command -v git >/dev/null 2>&1; then
  echo "git is required"
  exit 1
fi

if ! command -v xz >/dev/null 2>&1 && ! command -v xzcat >/dev/null 2>&1; then
  echo "xz-utils is required"
  exit 1
fi

if sudo -n true >/dev/null 2>&1; then
  sudo mkdir -p "${HERMES_HOME}"
  sudo chown "${USER}:${USER}" "${HERMES_HOME}"
else
  mkdir -p "${HERMES_HOME}"
fi

export PATH="${HOME}/.local/bin:${PATH}"

curl -fsSL "${INSTALL_URL}" | bash -s -- --skip-browser --skip-setup --hermes-home "${HERMES_HOME}"

if [[ ! -x "${HOME}/.local/bin/hermes" ]]; then
  echo "Hermes launcher was not installed at ${HOME}/.local/bin/hermes"
  exit 1
fi

if sudo -n true >/dev/null 2>&1; then
  sudo ln -sfn "${HOME}/.local/bin/hermes" /usr/local/bin/hermes
fi

echo "HERMES_HOME=${HERMES_HOME}"
"${HOME}/.local/bin/hermes" --version
