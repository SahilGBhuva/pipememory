#!/bin/bash
# Rebuild the video. Run from anywhere.
#   bash video/build.sh plates    3D frames (Blender, about an hour on an M3)
#   bash video/build.sh capture   record the live app (needs the app served on $APP_URL)
#   bash video/build.sh proof     20 s quality proof
#   bash video/build.sh preview   full cut with subtitles, for practising the narration
#   bash video/build.sh silent    full cut without subtitles, ready for voice.py
#   bash video/build.sh opening   documentary opening only
#   bash video/build.sh story     whole film with music and clicks, no narration (records the app once if needed)
set -euo pipefail
V="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$V")"
PY="$ROOT/.venv/bin/python"
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
APP_URL="${APP_URL:-http://localhost:8010/}"
TAKE="${TAKE:-build/workflow}"
APP="${APP:-build/app2}"

render() { node "$V/render.mjs" --plates build/plates --app "$APP" "$@"; }

case "${1:-}" in
  plates)
    "$PY" "$V/data/twins.py"
    "$PY" "$V/blender/timeline.py"
    "$BLENDER" -b --factory-startup -P "$V/blender/twins_scene.py" -- --out "$V/build/plates" --frames 0:384 --samples 24 --res 100
    ;;
  capture) node "$V/capture/workflow_record.mjs" "$APP_URL" "$V/$TAKE" ;;
  proof)
    "$PY" "$V/audio/sound.py" "$V/build/proof.wav"
    render --from 1.0 --to 21.6 --audio build/proof.wav --out out/proof.mp4
    ;;
  preview)
    "$PY" "$V/narration/captions.py"
    "$PY" "$V/audio/sound.py" "$V/build/music.wav" --film
    render --film --subs --take "$TAKE" --from 0 --to 116.5 --audio build/music.wav --out out/preview.mp4
    ;;
  silent)
    "$PY" "$V/audio/sound.py" "$V/build/music.wav" --film
    render --film --take "$TAKE" --from 0 --to 116.5 --audio build/music.wav --out out/silent.mp4
    ;;
  opening|story|final)  # documentary edit; needs build/footage/ (see footage/REGISTER.md) and build/pipeshot/
    A6="$V/build/footage/A6/DOD_106225831.webm"
    mkdir -p "$V/build/opening/s1" "$V/build/opening/s2" "$V/build/look" "$V/out"
    if [ ! -f "$V/build/pipeshot/ring.json" ]; then
      "$BLENDER" -b --factory-startup -P "$V/blender/pipe_lookdev.py" -- "$V/build/pipeshot" 96 100 anim 0:72
    fi
    ffmpeg -loglevel error -y -ss 57 -t 1.5 -i "$A6" -r 24 -q:v 2 "$V/build/opening/s1/%04d.jpg"
    ffmpeg -loglevel error -y -ss 20 -t 1.3 -i "$A6" -r 24 -q:v 2 "$V/build/opening/s2/%04d.jpg"
    for id in A1 A3; do  # smaller copies of the photographs, so slow moves do not shimmer
      ffmpeg -loglevel error -y -i "$V/build/footage/$id"/*.jpg -vf "scale=2688:-2:flags=lanczos" -q:v 2 "$V/build/look/$(echo $id | tr A-Z a-z).jpg"
    done
    [ -f "$V/build/walk/rec.json" ] || (cd "$V/capture" && node workflow_record.mjs https://pipememory.vercel.app/ ../build/walk)
    "$PY" "$V/data/release.py"
    "$PY" "$V/audio/story.py" "$V/build/story.wav"
    TO=$("$PY" -c "import json;r=json.load(open('$V/build/walk/rec.json'));print(round(39.6+int(r['frames'][-1]['t']*10)/10+19.8,2))"); OUT=story_preview; [ "${1}" = opening ] && { TO=19; OUT=opening_proof; }
    ffmpeg -loglevel error -y -i "$V/build/story.wav" -t $TO -af "loudnorm=I=-19:TP=-2:LRA=14,aresample=48000" "$V/build/story_norm.wav"
    node "$V/render.mjs" --page opening.html --film --from 0 --to $TO --audio build/story_norm.wav --out out/$OUT.mp4
    if [ "${1}" = final ]; then  # your takes in video/voice/ laid over the music; -15 LUFS, -1.5 dBTP
      "$PY" "$V/voice.py" --video "$V/out/story_preview.mp4" --music "$V/build/story.wav" --out "$V/out/pipememory_final.mp4"
    fi
    ;;
  *) sed -n '2,10p' "$0"; exit 1 ;;
esac
