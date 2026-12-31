#!/usr/bin/env bash
# Alle Prüfungen dieses Repos. Läuft lokal, im Repo-Schutz auf dem Mac und in GitHub Actions gleich.
set -euo pipefail
cd "$(dirname "$0")/.."

# Zuerst, damit der Python-Test das Browser-Paket nachbauen und vergleichen kann.
(cd oberflaeche && npm ci --ignore-scripts --no-audit --no-fund)
(cd tests && npm ci --ignore-scripts --no-audit --no-fund && npm test)
uv run --no-project --with-requirements requirements-test.txt --with pytest pytest -q -p no:cacheprovider
