#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
if [[ "$EUID" == 0 ]]; then
  echo 'Use a non-root Linux account with Docker access.' >&2
  exit 1
fi
command -v python3 >/dev/null || { echo 'Python 3 is required.' >&2; exit 1; }
python3 -c 'import sys; sys.exit(0 if (3,10)<=sys.version_info[:2]<=(3,14) else 1)' || { echo 'Use Python 3.10 through 3.14.' >&2; exit 1; }
sha256sum --check --quiet SHA256SUMS
if ! python3 -c 'from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey; from cryptography.hazmat.primitives.kdf.scrypt import Scrypt; from cryptography.hazmat.primitives.ciphers.aead import AESGCM' 2>/dev/null; then
  if [[ ! -x .venv/bin/python ]]; then python3 -m venv .venv; fi
  if ! .venv/bin/python -c 'import cryptography' 2>/dev/null; then
    .venv/bin/python -m pip install --only-binary=:all: 'cryptography>=46,<52'
  fi
  exec .venv/bin/python manage.py "$@"
fi
exec python3 manage.py "$@"
