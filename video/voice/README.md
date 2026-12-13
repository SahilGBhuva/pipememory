# Recording your narration

1. Read `../narration/SCRIPT.md`. It lists each line, its film time and how many seconds you have.
   Practise once against `../out/story_preview.mp4`.
2. Record in a quiet, soft-furnished room (a closet of clothes is ideal), with QuickTime
   (File > New Audio Recording) or Voice Memos. Stay 15–20 cm from the microphone, slightly off to the side.
3. Save one file per line here: `s01.m4a` … `s20.m4a` (wav, mp3 and aiff also work).
   Silence at the start and end is trimmed automatically, so don't worry about leaving gaps.
   To redo one line, just replace its file.
4. Tell Claude the takes are in. The mix runs:

       .venv/bin/python video/voice.py --video video/out/story_preview.mp4 --music video/build/story.wav --out video/out/pipememory_final.mp4

   It warns when a line runs long for its slot, drops the music 16 dB under every line,
   and masters to −15 LUFS with a true peak of −1.5 dBTP.

Recordings in this folder are ignored by Git.
