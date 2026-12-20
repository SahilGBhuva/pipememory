# Local web libraries

These files are copies of open-source browser libraries. They are served from this folder so the app needs no internet.

| Folder / file | Library | Version | License | Source |
|---|---|---|---|---|
| `three/three.module.js`, `three/addons/controls/OrbitControls.js`, `three/addons/environments/RoomEnvironment.js` | three.js | 0.170.0 | MIT | https://cdn.jsdelivr.net/npm/three@0.170.0/ |
| `d3.module.js`, `d3/*` | D3 | 7.9.0 | ISC | https://cdn.jsdelivr.net/npm/d3@7.9.0/ |

D3 modules are the jsDelivr `+esm` builds with their import paths changed to `/vendor/d3/...`.
The fonts in `web/fonts` are self-hosted copies of Newsreader, Geist and Geist Mono from Google Fonts, under the SIL Open Font License 1.1.
