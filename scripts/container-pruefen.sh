#!/usr/bin/env bash
# Baut aus einem Beispielprofil einen Sprachagenten als Container und prüft ihn ohne Netz. Kein Deploy.
set -euo pipefail
# Vor dem Ordnerwechsel, damit ein relativer Pfad vom Startordner aus gilt.
[[ -z ${BUILD_CA:-} || $BUILD_CA = /* ]] || BUILD_CA="$PWD/$BUILD_CA"
cd "$(dirname "$0")/.."
ordner=$(mktemp -d)
bild="voice-agent-pruefung:$$"
trap 'rm -rf -- "$ordner"; docker image rm --force "$bild" >/dev/null 2>&1 || true' EXIT

echo "Beispielprodukt" > "$ordner/wissen.txt"
wizard=(uv run --frozen python -B automation/agent_wizard.py)
# Das mitgelieferte Hormon-Paket steht nicht in uv.lock, siehe tests/conftest.py.
uv run --frozen python -m zipfile -e automation/voice_template/voice_hormones-*.whl "$ordner/hormone"
export PYTHONPATH="$ordner/hormone"
export DS_WIZARD_LOG_DIR="$ordner/log"
"${wizard[@]}" new --id probe --root "$ordner/voice" --gespraechsrolle support --name Lina --persona Beratung \
  --address du --style freundlich --product Beispiel --goal Beratung --knowledge "$ordner/wissen.txt" \
  --stt deepgram/nova-3 --llm openai/gpt-4o-mini --tts cartesia/sonic-3:test
"${wizard[@]}" build --id probe --root "$ordner/voice"
builds=("$ordner"/voice/builds/probe/*)
[[ ${#builds[@]} -eq 1 && -f ${builds[0]}/Dockerfile ]] || { echo "Der Wizard hat keinen eindeutigen Build erzeugt." >&2; exit 1; }

# Hinter einem Firmen-Proxy: BUILD_CA auf die Zertifikatsdatei setzen.
docker build ${BUILD_CA:+--secret "id=build_ca,src=$BUILD_CA"} --tag "$bild" "${builds[0]}"
docker run --rm --network none "$bild" python -m pip check
docker run --rm --network none "$bild" python agent.py --help > /dev/null
echo "Container gebaut und geprüft."
