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
git rev-parse --verify 'stage13-baseline^{commit}' >/dev/null
if git diff --quiet stage13-baseline "$sha" -- . ':!docs' ':!.github' ':!scripts' ':!README.md' ':!AGENTS.md' ':!.gitignore'; then
    git show stage13-baseline:build.py | cmp - "$tmp/build.py"
    (cd "$tmp" && sha256sum -c docs/stage13.sha256)
fi
echo "Evidence in $out"
