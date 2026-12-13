# PIPEMEMORY submission video

Everything here is generated from code: 3D shots, typography, app recording, music and captions.

| Part | Where |
|---|---|
| Edit map (when each shot plays) | `film.json` |
| Narration, captions, reading sheet | `narration/` |
| Twin-pipe numbers (from the project's Python engine) | `data/twins.py` -> `data/twins.json` |
| 3D pipes (Blender, Cycles) | `blender/` |
| Titles, overlays, transitions | `compose/comp.js` |
| Live app recording | `capture/cinema_record.mjs` |
| Original score and sound | `audio/sound.py` |
| Your voice | `voice/`, then `voice.py` |

Build steps are listed at the top of `build.sh`. Needs Blender 5.2, FFmpeg, Google Chrome, Node and the repo's `.venv`; run `npm install` in this folder once.

## What is measured and what is simulated

- The cold-open field value (2,200 ug/L, Camp Fire service line) is from Draper et al. 2022.
- The twin pipes are **simulated**: EPA pipe geometry, mean D and K, weekly flushing. Molecules drawn in the water are illustrative.
- The replay uses **measured** EPA laboratory data (doi:10.23719/1528322), retrospectively. It is not field validation.

## Not used

No AI voice. No stock footage, stock music or third-party images. Fonts are under the SIL Open Font License.
The video was produced with AI assistance.
