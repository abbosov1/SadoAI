#!/usr/bin/env bash
# Install only in a project-specific virtual environment. Never change drivers.
set -euo pipefail
cd -- "$(dirname -- "$0")"
export HF_HUB_DISABLE_TELEMETRY=1
export TOKENIZERS_PARALLELISM=false
want=auto
for arg in "$@"; do
  if [[ "$arg" == '--device=cpu' || "$arg" == 'cpu' ]]; then want=cpu; fi
done
runtime=cpu
if [[ "$want" != cpu ]] && command -v nvidia-smi >/dev/null && nvidia-smi -L >/dev/null 2>&1; then
  runtime=cu128
fi
venv=".venv-sado-$runtime"
if [[ ! -x "$venv/bin/python" ]]; then
  python_bin="${PYTHON:-python3}"
  for version in python3.12 python3.11 python3.13; do
    if [[ -z "${PYTHON:-}" ]] && command -v "$version" >/dev/null; then python_bin="$version"; break; fi
  done
  "$python_bin" -c 'import sys; assert (3,11)<=sys.version_info[:2]<=(3,13), "Python 3.11–3.13 kerak. Python 3.12 tavsiya etiladi."'
  "$python_bin" -m venv "$venv"
fi
py="$venv/bin/python"
stamp="$venv/.sado-installed"
build="$(cat requirements-native.txt start-local.sh | sha256sum)"
if [[ ! -f "$stamp" ]] || [[ "$(cat "$stamp")" != "$build" ]]; then
  echo "SadoAI · PyTorch $runtime + OmniVoice. Model va kutubxonalar uchun bir necha GB joy kerak."
  "$py" -m pip install --upgrade pip
  "$py" -m pip install torch==2.8.0 torchaudio==2.8.0 --index-url "https://download.pytorch.org/whl/$runtime"
  "$py" -m pip install -r requirements-native.txt
  "$py" -m pip check
  printf '%s\n' "$build" > "$stamp"
fi
exec "$py" local_studio.py "$@"
