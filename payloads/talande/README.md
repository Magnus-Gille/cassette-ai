# Den talande samlingen: text + Swedish TTS on tape (CASS-34)

The tape carries **only the texts and a speech engine**. Nothing is pre-recorded. At playback the
decoded HTML speaks each sentence with eSpeak-ng (WASM, Swedish-only data). The speech is turned into
"speaking piano" frames (the `fm1 speak` method from `Magnus-Gille/synth`), which play in a browser
sine bank or on an M-VAVE FM-1 over Web MIDI.

## Build

```
# 1. engine (in the synth repo): Swedish-only eSpeak-ng WASM, pinned + reproducible
synth/speech/tape/live/build.sh                    # -> synth/speech/tape/live/_work/espeak_sv.js

# 2. payload: texts + engine + player -> one HTML (Swedish works of the Lagerlöf corpus by default)
python3 payloads/talande/build_talande_samling.py \
    --engine ../synth/speech/tape/live/_work/espeak_sv.js \
    --corpus payloads/built/corpus_lagerlof/corpus_lagerlof.txt.xz
#    (--text file.txt adds a plain-text work, first line = title; --lang '' keeps all languages)
#    After a player fix: re-skin a previous build with the current template, same engine + texts,
#    no corpus or synth checkout needed (the tracked talande1_r6.bin unpacks to the last build):
#      python3 payloads/talande/build_talande_samling.py --reuse old/talande_samlingen.html

# 3. tape master at the real-tape-proven r6 d2x rung (4910 bps) + blocking no-channel self-check
python3 experiments/tape_v2/talande_ship/talande_master.py
python3 experiments/tape_v2/doom_ship/m10doom3_decode.py \
    experiments/tape_v2/talande_ship/talande_master.wav \
    --manifest experiments/tape_v2/talande_ship/talande_manifest.json --parallel 8
```

`build_talande_samling.py` prints a report (`dist/*.report.json`) with the xz size, tape minutes
at 4910 bps, and whether the result fits one C90 side (1 657 125 B). It fails if engine + player
exceed 330 KB xz.

## Budget

| part | xz | tape @ 4910 bps |
|---|---|---|
| engine + player | ~313 KB | ~8.5 min (9.5 min incl. framing, measured master) |
| text | ~0.3 B per character | depends on the selection |

## Player

- A book selector. Click any paragraph to start reading there. The current sentence is highlighted, and
  the reading position is remembered per book (localStorage, optional).
- **Läs (sinusbank)** plays in the browser. **Läs på FM-1** uses Web MIDI (Chrome/Edge, SysEx permission):
  it sends the pure-sine DX7 voice (`sine_vel.syx`, from synth `src/fm1/voices/sine_vel.json`) to
  channel 1, then plays the frames. **Rå röst** plays plain eSpeak.
- Default voice: `sv+m1`, rate 120, pitch 35, word gap 3, 20 ms frames, 16 notes, mode **övertoner**
  (F0-locked harmonics + one pitch bend per frame; CASS-35: 7.4 % vs 19.1 % WER for the plain piano). With these settings
  KB-Whisper gets 7.4 % WER through the sine bank, against 32 % with the eSpeak defaults. See synth
  `speech/tape/live/README.md`.

## Licence

eSpeak-ng is GPL-3.0-or-later, so its source must ship alongside the tape, as with the Great Library reader.
The texts are public domain (see `payloads/built/corpus_lagerlof/PROVENANCE.md`).
