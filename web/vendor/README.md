# Local web libraries

These files are copies of open-source browser libraries. They are served from this folder so the app needs no internet.

| Folder / file | Library | Version | License | License file | Source |
|---|---|---|---|---|---|
| `three/three.module.js`, `three/addons/controls/OrbitControls.js`, `three/addons/environments/RoomEnvironment.js` | three.js | 0.170.0 | MIT | `LICENSE-three-MIT.txt` | https://cdn.jsdelivr.net/npm/three@0.170.0/ |
| `d3.module.js`, `d3/*` | D3 | 7.9.0 | ISC | `LICENSE-d3-ISC.txt` | https://cdn.jsdelivr.net/npm/d3@7.9.0/ |

D3 modules are the jsDelivr `+esm` builds with their import paths changed to `/vendor/d3/...`.
The fonts in `web/fonts` are self-hosted copies of Newsreader, Geist and Geist Mono from Google Fonts, under the SIL Open Font License 1.1.
The full font license texts are in `web/fonts/LICENSE-newsreader-OFL-1.1.txt`, `web/fonts/LICENSE-geist-OFL-1.1.txt` and `web/fonts/LICENSE-geist-mono-OFL-1.1.txt`.
