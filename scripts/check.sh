#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(git rev-parse --show-toplevel)"
if [[ -n $(git status --porcelain) ]]; then
    echo "Clean checkout required" >&2
    exit 1
fi
sha=$(git rev-parse HEAD)
mkdir -p evidence
out=$(mktemp -d "$PWD/evidence/$sha.XXXXXXXX")
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
git archive "$sha" | tar -x -C "$tmp"
git rev-parse "$sha" "$sha^{tree}" > "$out/revision"
(
    cd "$tmp"
    python3 qualify.py local --out "$out/local.json"
    cp kit/SHA256SUMS "$out/kit.sha256"
    python3 build.py
    cmp kit/SHA256SUMS "$out/kit.sha256"
    sha256sum -c SHA256SUMS.txt
    cp SHA256SUMS.txt "$out/build.sha256"
)
# Pin the RC artifacts even in shallow checkouts without tags.
(cd "$tmp" && sha256sum -c docs/chain03.sha256)
echo "Evidence in $out"
