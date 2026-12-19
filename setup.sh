#!/usr/bin/env bash
set -eu
cd "${1:-/workspace/server-wakeup}"
repo=$(pwd)
test "$(uname -sm)" = "Linux x86_64"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
npm install --cache "$tmp/npm-cache" --global --prefix "$tmp" --ignore-scripts --no-audit --no-fund instabox@0.8.817
(cd lib/node_modules/instabox/cli && sha256sum -c SHA256SUMS)
curl -fsSL --retry 2 https://github.com/Lightning-AI/sdk/releases/download/v2026.12.16/lightning-cli-x86_64-unknown-linux-musl.tar.xz -o lightning.tar.xz
echo '4d0cb1f06d58831355f8805dcbcd3f4ec03c047992b1b04ef2df2f59be293cb6  lightning.tar.xz' | sha256sum -c -
tar -xf lightning.tar.xz
mkdir -p "$HOME/.local/bin"
install -m 755 lib/node_modules/instabox/cli/instabox-linux-amd64 "$HOME/.local/bin/instabox"
install -m 755 lightning-cli-x86_64-unknown-linux-musl/lightning "$HOME/.local/bin/lightning"
export PATH="$HOME/.local/bin:$PATH"
instabox --version
lightning --version
INSTABOX_NO_TELEMETRY=1 instabox completion bash > instabox.bash
bash -n instabox.bash
grep -q instabox instabox.bash
lightning machine list -o json > machines.json
grep -q CPU_X_4 machines.json
cd "$repo"
python -c 'import sys; sys.exit(sys.version_info < (3, 11))'
python -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check --no-cache-dir -r requirements.txt
.venv/bin/python -m pip check --no-cache-dir
.venv/bin/python -c 'from lightning_sdk import Teamspace, Studio; from importlib.metadata import version; print("lightning-sdk", version("lightning-sdk"))'
.venv/bin/python -m unittest -v
