# PIPEMEMORY submission video

Everything here is generated from code: 3D shots, typography, app recording, music and captions.

| Part | Where |
|---|---|
| Edit map (when each shot plays) | `film.json` |
| Narration, captions, reading sheet | `narration/` |
| Twin-pipe numbers (from the project's Python engine) | `data/twins.py` -> `data/twins.json` |
| 3D pipes (Blender, Cycles) | `blender/` |
| Titles, overlays, transitions | `compose/film.js` (full film), `compose/comp.js` (3D shots) |
| Live app recording (real clicks) | `capture/workflow_record.mjs` |
| Original score and sound | `audio/sound.py` |
| Your voice | `voice/`, then `voice.py` |

Build steps are listed at the top of `build.sh`. Needs Blender 5.2, FFmpeg, Google Chrome, Node and the repo's `.venv`; run `npm install` in this folder once.

## What is measured and what is simulated

- The cold-open field value (2,200 ug/L, Camp Fire service line) is from Draper et al. 2022.
- The twin pipes are **simulated**: EPA pipe geometry, mean D and K, weekly flushing. Molecules drawn in the water are illustrative.
- The replay uses **measured** EPA laboratory data (doi:10.23719/1528322), retrospectively. It is not field validation.

## Uploading to YouTube

Upload the voiced file as **Unlisted**, then add `narration/captions.srt` under Subtitles. The voiced master has no burned-in subtitles.

## The software section (60 s)

One continuous recording of the live app: tick a lab result, many histories fit, forecast range, recommended next test, reveal the measured value, check against a held-out value, export the plan. The camera zooms, step labels and large result cards are added in the edit; their numbers are read from the recording.

## Not used

No AI voice and no stock music. The documentary edit uses public-domain footage and CC BY-SA 4.0 photographs, listed in `footage/REGISTER.md`. Fonts are under the SIL Open Font License.
The video was produced with AI assistance.
