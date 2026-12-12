#!/bin/bash
# Rebuild the video. Run from anywhere.
#   bash video/build.sh plates    3D frames (Blender, about an hour on an M3)
#   bash video/build.sh capture   record the live app (needs the app served on $APP_URL)
#   bash video/build.sh proof     20 s quality proof
#   bash video/build.sh preview   full cut with subtitles, for practising the narration
#   bash video/build.sh silent    full cut without subtitles, ready for voice.py
#   bash video/build.sh opening   15 s documentary opening proof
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
  opening)  # documentary opening proof; needs build/footage/ (see footage/REGISTER.md) and build/look/
    A6="$V/build/footage/A6/DOD_106225831.webm"
    mkdir -p "$V/build/opening/s1" "$V/build/opening/s2" "$V/out"
    ffmpeg -loglevel error -y -ss 57 -t 3.1 -i "$A6" -r 24 -q:v 2 "$V/build/opening/s1/%04d.jpg"
    ffmpeg -loglevel error -y -ss 20 -t 2.3 -i "$A6" -r 24 -q:v 2 "$V/build/opening/s2/%04d.jpg"
    # sound: the helicopter's own audio, then a cut to quiet wind, one warm chord and a soft note
    ffmpeg -loglevel error -y -ss 57 -t 3.0 -i "$A6" -ss 20 -t 2.2 -i "$A6" \
      -f lavfi -t 14.8 -i "anoisesrc=color=brown:sample_rate=48000:seed=7" \
      -f lavfi -t 14.8 -i "sine=frequency=146.83:sample_rate=48000" -f lavfi -t 14.8 -i "sine=frequency=220:sample_rate=48000" \
      -f lavfi -t 14.8 -i "sine=frequency=369.99:sample_rate=48000" -f lavfi -t 2.2 -i "sine=frequency=880:sample_rate=48000" \
      -filter_complex "[0:a][1:a]concat=n=2:v=0:a=1,aresample=48000,aformat=channel_layouts=stereo,volume=0.5,afade=t=in:d=0.6,afade=t=out:st=5.05:d=0.15,apad=whole_dur=14.8[heli];
        [2:a]lowpass=f=420,tremolo=f=0.13:d=0.6,volume=0.20,aformat=channel_layouts=stereo,afade=t=in:st=5.2:d=0.8,volume=0:enable='lt(t,5.2)',afade=t=out:st=13.8:d=1[wind];
        [3:a][4:a][5:a]amix=inputs=3:normalize=0,volume=0.10,aformat=channel_layouts=stereo,afade=t=in:st=8.2:d=2.6,volume=0:enable='lt(t,8.2)',afade=t=out:st=13.4:d=1.4[chord];
        [6:a]volume=0.35,afade=t=out:st=0.05:d=2.1:curve=exp,adelay=12500:all=1,aformat=channel_layouts=stereo,apad=whole_dur=14.8[note];
        [heli][wind][chord][note]amix=inputs=4:normalize=0,atrim=0:14.8,loudnorm=I=-18:TP=-2:LRA=14,aresample=48000[out]" -map "[out]" "$V/build/opening/sound.wav"
    node "$V/render.mjs" --page opening.html --film --from 0 --to 14.8 --audio build/opening/sound.wav --out out/opening_proof.mp4
    ;;
  *) sed -n '2,9p' "$0"; exit 1 ;;
esac
