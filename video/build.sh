#!/bin/bash
# Rebuild the video. Run from anywhere.
#   bash video/build.sh plates    3D frames (Blender, about an hour on an M3)
#   bash video/build.sh capture   record the live app (needs the app served on $APP_URL)
#   bash video/build.sh proof     20 s quality proof
#   bash video/build.sh preview   full cut with subtitles, for practising the narration
#   bash video/build.sh silent    full cut without subtitles, ready for voice.py
set -euo pipefail
V="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$V")"
PY="$ROOT/.venv/bin/python"
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
APP_URL="${APP_URL:-http://localhost:8010/?cinema&rec}"
TAKE="${TAKE:-build/cinema_rec2}"
APP="${APP:-build/app2}"

render() { node "$V/render.mjs" --plates build/plates --app "$APP" "$@"; }

case "${1:-}" in
  plates)
    "$PY" "$V/data/twins.py"
    "$PY" "$V/blender/timeline.py"
    "$BLENDER" -b --factory-startup -P "$V/blender/twins_scene.py" -- --out "$V/build/plates" --frames 0:384 --samples 24 --res 100
    ;;
  capture) node "$V/capture/cinema_record.mjs" "$APP_URL" "$V/$TAKE" ;;
  proof)
    "$PY" "$V/audio/sound.py" "$V/build/proof.wav"
    render --from 1.0 --to 21.6 --audio build/proof.wav --out out/proof.mp4
    ;;
  preview)
    "$PY" "$V/narration/captions.py"
    "$PY" "$V/audio/sound.py" "$V/build/music.wav" --film
    render --film --subs --cinema "$TAKE" --from 0 --to 115 --audio build/music.wav --out out/preview.mp4
    ;;
  silent)
    "$PY" "$V/audio/sound.py" "$V/build/music.wav" --film
    render --film --cinema "$TAKE" --from 0 --to 115 --audio build/music.wav --out out/silent.mp4
    ;;
  *) sed -n '2,8p' "$0"; exit 1 ;;
esac
